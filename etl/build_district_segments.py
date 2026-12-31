"""Build reproducible district persona assignments for IAC targeting.

This script consumes the validated district feature matrix and the canonical
impact-scoring artifact, then produces a 501-row segmentation artifact. It does
not write to PostgreSQL.

Run from the repository root, in this order:
    python -m etl.build_district_feature_matrix
    python -m targeting.score
    python -m etl.build_district_segments

Outputs:
    data/processed/district_segments.csv
    data/processed/district_segments_metadata.json

Preferred channel is intentionally not assigned here. It requires an
independent operational rule or real channel availability/consent data.
"""

from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans

BASE_DIR = Path(__file__).resolve().parents[1]
PROCESSED_DIR = BASE_DIR / "data" / "processed"

INPUT_CSV = PROCESSED_DIR / "district_feature_matrix.csv"
INPUT_METADATA = PROCESSED_DIR / "district_feature_matrix_metadata.json"
INPUT_SCORES = PROCESSED_DIR / "district_impact_scores.csv"
INPUT_SCORE_METADATA = PROCESSED_DIR / "district_impact_scores_metadata.json"

OUTPUT_CSV = PROCESSED_DIR / "district_segments.csv"
OUTPUT_METADATA = PROCESSED_DIR / "district_segments_metadata.json"

EXPECTED_DISTRICTS = 501
EXPECTED_STATES = 15
MODEL_VERSION = "district_education_kmeans_v1"
FEATURE_SET = "district_education_only"
FEATURE_COLUMNS = ["literacy_need", "schooling_need"]
N_CLUSTERS = 2
RANDOM_STATE = 42
N_INIT = 20
ALGORITHM = "lloyd"

LOWER_PERSONA = "Lower Relative Women's Education-Need Proxy"
HIGHER_PERSONA = "Higher Relative Women's Education-Need Proxy"

# These columns are calculated by targeting.score. They must come from that
# canonical artifact, not from the feature matrix's older baseline calculation.
SCORE_DERIVED_COLUMNS = [
    "education_need",
    "youth_labour_market_need",
    "literacy_weighted_contribution",
    "schooling_weighted_contribution",
    "unemployment_weighted_contribution",
    "wpr_weighted_contribution",
    "education_weighted_contribution",
    "youth_labour_market_weighted_contribution",
    "impact_score",
    "scoring_model_version",
    "impact_score_rank",
]

REQUIRED_MATRIX_COLUMNS = {
    "district_id",
    "state_id",
    "district",
    "state",
    *FEATURE_COLUMNS,
    "unemployment_need",
    "wpr_need",
    "literacy_source_geography_level",
    "schooling_source_geography_level",
    "unemployment_source_geography_level",
    "wpr_source_geography_level",
}


def _read_json(path: Path, description: str) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"{description} not found: {path}")
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"{description} is not valid JSON: {path}") from exc
    if not isinstance(value, dict):
        raise RuntimeError(f"{description} must contain a JSON object: {path}")
    return value


def _load_inputs() -> tuple[pd.DataFrame, dict[str, Any], pd.DataFrame, dict[str, Any]]:
    """Load the feature matrix and the matching canonical score artifact."""
    if not INPUT_CSV.exists():
        raise FileNotFoundError(
            f"Feature matrix not found: {INPUT_CSV}\n"
            "Run python -m etl.build_district_feature_matrix first."
        )
    if not INPUT_SCORES.exists():
        raise FileNotFoundError(
            f"Impact scores not found: {INPUT_SCORES}\n"
            "Run python -m targeting.score after building the feature matrix."
        )

    matrix = pd.read_csv(INPUT_CSV)
    scores = pd.read_csv(INPUT_SCORES)
    source_metadata = _read_json(INPUT_METADATA, "Feature-matrix metadata")
    score_metadata = _read_json(INPUT_SCORE_METADATA, "Impact-score metadata")
    return matrix, source_metadata, scores, score_metadata


def _normalise_district_ids(frame: pd.DataFrame, name: str) -> pd.DataFrame:
    """Normalize CSV-loaded UUID keys before validating and joining them."""
    if "district_id" not in frame.columns:
        raise RuntimeError(f"{name} is missing the required district_id column.")

    result = frame.copy()
    if result["district_id"].isna().any():
        raise RuntimeError(f"{name} contains null district_id values.")

    result["district_id"] = result["district_id"].astype("string").str.strip()
    if result["district_id"].eq("").any():
        raise RuntimeError(f"{name} contains blank district_id values.")
    if result["district_id"].duplicated().any():
        raise RuntimeError(f"{name} contains duplicate district_id values.")
    return result


