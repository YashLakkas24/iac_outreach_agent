"""Calculate an auditable, configurable district impact score.

Run from the repository root:
    python -m targeting.score

Inputs:
    data/processed/district_feature_matrix.csv
    data/processed/district_feature_matrix_metadata.json
    config/weights.yaml

Outputs:
    data/processed/district_impact_scores.csv
    data/processed/district_impact_scores_metadata.json
    data/processed/district_impact_score_top10.csv

The scorer recalculates min-max need scores from raw feature values. It then
compares them with the ETL-produced *_need columns to detect transformation
mismatches. State-level PLFS features are scaled over the 15 unique states,
not over 501 repeated district rows.

This script writes derived CSV/JSON files only. It does not modify PostgreSQL.
"""

from __future__ import annotations

import argparse
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

BASE_DIR = Path(__file__).resolve().parents[1]
PROCESSED_DIR = BASE_DIR / "data" / "processed"
DEFAULT_INPUT_CSV = PROCESSED_DIR / "district_feature_matrix.csv"
DEFAULT_INPUT_METADATA = PROCESSED_DIR / "district_feature_matrix_metadata.json"
DEFAULT_CONFIG = BASE_DIR / "config" / "weights.yaml"
DEFAULT_OUTPUT_CSV = PROCESSED_DIR / "district_impact_scores.csv"
DEFAULT_OUTPUT_METADATA = PROCESSED_DIR / "district_impact_scores_metadata.json"
DEFAULT_TOP10_CSV = PROCESSED_DIR / "district_impact_score_top10.csv"


def _read_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"Scoring configuration not found: {path}")
    with path.open("r", encoding="utf-8") as file:
        config = yaml.safe_load(file)
    if not isinstance(config, dict) or not isinstance(config.get("scoring"), dict):
        raise RuntimeError("weights.yaml must contain a top-level 'scoring' mapping.")
    return config["scoring"]


def _read_metadata(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"Feature-matrix metadata not found: {path}")
    metadata = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(metadata, dict):
        raise RuntimeError("Feature-matrix metadata must contain a JSON object.")
    return metadata


def _as_numeric(series: pd.Series, column: str) -> pd.Series:
    values = pd.to_numeric(series, errors="raise").astype(float)
    if values.isna().any() or not np.isfinite(values.to_numpy()).all():
        raise RuntimeError(f"{column} contains missing or non-finite values.")
    if not values.between(0.0, 100.0).all():
        raise RuntimeError(
            f"{column} contains values outside the expected [0, 100] range."
        )
    return values


def _as_bool(series: pd.Series, column: str) -> pd.Series:
    """Parse CSV booleans strictly; bool('False') would otherwise be True."""
    true_values = {True, 1, "1", "true", "True", "TRUE"}
    false_values = {False, 0, "0", "false", "False", "FALSE"}

    def parse(value: Any) -> bool:
        if value in true_values:
            return True
        if value in false_values:
            return False
        raise RuntimeError(f"Unexpected boolean value {value!r} in {column}.")

    return series.map(parse).astype(bool)


def _validate_weights(scoring: dict[str, Any]) -> dict[str, dict[str, Any]]:
    domains = scoring.get("domains")
    if not isinstance(domains, dict) or not domains:
        raise RuntimeError("weights.yaml must define at least one scoring domain.")

    domain_weight_total = 0.0
    effective_weights: dict[str, dict[str, Any]] = {}

    for domain_name, domain in domains.items():
        domain_weight = float(domain.get("weight", -1))
        features = domain.get("features")
        if not math.isfinite(domain_weight) or domain_weight <= 0:
            raise RuntimeError(
                f"Domain weight for {domain_name} must be positive and finite."
            )
        if not isinstance(features, dict) or not features:
            raise RuntimeError(
                f"Domain {domain_name} must define at least one feature."
            )

        feature_weight_total = 0.0
        effective_weights[domain_name] = {
            "domain_weight": domain_weight,
            "features": {},
        }
        for feature_name, feature in features.items():
            feature_weight = float(feature.get("within_domain_weight", -1))
            if not math.isfinite(feature_weight) or feature_weight <= 0:
                raise RuntimeError(
                    f"Within-domain weight for {feature_name} must be positive and finite."
                )
            if feature.get("direction") not in {
                "lower_is_more_need",
                "higher_is_more_need",
            }:
                raise RuntimeError(f"Unsupported direction for {feature_name}.")
            if feature.get("geography_level") not in {"district", "state"}:
                raise RuntimeError(f"Unsupported geography level for {feature_name}.")
            for key in ("raw_column", "need_column"):
                if not feature.get(key):
                    raise RuntimeError(
                        f"{feature_name} is missing configuration key {key}."
                    )

            feature_weight_total += feature_weight
            effective_weights[domain_name]["features"][feature_name] = {
                "within_domain_weight": feature_weight,
                "effective_weight": domain_weight * feature_weight,
            }

        if not math.isclose(feature_weight_total, 1.0, rel_tol=0.0, abs_tol=1e-9):
            raise RuntimeError(
                f"Feature weights within {domain_name} must sum to 1.0; "
                f"found {feature_weight_total:.12f}."
            )
        domain_weight_total += domain_weight

    if not math.isclose(domain_weight_total, 1.0, rel_tol=0.0, abs_tol=1e-9):
        raise RuntimeError(
            f"Domain weights must sum to 1.0; found {domain_weight_total:.12f}."
        )

    return effective_weights


