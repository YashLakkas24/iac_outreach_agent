"""Build reproducible district persona assignments for IAC targeting.

This script consumes the validated district feature matrix and produces a
501-row segmentation artifact. It does not write to PostgreSQL.

Run from the repository root:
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
from targeting import score

BASE_DIR = Path(__file__).resolve().parents[1]
PROCESSED_DIR = BASE_DIR / "data" / "processed"

INPUT_CSV = PROCESSED_DIR / "district_feature_matrix.csv"
INPUT_METADATA = PROCESSED_DIR / "district_feature_matrix_metadata.json"
INPUT_SCORES = PROCESSED_DIR / "district_impact_scores.csv"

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


REQUIRED_COLUMNS = {
    "district_id",
    "state_id",
    "district",
    "state",
    *FEATURE_COLUMNS,
    "education_need",
    "youth_labour_market_need",
    "unemployment_need",
    "wpr_need",
    "impact_score",
    "literacy_source_geography_level",
    "schooling_source_geography_level",
    "unemployment_source_geography_level",
    "wpr_source_geography_level",
}


def _load_inputs() -> tuple[pd.DataFrame, dict[str, Any]]:
    if not INPUT_CSV.exists():
        raise FileNotFoundError(
            f"Feature matrix not found: {INPUT_CSV}\n"
            "Run python -m etl.build_district_feature_matrix first."
        )
    if not INPUT_METADATA.exists():
        raise FileNotFoundError(
            f"Feature-matrix metadata not found: {INPUT_METADATA}\n"
            "Rebuild the feature matrix so its provenance is available."
        )
    matrix = pd.read_csv(INPUT_CSV)
    metadata = json.loads(INPUT_METADATA.read_text(encoding="utf-8"))
    scores = pd.read_csv(INPUT_SCORES)
    return matrix, metadata, scores


def _validate_inputs(matrix: pd.DataFrame, source_metadata: dict[str, Any]) -> None:
    missing = REQUIRED_COLUMNS - set(matrix.columns)
    if missing:
        raise RuntimeError(f"Feature matrix is missing columns: {sorted(missing)}")

    if len(matrix) != EXPECTED_DISTRICTS:
        raise RuntimeError(
            f"Expected {EXPECTED_DISTRICTS} district rows; found {len(matrix)}."
        )
    if matrix["district_id"].isna().any() or matrix["district_id"].duplicated().any():
        raise RuntimeError("district_id must be non-null and unique.")
    if matrix["state_id"].isna().any() or matrix["state"].isna().any():
        raise RuntimeError("state_id and state must be non-null.")
    if matrix["state_id"].nunique() != EXPECTED_STATES:
        raise RuntimeError(
            f"Expected {EXPECTED_STATES} states; found {matrix['state_id'].nunique()}."
        )

    numeric_columns = [
        *FEATURE_COLUMNS,
        "education_need",
        "youth_labour_market_need",
        "unemployment_need",
        "wpr_need",
        "impact_score",
    ]
    for column in numeric_columns:
        values = pd.to_numeric(matrix[column], errors="raise")
        if values.isna().any() or not np.isfinite(values.to_numpy(dtype=float)).all():
            raise RuntimeError(f"Missing or non-finite numeric values in {column}.")
        if not values.between(0.0, 1.0).all():
            raise RuntimeError(f"Expected {column} values to be within [0, 1].")

    expected_geography = {
        "literacy_source_geography_level": "district",
        "schooling_source_geography_level": "district",
        "unemployment_source_geography_level": "state",
        "wpr_source_geography_level": "state",
    }
    for column, expected in expected_geography.items():
        actual = set(matrix[column].dropna().unique())
        if actual != {expected}:
            raise RuntimeError(
                f"Unexpected source geography in {column}: expected {expected!r}, "
                f"found {actual!r}."
            )

    if source_metadata.get("record_count") != EXPECTED_DISTRICTS:
        raise RuntimeError("Feature-matrix metadata record_count is not 501.")
    if source_metadata.get("unique_districts") != EXPECTED_DISTRICTS:
        raise RuntimeError("Feature-matrix metadata unique_districts is not 501.")
    if source_metadata.get("unique_states") != EXPECTED_STATES:
        raise RuntimeError("Feature-matrix metadata unique_states is not 15.")


def _persona_mapping(
    model: KMeans,
) -> tuple[dict[int, str], dict[int, str], dict[str, Any]]:
    """Map arbitrary KMeans labels to personas by centroid need, not label ID."""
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

    matrix, source_metadata, scores = _load_inputs()

    # Validate scoring output
    required_score_columns = {"district_id", "impact_score"}
    missing_score_columns = required_score_columns - set(scores.columns)

    if missing_score_columns:
        raise RuntimeError(
            f"Scoring output is missing columns: {sorted(missing_score_columns)}"
        )

    if scores["district_id"].duplicated().any():
        raise RuntimeError("Duplicate district IDs in scoring output.")

    if len(scores) != EXPECTED_DISTRICTS:
        raise RuntimeError(
            f"Expected {EXPECTED_DISTRICTS} scores; found {len(scores)}."
        )

    # Merge canonical impact score into feature matrix
    matrix = matrix.merge(
        scores[["district_id", "impact_score"]],
        on="district_id",
        how="left",
        validate="one_to_one",
    )

    if matrix["impact_score"].isna().any():
        raise RuntimeError("Missing impact scores after merging.")

    # Now validate the complete matrix
    _validate_inputs(matrix, source_metadata)
    if "impact_score" not in scores.columns:
        raise RuntimeError("Scoring output is missing impact_score.")

    if scores["district_id"].duplicated().any():
        raise RuntimeError("Duplicate district IDs in scoring output.")

    score_columns = scores[["district_id", "impact_score"]]

    matrix = matrix.merge(
        score_columns,
        on="district_id",
        how="left",
        validate="one_to_one",
    )
    if matrix["impact_score"].isna().any():
        raise RuntimeError("Missing impact scores after merging.")
    X = matrix[FEATURE_COLUMNS].astype(float).to_numpy()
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
        or not output["impact_score"].between(0, 1).all()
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

    output = output.sort_values(["state", "district"]).reset_index(drop=True)

    # Explicitly keep the required DB-facing columns easy to locate while
    # retaining feature and source-provenance columns for auditability.
    leading_columns = [
        "district_id",
        "state_id",
        "district",
        "state",
        "impact_score",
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
        "input_created_at_utc": source_metadata.get("created_at_utc"),
        "impact_score": {
            "column": "impact_score_equal_domain_baseline",
            "output_column": "impact_score",
            "status": "provisional_baseline_not_approved_policy",
            "formula": "0.5 * education_need + 0.5 * youth_labour_market_need",
        },
        "geography_and_interpretation": [
            "KMeans uses only district-level literacy_need and schooling_need.",
            "The two education indicators are women's education proxies for ages 15-49; they are not direct measurements of all young people.",
            "PLFS youth unemployment and worker population ratio remain state-level context and are not used to determine district cluster membership.",
            "The impact score includes the provisional equal-domain education and youth labour-market baseline; it is independent of cluster assignment.",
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
    print("\nCluster summary:")
    print(
        cluster_counts.to_string(index=False, float_format=lambda value: f"{value:.4f}")
    )
    print("\nPreferred channel: NOT assigned (requires a separate operational rule).")
    print("Database writes: none.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