def _merge_canonical_scores(
    matrix: pd.DataFrame,
    scores: pd.DataFrame,
    source_metadata: dict[str, Any],
    score_metadata: dict[str, Any],
) -> pd.DataFrame:
    """Attach score-derived fields once, after checking artifact consistency."""
    matrix = _normalise_district_ids(matrix, "Feature matrix")
    scores = _normalise_district_ids(scores, "Impact-score output")

    if len(matrix) != EXPECTED_DISTRICTS:
        raise RuntimeError(
            f"Expected {EXPECTED_DISTRICTS} feature-matrix rows; found {len(matrix)}."
        )
    if len(scores) != EXPECTED_DISTRICTS:
        raise RuntimeError(
            f"Expected {EXPECTED_DISTRICTS} score rows; found {len(scores)}."
        )

    missing_score_columns = sorted(set(SCORE_DERIVED_COLUMNS) - set(scores.columns))
    if missing_score_columns:
        raise RuntimeError(
            "Impact-score output is missing required scoring columns: "
            f"{missing_score_columns}. Rerun python -m targeting.score."
        )

    matrix_ids = set(matrix["district_id"])
    score_ids = set(scores["district_id"])
    missing_scores = sorted(matrix_ids - score_ids)
    unexpected_scores = sorted(score_ids - matrix_ids)
    if missing_scores or unexpected_scores:
        raise RuntimeError(
            "Feature-matrix and impact-score district IDs do not match. "
            f"Missing scores: {len(missing_scores)}; "
            f"unexpected score IDs: {len(unexpected_scores)}."
        )

    identity_columns = ["state_id", "district", "state"]
    missing_identity = sorted(set(identity_columns) - set(scores.columns))
    if missing_identity:
        raise RuntimeError(
            "Impact-score output is missing district identity columns: "
            f"{missing_identity}. Rerun python -m targeting.score."
        )
    matrix_identity = (
        matrix.set_index("district_id")[identity_columns]
        .astype("string")
        .sort_index()
    )
    score_identity = (
        scores.set_index("district_id")[identity_columns]
        .astype("string")
        .sort_index()
    )
    if not matrix_identity.equals(score_identity):
        raise RuntimeError(
            "District/state identity fields differ between the feature matrix "
            "and impact-score output. Rerun python -m targeting.score."
        )

    # The score metadata records the exact feature-matrix generation timestamp.
    # This prevents silently combining fresh features with stale scores.
    feature_created_at = source_metadata.get("created_at_utc")
    scored_feature_created_at = score_metadata.get(
        "input_feature_matrix_created_at_utc"
    )
    if not feature_created_at or scored_feature_created_at != feature_created_at:
        raise RuntimeError(
            "The impact-score artifact was not generated from the current feature "
            "matrix. Run python -m targeting.score again."
        )

    score_counts = {
        "record_count": EXPECTED_DISTRICTS,
        "unique_districts": EXPECTED_DISTRICTS,
        "unique_states": EXPECTED_STATES,
    }
    for key, expected in score_counts.items():
        if score_metadata.get(key) != expected:
            raise RuntimeError(
                f"Impact-score metadata {key} must be {expected}; "
                f"found {score_metadata.get(key)!r}."
            )

    score_values = pd.to_numeric(scores["impact_score"], errors="raise").astype(float)
    if (
        score_values.isna().any()
        or not np.isfinite(score_values.to_numpy(dtype=float)).all()
        or not score_values.between(0.0, 1.0).all()
    ):
        raise RuntimeError("Impact-score output contains invalid impact_score values.")
    scores["impact_score"] = score_values

    score_version = score_metadata.get("scoring_model_version")
    score_versions_in_csv = set(scores["scoring_model_version"].dropna().astype(str))
    if not score_version or score_versions_in_csv != {str(score_version)}:
        raise RuntimeError(
            "Scoring model version in the score CSV does not match its metadata."
        )

    rank_values = pd.to_numeric(scores["impact_score_rank"], errors="raise")
    expected_ranks = set(range(1, EXPECTED_DISTRICTS + 1))
    if (
        rank_values.isna().any()
        or not np.equal(rank_values.to_numpy(dtype=float) % 1, 0).all()
        or set(rank_values.astype(int)) != expected_ranks
    ):
        raise RuntimeError(
            "impact_score_rank must contain each rank from 1 through 501 exactly once."
        )
    scores["impact_score_rank"] = rank_values.astype(int)

    # Replace score-related columns from the feature matrix so the final output
    # reflects the configured scoring artifact, even if its weights were changed.
    matrix = matrix.drop(
        columns=[column for column in SCORE_DERIVED_COLUMNS if column in matrix.columns]
    )
    score_columns = scores[["district_id", *SCORE_DERIVED_COLUMNS]]
    merged = matrix.merge(
        score_columns,
        on="district_id",
        how="left",
        validate="one_to_one",
        indicator=True,
    )

    if not merged["_merge"].eq("both").all():
        missing_count = int(merged["_merge"].ne("both").sum())
        raise RuntimeError(
            f"Could not attach canonical scores to {missing_count} district rows."
        )
    merged = merged.drop(columns="_merge")

    if len(merged) != EXPECTED_DISTRICTS:
        raise RuntimeError(
            f"Score merge changed the district row count to {len(merged)}."
        )
    return merged