def _validate_matrix(
    matrix: pd.DataFrame,
    feature_metadata: dict[str, Any],
    scoring: dict[str, Any],
) -> None:
    required = {"district_id", "state_id", "district", "state"}
    for domain in scoring["domains"].values():
        for feature_name, feature in domain["features"].items():
            required.update(
                {
                    feature["raw_column"],
                    feature["need_column"],
                    f"{feature_name}_is_imputed",
                    f"{feature_name}_is_state_context",
                    f"{feature_name}_source_geography_level",
                }
            )

    missing = sorted(required - set(matrix.columns))
    if missing:
        raise RuntimeError(f"Feature matrix is missing required columns: {missing}")

    expected_districts = int(scoring.get("expected_districts", 0))
    expected_states = int(scoring.get("expected_states", 0))
    if len(matrix) != expected_districts:
        raise RuntimeError(
            f"Expected {expected_districts} district rows; found {len(matrix)}."
        )
    if matrix["district_id"].isna().any() or matrix["district_id"].duplicated().any():
        raise RuntimeError("district_id must be non-null and unique.")
    if matrix[["state_id", "district", "state"]].isna().any().any():
        raise RuntimeError("state_id, district, and state must be non-null.")
    if matrix["state_id"].nunique() != expected_states:
        raise RuntimeError(
            f"Expected {expected_states} unique states; found {matrix['state_id'].nunique()}."
        )
    if feature_metadata.get("record_count") != expected_districts:
        raise RuntimeError(
            "Feature-matrix metadata record_count does not match the CSV."
        )
    if feature_metadata.get("unique_districts") != expected_districts:
        raise RuntimeError(
            "Feature-matrix metadata unique_districts does not match the CSV."
        )
    if feature_metadata.get("unique_states") != expected_states:
        raise RuntimeError(
            "Feature-matrix metadata unique_states does not match the CSV."
        )

    normalization = scoring.get("normalization", {})
    if normalization.get("method") != "min_max":
        raise RuntimeError("Only min_max normalization is currently supported.")

    require_flags = bool(normalization.get("require_imputation_flags", True))
    allow_imputed = bool(normalization.get("allow_imputed_values", False))
    audit = feature_metadata.get("imputation_audit")
    if require_flags and not isinstance(audit, dict):
        raise RuntimeError(
            "Feature-matrix metadata has no imputation_audit. Rebuild and audit the matrix first."
        )
    if require_flags and audit.get("logged_fallback_rules_applicable") != 0:
        raise RuntimeError("Unexpected logged fallback rules are marked as applicable.")

    for domain_name, domain in scoring["domains"].items():
        for feature_name, feature in domain["features"].items():
            expected_geo = feature["geography_level"]
            geo_column = f"{feature_name}_source_geography_level"
            actual_geo = set(matrix[geo_column].dropna().astype(str).unique())
            if actual_geo != {expected_geo}:
                raise RuntimeError(
                    f"Unexpected source geography for {feature_name}: "
                    f"expected {expected_geo!r}, found {actual_geo!r}."
                )

            if require_flags:
                imputed = _as_bool(
                    matrix[f"{feature_name}_is_imputed"], f"{feature_name}_is_imputed"
                )
                if not allow_imputed and imputed.any():
                    raise RuntimeError(
                        f"{feature_name} contains imputed values; scoring policy currently rejects them."
                    )

                state_context = _as_bool(
                    matrix[f"{feature_name}_is_state_context"],
                    f"{feature_name}_is_state_context",
                )
                expected_context = expected_geo == "state"
                if not (state_context == expected_context).all():
                    raise RuntimeError(
                        f"State-context flags for {feature_name} do not match its source geography."
                    )

                audit_feature = audit.get("features", {}).get(feature_name, {})
                expected_context_count = expected_districts if expected_context else 0
                if audit_feature.get("total_district_cells") != expected_districts:
                    raise RuntimeError(
                        f"Metadata audit total cell count is incorrect for {feature_name}."
                    )
                reported_imputed = audit_feature.get("imputed_district_cells")
                if reported_imputed != int(imputed.sum()):
                    raise RuntimeError(
                        f"CSV and metadata imputation counts disagree for {feature_name}."
                    )
                if not allow_imputed and reported_imputed != 0:
                    raise RuntimeError(
                        f"Metadata audit reports imputation for {feature_name}."
                    )
                if audit_feature.get("state_context_cells") != expected_context_count:
                    raise RuntimeError(
                        f"Metadata audit state-context count is incorrect for {feature_name}."
                    )


def _min_max_need(
    values: pd.Series, direction: str, feature_name: str
) -> tuple[pd.Series, float, float]:
    minimum = float(values.min())
    maximum = float(values.max())
    if math.isclose(minimum, maximum, rel_tol=0.0, abs_tol=1e-12):
        raise RuntimeError(
            f"Cannot min-max scale {feature_name}: all source observations have the same value."
        )

    if direction == "lower_is_more_need":
        need = (maximum - values) / (maximum - minimum)
    elif direction == "higher_is_more_need":
        need = (values - minimum) / (maximum - minimum)
    else:
        raise RuntimeError(
            f"Unsupported need direction for {feature_name}: {direction}"
        )

    if not need.between(0.0, 1.0).all():
        raise RuntimeError(f"Scaled need values for {feature_name} are outside [0, 1].")
    return need.astype(float), minimum, maximum


def calculate_scores(
    matrix: pd.DataFrame,
    feature_metadata: dict[str, Any],
    scoring: dict[str, Any],
) -> tuple[pd.DataFrame, dict[str, Any], pd.DataFrame]:
    """Return scored rows, score metadata, and the deterministic top-N table."""
    effective_weights = _validate_weights(scoring)
    _validate_matrix(matrix, feature_metadata, scoring)

    output = matrix.copy()
    normalization_metadata: dict[str, Any] = {}
    feature_definitions: dict[str, dict[str, Any]] = {}

    # Normalize district-level features over districts, and state-level features
    # over unique states. The latter prevents treating 501 repeated rows as 501
    # independent PLFS observations.
    for domain_name, domain in scoring["domains"].items():
        for feature_name, feature in domain["features"].items():
            raw_column = feature["raw_column"]
            need_column = feature["need_column"]
            raw = _as_numeric(output[raw_column], raw_column)

            if feature["geography_level"] == "district":
                fit_values = raw
                fit_count = int(len(raw))
            else:
                state_counts = output.groupby("state_id", dropna=False)[
                    raw_column
                ].nunique(dropna=False)
                inconsistent_states = state_counts[state_counts != 1]
                if not inconsistent_states.empty:
                    raise RuntimeError(
                        f"State-level feature {feature_name} varies within a state: "
                        f"{inconsistent_states.index.tolist()[:10]}"
                    )
                fit_values = output.drop_duplicates("state_id").set_index("state_id")[
                    raw_column
                ]
                fit_values = pd.to_numeric(fit_values, errors="raise").astype(float)
                fit_count = int(len(fit_values))
                if fit_count != int(scoring["expected_states"]):
                    raise RuntimeError(
                        f"Expected {scoring['expected_states']} unique source states for "
                        f"{feature_name}; found {fit_count}."
                    )

            fit_values = _as_numeric(fit_values, f"{feature_name} fit values")
            fit_need, minimum, maximum = _min_max_need(
                fit_values,
                feature["direction"],
                feature_name,
            )

            if feature["geography_level"] == "district":
                calculated_need = (
                    (maximum - raw) / (maximum - minimum)
                    if feature["direction"] == "lower_is_more_need"
                    else (raw - minimum) / (maximum - minimum)
                )
            else:
                state_need_lookup = pd.Series(
                    fit_need.to_numpy(dtype=float),
                    index=fit_values.index,
                )
                calculated_need = output["state_id"].map(state_need_lookup)

            calculated_need = pd.Series(
                calculated_need,
                index=output.index,
                dtype=float,
                name=need_column,
            )
            if (
                calculated_need.isna().any()
                or not calculated_need.between(0.0, 1.0).all()
            ):
                raise RuntimeError(
                    f"Calculated need values are invalid for {feature_name}."
                )

            # Confirm the feature matrix's existing normalized column uses the
            # same raw bounds and direction. Never trust two independent formulas.
            existing_need = pd.to_numeric(output[need_column], errors="raise").astype(
                float
            )
            if (
                existing_need.isna().any()
                or not np.isfinite(existing_need.to_numpy()).all()
            ):
                raise RuntimeError(f"Existing {need_column} contains invalid values.")
            if not np.allclose(
                existing_need.to_numpy(dtype=float),
                calculated_need.to_numpy(dtype=float),
                rtol=0.0,
                atol=1e-9,
            ):
                max_difference = float(
                    np.max(
                        np.abs(existing_need.to_numpy() - calculated_need.to_numpy())
                    )
                )
                raise RuntimeError(
                    f"Normalization mismatch for {feature_name}; maximum difference "
                    f"is {max_difference:.12g}. Check ETL direction and fit geography."
                )

            output[need_column] = calculated_need
            normalization_metadata[feature_name] = {
                "raw_column": raw_column,
                "need_column": need_column,
                "direction": feature["direction"],
                "fit_geography": feature["geography_level"],
                "fit_observations": fit_count,
                "minimum": minimum,
                "maximum": maximum,
                "method": "min_max_need_score",
            }
            feature_definitions[feature_name] = {
                "domain": domain_name,
                "domain_weight": float(domain["weight"]),
                "within_domain_weight": float(feature["within_domain_weight"]),
                "effective_weight": float(domain["weight"])
                * float(feature["within_domain_weight"]),
            }

    domain_scores: dict[str, float] = {}
    for domain_name, domain in scoring["domains"].items():
        domain_score = pd.Series(0.0, index=output.index)
        for feature_name, feature in domain["features"].items():
            need = output[feature["need_column"]]
            within_weight = float(feature["within_domain_weight"])
            domain_score += within_weight * need
            output[f"{feature_name}_weighted_contribution"] = (
                float(domain["weight"]) * within_weight * need
            )
        output[f"{domain_name}_need"] = domain_score
        output[f"{domain_name}_weighted_contribution"] = (
            float(domain["weight"]) * domain_score
        )
        domain_scores[domain_name] = float(domain["weight"])

    output["impact_score"] = sum(
        float(domain["weight"]) * output[f"{domain_name}_need"]
        for domain_name, domain in scoring["domains"].items()
    )

    legacy_baseline_comparison = None
    legacy_column = "impact_score_equal_domain_baseline"
    if legacy_column in matrix.columns:
        legacy_values = pd.to_numeric(matrix[legacy_column], errors="raise").astype(
            float
        )
        if (
            legacy_values.isna().any()
            or not np.isfinite(legacy_values.to_numpy()).all()
        ):
            raise RuntimeError(
                f"Legacy comparison column {legacy_column} contains invalid values."
            )
        max_abs_difference = float(
            np.max(np.abs(legacy_values.to_numpy() - output["impact_score"].to_numpy()))
        )
        legacy_baseline_comparison = {
            "column": legacy_column,
            "matches_configured_score_within_1e-9": bool(max_abs_difference <= 1e-9),
            "maximum_absolute_difference": max_abs_difference,
            "note": "Diagnostic only; impact_score from this scorer is the canonical output.",
        }

    score_values = output["impact_score"].to_numpy(dtype=float)
    if (
        not np.isfinite(score_values).all()
        or not output["impact_score"].between(0.0, 1.0).all()
    ):
        raise RuntimeError("Final impact_score must be finite and within [0, 1].")

    output["scoring_model_version"] = str(scoring.get("version", "impact_score_v1"))
    output = output.sort_values(
        ["impact_score", "state", "district"],
        ascending=[False, True, True],
        kind="mergesort",
    ).reset_index(drop=True)
    output["impact_score_rank"] = np.arange(1, len(output) + 1, dtype=int)

    top_n = int(scoring.get("top_n", 10))
    if top_n <= 0:
        raise RuntimeError("top_n must be a positive integer.")
    top_columns = [
        "impact_score_rank",
        "district_id",
        "district",
        "state",
        "impact_score",
    ]
    top_columns.extend(
        [
            feature["raw_column"]
            for domain in scoring["domains"].values()
            for feature in domain["features"].values()
        ]
    )
    top_columns.extend(
        [
            feature["need_column"]
            for domain in scoring["domains"].values()
            for feature in domain["features"].values()
        ]
    )
    top_columns.extend(
        [
            f"{feature_name}_weighted_contribution"
            for feature_name in feature_definitions
        ]
    )
    top_columns.extend([f"{domain_name}_need" for domain_name in scoring["domains"]])
    top_columns.extend(
        [f"{domain_name}_weighted_contribution" for domain_name in scoring["domains"]]
    )
    top_columns = list(dict.fromkeys(top_columns))
    top10 = output.loc[:, top_columns].head(top_n).copy()

    metadata = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "scoring_model_version": str(scoring.get("version", "impact_score_v1")),
        "status": str(scoring.get("status", "provisional")),
        "input_feature_matrix": str(DEFAULT_INPUT_CSV.relative_to(BASE_DIR)),
        "input_feature_matrix_created_at_utc": feature_metadata.get("created_at_utc"),
        "record_count": int(len(output)),
        "unique_districts": int(output["district_id"].nunique()),
        "unique_states": int(output["state_id"].nunique()),
        "normalization": normalization_metadata,
        "weights": {
            "domains": {
                domain_name: {
                    "weight": float(domain["weight"]),
                    "features": {
                        feature_name: {
                            "within_domain_weight": float(
                                feature["within_domain_weight"]
                            ),
                            "effective_weight": float(domain["weight"])
                            * float(feature["within_domain_weight"]),
                        }
                        for feature_name, feature in domain["features"].items()
                    },
                }
                for domain_name, domain in scoring["domains"].items()
            },
            "effective_feature_weights": {
                feature_name: definition["effective_weight"]
                for feature_name, definition in feature_definitions.items()
            },
        },
        "legacy_baseline_comparison": legacy_baseline_comparison,
        "score_summary": {
            "minimum": float(output["impact_score"].min()),
            "mean": float(output["impact_score"].mean()),
            "median": float(output["impact_score"].median()),
            "maximum": float(output["impact_score"].max()),
            "standard_deviation": float(output["impact_score"].std(ddof=1)),
        },
        "top_n_preview": top10[
            ["impact_score_rank", "district_id", "district", "state", "impact_score"]
        ].to_dict(orient="records"),
        "interpretation_notes": [
            "Higher impact_score means greater relative measured need among the districts in this feature matrix; it is not a probability.",
            "Min-max bounds are fitted separately by source geography: 501 districts for NFHS-5 features and 15 unique states for PLFS features.",
            "State-level PLFS values are repeated across districts only as state context; districts in the same state share those two labour-market components.",
            "Literacy and schooling are women's education indicators for ages 15-49 and are proxies, not direct measurements of all young people.",
            "The four indicators have different reference periods; this score is not a synchronized single-year snapshot.",
            "Weights are a provisional comparison baseline and are not an approved targeting policy.",
            "The score must not be used as an individual eligibility or selection decision.",
        ],
        "imputation_audit": feature_metadata.get("imputation_audit", {}),
    }

    return output, metadata, top10


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Score districts from the frozen feature matrix."
    )
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT_CSV)
    parser.add_argument("--input-metadata", type=Path, default=DEFAULT_INPUT_METADATA)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_CSV)
    parser.add_argument("--metadata-output", type=Path, default=DEFAULT_OUTPUT_METADATA)
    parser.add_argument("--top10-output", type=Path, default=DEFAULT_TOP10_CSV)
    args = parser.parse_args()

    scoring = _read_yaml(args.config)
    matrix = pd.read_csv(args.input)
    feature_metadata = _read_metadata(args.input_metadata)
    output, metadata, top10 = calculate_scores(matrix, feature_metadata, scoring)

    # Store paths from CLI inputs, not only the defaults.
    metadata["input_feature_matrix"] = str(args.input)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.metadata_output.parent.mkdir(parents=True, exist_ok=True)
    args.top10_output.parent.mkdir(parents=True, exist_ok=True)
    output.to_csv(args.output, index=False)
    args.metadata_output.write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    top10.to_csv(args.top10_output, index=False)
    print("District impact scoring complete")
    print(f"Scored rows: {len(output)}")
    print(f"Unique districts: {output['district_id'].nunique()}")
    print(f"Unique states: {output['state_id'].nunique()}")
    print(
        f"Impact score range: {output['impact_score'].min():.6f} - {output['impact_score'].max():.6f}"
    )
    print(f"Impact score mean: {output['impact_score'].mean():.6f}")
    print(f"Scored output: {args.output}")
    print(f"Metadata: {args.metadata_output}")
    print(f"Top-{len(top10)} preview: {args.top10_output}")
    print("\nTop districts (inspect before treating as targeting priorities):")
    print(
        top10[["impact_score_rank", "district", "state", "impact_score"]].to_string(
            index=False,
            float_format=lambda value: f"{value:.4f}",
        )
    )
    print("\nDatabase writes: none.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