def _validate_inputs(
    matrix: pd.DataFrame,
    source_metadata: dict[str, Any],
) -> None:
    missing = REQUIRED_MATRIX_COLUMNS - set(matrix.columns)
    if missing:
        raise RuntimeError(f"Feature matrix is missing columns: {sorted(missing)}")

    if len(matrix) != EXPECTED_DISTRICTS:
        raise RuntimeError(
            f"Expected {EXPECTED_DISTRICTS} district rows; found {len(matrix)}."
        )
    if matrix["district_id"].isna().any() or matrix["district_id"].duplicated().any():
        raise RuntimeError("district_id must be non-null and unique.")
    if matrix[["state_id", "district", "state"]].isna().any().any():
        raise RuntimeError("state_id, district, and state must be non-null.")
    if matrix["state_id"].astype("string").str.strip().eq("").any():
        raise RuntimeError("state_id values must not be blank.")
    if matrix[["district", "state"]].astype("string").apply(
        lambda column: column.str.strip().eq("")
    ).any().any():
        raise RuntimeError("district and state names must not be blank.")
    if matrix["state_id"].nunique() != EXPECTED_STATES:
        raise RuntimeError(
            f"Expected {EXPECTED_STATES} states; found {matrix['state_id'].nunique()}."
        )
    if (
        matrix.groupby("state_id")["state"].nunique().gt(1).any()
        or matrix.groupby("state")["state_id"].nunique().gt(1).any()
    ):
        raise RuntimeError("State names and state IDs do not have a one-to-one mapping.")

    numeric_columns = [
        *FEATURE_COLUMNS,
        "unemployment_need",
        "wpr_need",
        "education_need",
        "youth_labour_market_need",
        "literacy_weighted_contribution",
        "schooling_weighted_contribution",
        "unemployment_weighted_contribution",
        "wpr_weighted_contribution",
        "education_weighted_contribution",
        "youth_labour_market_weighted_contribution",
        "impact_score",
    ]
    for column in numeric_columns:
        values = pd.to_numeric(matrix[column], errors="raise").astype(float)
        if values.isna().any() or not np.isfinite(values.to_numpy(dtype=float)).all():
            raise RuntimeError(f"Missing or non-finite numeric values in {column}.")
        if not values.between(0.0, 1.0).all():
            raise RuntimeError(f"Expected {column} values to be within [0, 1].")
        matrix[column] = values

    for column in ("unemployment_need", "wpr_need"):
        state_value_counts = matrix.groupby("state_id")[column].nunique(dropna=False)
        if state_value_counts.ne(1).any():
            raise RuntimeError(
                f"State-level context feature {column} varies within a state."
            )

    feature_contribution_total = matrix[
        [
            "literacy_weighted_contribution",
            "schooling_weighted_contribution",
            "unemployment_weighted_contribution",
            "wpr_weighted_contribution",
        ]
    ].sum(axis=1)
    domain_contribution_total = matrix[
        [
            "education_weighted_contribution",
            "youth_labour_market_weighted_contribution",
        ]
    ].sum(axis=1)
    if not np.allclose(
        feature_contribution_total.to_numpy(dtype=float),
        matrix["impact_score"].to_numpy(dtype=float),
        rtol=0.0,
        atol=1e-9,
    ) or not np.allclose(
        domain_contribution_total.to_numpy(dtype=float),
        matrix["impact_score"].to_numpy(dtype=float),
        rtol=0.0,
        atol=1e-9,
    ):
        raise RuntimeError(
            "Weighted contributions do not reconcile to the canonical impact_score."
        )

    expected_geography = {
        "literacy_source_geography_level": "district",
        "schooling_source_geography_level": "district",
        "unemployment_source_geography_level": "state",
        "wpr_source_geography_level": "state",
    }
    for column, expected in expected_geography.items():
        actual = set(matrix[column].dropna().astype(str).unique())
        if matrix[column].isna().any() or actual != {expected}:
            raise RuntimeError(
                f"Unexpected or missing source geography in {column}: "
                f"expected only {expected!r}, found {actual!r}."
            )

    if source_metadata.get("record_count") != EXPECTED_DISTRICTS:
        raise RuntimeError("Feature-matrix metadata record_count is not 501.")
    if source_metadata.get("unique_districts") != EXPECTED_DISTRICTS:
        raise RuntimeError("Feature-matrix metadata unique_districts is not 501.")
    if source_metadata.get("unique_states") != EXPECTED_STATES:
        raise RuntimeError("Feature-matrix metadata unique_states is not 15.")

    score_versions = set(matrix["scoring_model_version"].dropna().astype(str))
    if len(score_versions) != 1 or matrix["scoring_model_version"].isna().any():
        raise RuntimeError("Scoring output must contain one non-null model version.")


def _persona_mapping(
    model: KMeans,
) -> tuple[dict[int, str], dict[int, str], dict[str, Any]]:
    """Map arbitrary KMeans labels to personas by centroid need, not label ID."""
    if len(model.cluster_centers_) != N_CLUSTERS:
        raise RuntimeError(
            f"Expected {N_CLUSTERS} cluster centroids; found {len(model.cluster_centers_)}."
        )

    centroid_rows = []
    for cluster_id, centroid in enumerate(model.cluster_centers_):
        literacy, schooling = (float(value) for value in centroid)
        centroid_rows.append(
            {
                "cluster_id": int(cluster_id),
                "literacy_need": literacy,
                "schooling_need": schooling,
                "education_need_centroid": (literacy + schooling) / 2.0,
            }
        )

    # Lexicographic tie-breakers make the mapping deterministic if the mean
    # centroid scores are equal to machine precision.
    ordered = sorted(
        centroid_rows,
        key=lambda row: (
            row["education_need_centroid"],
            row["literacy_need"],
            row["schooling_need"],
        ),
    )
    if math.isclose(
        ordered[0]["education_need_centroid"],
        ordered[1]["education_need_centroid"],
        rel_tol=0.0,
        abs_tol=1e-12,
    ):
        raise RuntimeError(
            "The two cluster centroids have indistinguishable mean education need; "
            "persona ordering cannot be established safely."
        )

    lower_id = ordered[0]["cluster_id"]
    higher_id = ordered[1]["cluster_id"]
    labels = {lower_id: LOWER_PERSONA, higher_id: HIGHER_PERSONA}
    descriptions = {
        lower_id: (
            "District grouped with the lower centroid on the women's literacy and "
            "10+ years schooling need proxies. This is a relative district-level "
            "education-access profile, not an individual youth assessment."
        ),
        higher_id: (
            "District grouped with the higher centroid on the women's literacy and "
            "10+ years schooling need proxies. This is a relative district-level "
            "education-access profile, not an individual youth assessment."
        ),
    }
    centroid_metadata = {
        str(row["cluster_id"]): {
            **row,
            "persona_label": labels[row["cluster_id"]],
        }
        for row in centroid_rows
    }
    return labels, descriptions, centroid_metadata


def main() -> int:
    matrix, source_metadata, scores, score_metadata = _load_inputs()
    matrix = _merge_canonical_scores(
        matrix,
        scores,
        source_metadata,
        score_metadata,
    )
    _validate_inputs(matrix, source_metadata)

    X = matrix[FEATURE_COLUMNS].to_numpy(dtype=float)
    model = KMeans(
        n_clusters=N_CLUSTERS,
        init="k-means++",
        random_state=RANDOM_STATE,
        n_init=N_INIT,
        algorithm=ALGORITHM,
    )
    raw_labels = model.fit_predict(X)

    if len(np.unique(raw_labels)) != N_CLUSTERS:
        raise RuntimeError("KMeans did not produce the expected two clusters.")

    persona_labels, persona_descriptions, centroids = _persona_mapping(model)

    output = matrix.copy()
    output["cluster_id"] = raw_labels.astype(int)
    output["persona_label"] = output["cluster_id"].map(persona_labels)
    output["persona_description"] = output["cluster_id"].map(persona_descriptions)
    output["model_version"] = MODEL_VERSION
    output["model_feature_set"] = FEATURE_SET

    if output["persona_label"].isna().any():
        raise RuntimeError("Persona mapping produced missing labels.")
    if (
        output["impact_score"].isna().any()
        or not output["impact_score"].between(0.0, 1.0).all()
    ):
        raise RuntimeError("Final impact_score must be non-null and within [0, 1].")

    cluster_counts = (
        output.groupby(["cluster_id", "persona_label"], as_index=False)
        .agg(
            district_count=("district_id", "count"),
            mean_literacy_need=("literacy_need", "mean"),
            mean_schooling_need=("schooling_need", "mean"),
            mean_impact_score=("impact_score", "mean"),
            state_count=("state_id", "nunique"),
        )
        .sort_values("cluster_id")
    )

    output = output.sort_values(["state", "district"], kind="mergesort").reset_index(
        drop=True
    )

    # Keep DB-facing fields easy to locate while retaining features and
    # source/scoring provenance for auditability.
    leading_columns = [
        "district_id",
        "state_id",
        "district",
        "state",
        "impact_score",
        "impact_score_rank",
        "cluster_id",
        "persona_label",
        "persona_description",
        "model_version",
        "model_feature_set",
    ]
    remaining_columns = [
        column for column in output.columns if column not in leading_columns
    ]
    output = output[leading_columns + remaining_columns]

    if (
        len(output) != EXPECTED_DISTRICTS
        or output["district_id"].nunique() != EXPECTED_DISTRICTS
    ):
        raise RuntimeError(
            "Final segmentation output does not contain 501 unique districts."
        )

    metadata = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "model_version": MODEL_VERSION,
        "selection_status": "selected_candidate_after_model_evaluation",
        "feature_set": FEATURE_SET,
        "features": FEATURE_COLUMNS,
        "algorithm": "KMeans",
        "parameters": {
            "n_clusters": N_CLUSTERS,
            "init": "k-means++",
            "random_state": RANDOM_STATE,
            "n_init": N_INIT,
            "algorithm": ALGORITHM,
        },
        "persona_mapping": centroids,
        "cluster_summary": cluster_counts.to_dict(orient="records"),
        "input_feature_matrix": str(INPUT_CSV.relative_to(BASE_DIR)),
        "input_feature_matrix_metadata": str(INPUT_METADATA.relative_to(BASE_DIR)),
        "input_feature_matrix_created_at_utc": source_metadata.get("created_at_utc"),
        "input_impact_scores": str(INPUT_SCORES.relative_to(BASE_DIR)),
        "input_impact_score_metadata": str(
            INPUT_SCORE_METADATA.relative_to(BASE_DIR)
        ),
        "impact_score": {
            "column": "impact_score",
            "scoring_model_version": score_metadata.get("scoring_model_version"),
            "status": score_metadata.get("status"),
            "weights": score_metadata.get("weights", {}),
            "score_metadata_created_at_utc": score_metadata.get("created_at_utc"),
        },
        "geography_and_interpretation": [
            "KMeans uses only district-level literacy_need and schooling_need.",
            "The two education indicators are women's education proxies for ages 15-49; they are not direct measurements of all young people.",
            "PLFS youth unemployment and worker population ratio remain state-level context and are not used to determine district cluster membership.",
            "The impact score is imported from the canonical scoring artifact and uses the configured weights recorded in that artifact's metadata; it is independent of cluster assignment.",
            "Persona names are assigned by ordering centroid education_need, never by assuming a fixed KMeans cluster ID.",
            "Cluster labels describe relative district profiles and must not be used as individual eligibility decisions.",
            "preferred_channel is intentionally not assigned because the input features contain no channel preference, availability, or consent data.",
        ],
        "source_feature_metadata": source_metadata.get("features", {}),
    }

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    output.to_csv(OUTPUT_CSV, index=False)
    OUTPUT_METADATA.write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    print("District segmentation artifact created")
    print(f"CSV: {OUTPUT_CSV}")
    print(f"Metadata: {OUTPUT_METADATA}")
    print(f"District rows: {len(output)}")
    print(f"Unique districts: {output['district_id'].nunique()}")
    print(f"Unique states: {output['state_id'].nunique()}")
    print(f"Scoring model version: {score_metadata.get('scoring_model_version')}")
    print("\nCluster summary:")
    print(
        cluster_counts.to_string(index=False, float_format=lambda value: f"{value:.4f}")
    )
    print("\nPreferred channel: NOT assigned (requires a separate operational rule).")
    print("Database writes: none.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
