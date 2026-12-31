"""Build the frozen four-feature district matrix for IAC targeting.

This is a read-only ETL export. It does not update regional_indicators or
write district_segments. State-level PLFS observations are joined to districts
through state_id and remain explicitly labelled as state-level provenance.
"""

from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from sqlalchemy import bindparam, text

from app.db.database import engine
from etl.gap_resolution_config import STATE_FALLBACKS

BASE_DIR = Path(__file__).resolve().parents[1]
OUTPUT_DIR = BASE_DIR / "data" / "processed"
OUTPUT_CSV = OUTPUT_DIR / "district_feature_matrix.csv"
OUTPUT_METADATA = OUTPUT_DIR / "district_feature_matrix_metadata.json"

EXPECTED_DISTRICTS = 501
EXPECTED_STATES = 15

# This is an initial comparison baseline, not an approved policy weight set.
# Keep domain weights configurable until the project owner approves them.
DOMAIN_WEIGHTS = {
    "education": 0.50,
    "youth_labour_market": 0.50,
}

FEATURES = {
    "literacy": {
        "indicator_key": "women_age_15_49_who_are_literate4_47d1ef1817",
        "geography_level": "district",
        "expected_rows": EXPECTED_DISTRICTS,
        "entity_column": "district_id",
        "direction": "lower_is_more_need",
        "source_name": "NFHS-5 District Factsheets",
        "publisher": (
            "Ministry of Health and Family Welfare / "
            "International Institute for Population Sciences"
        ),
        "reference_year": 2021,
        "reference_period": "2019-21",
        "unit": "%",
    },
    "schooling": {
        "indicator_key": "women_age_15_49_with_10_or_more_years_of_schooling_6c7761f646",
        "geography_level": "district",
        "expected_rows": EXPECTED_DISTRICTS,
        "entity_column": "district_id",
        "direction": "lower_is_more_need",
        "source_name": "NFHS-5 District Factsheets",
        "publisher": (
            "Ministry of Health and Family Welfare / "
            "International Institute for Population Sciences"
        ),
        "reference_year": 2021,
        "reference_period": "2019-21",
        "unit": "%",
    },
    "unemployment": {
        "indicator_key": "plfs_2025_youth_unemployment_rate_rural_urban_person_15_29_usual_ps_ss",
        "geography_level": "state",
        "expected_rows": EXPECTED_STATES,
        "entity_column": "state_id",
        "direction": "higher_is_more_need",
        "source_name": "PLFS Annual Report 2025",
        "publisher": (
            "Ministry of Statistics and Programme Implementation / "
            "National Statistics Office"
        ),
        "reference_year": 2025,
        "reference_period": "Jan-Dec 2025",
        "unit": "%",
    },
    "wpr": {
        "indicator_key": "plfs_2025_youth_wpr_rural_urban_person_15_29_usual_ps_ss",
        "geography_level": "state",
        "expected_rows": EXPECTED_STATES,
        "entity_column": "state_id",
        "direction": "lower_is_more_need",
        "source_name": "PLFS Annual Report 2025",
        "publisher": (
            "Ministry of Statistics and Programme Implementation / "
            "National Statistics Office"
        ),
        "reference_year": 2025,
        "reference_period": "Jan-Dec 2025",
        "unit": "%",
    },
}


INDICATOR_KEYS = [item["indicator_key"] for item in FEATURES.values()]


DISTRICTS_SQL = text("""
    SELECT
        d.id::text AS district_id,
        d.state_id::text AS state_id,
        d.name AS district,
        s.name AS state
    FROM districts d
    JOIN states s ON s.id = d.state_id
    ORDER BY s.name, d.name
""")

DISTRICT_FEATURES_SQL = text("""
    SELECT
        ri.district_id::text AS district_id,
        ri.state_id::text AS state_id,
        ri.indicator_key,
        ri.indicator_value::double precision AS indicator_value,
        ri.unit,
        ri.geography_level,
        ri.reference_period,
        ri.data_source_id::text AS data_source_id,
        ds.source_name,
        ds.publisher,
        ds.reference_year,
        ds.source_url
    FROM regional_indicators ri
    JOIN data_sources ds ON ds.id = ri.data_source_id
    WHERE ri.geography_level = 'district'
      AND ri.district_id IS NOT NULL
      AND ri.indicator_key IN :indicator_keys
    ORDER BY ri.indicator_key, ri.district_id
""").bindparams(bindparam("indicator_keys", expanding=True))

STATE_FEATURES_SQL = text("""
    SELECT
        ri.state_id::text AS state_id,
        ri.indicator_key,
        ri.indicator_value::double precision AS indicator_value,
        ri.unit,
        ri.geography_level,
        ri.reference_period,
        ri.data_source_id::text AS data_source_id,
        ds.source_name,
        ds.publisher,
        ds.reference_year,
        ds.source_url
    FROM regional_indicators ri
    JOIN data_sources ds ON ds.id = ri.data_source_id
    WHERE ri.geography_level = 'state'
      AND ri.district_id IS NULL
      AND ri.indicator_key IN :indicator_keys
    ORDER BY ri.indicator_key, ri.state_id
""").bindparams(bindparam("indicator_keys", expanding=True))


def _validate_source_metadata(rows: pd.DataFrame, prefix: str, config: dict) -> None:
    """Fail if an indicator is coming from an unexpected source or period."""
    expected = {
        "geography_level": config["geography_level"],
        "source_name": config["source_name"],
        "publisher": config["publisher"],
        "reference_year": config["reference_year"],
        "reference_period": config["reference_period"],
        "unit": config["unit"],
    }

    for column, expected_value in expected.items():
        actual_values = set(rows[column].dropna().tolist())
        if actual_values != {expected_value}:
            raise RuntimeError(
                f"Unexpected {column} for {prefix}: expected "
                f"{expected_value!r}, found {actual_values!r}."
            )


def _validate_numeric_values(rows: pd.DataFrame, prefix: str) -> pd.Series:
    values = pd.to_numeric(rows["indicator_value"], errors="raise").astype(float)

    if values.isna().any():
        raise RuntimeError(f"Missing values found for feature {prefix}.")

    if not values.map(math.isfinite).all():
        raise RuntimeError(f"Non-finite values found for feature {prefix}.")

    if not values.between(0.0, 100.0).all():
        raise RuntimeError(
            f"Values outside the expected percentage range [0, 100] for {prefix}."
        )

    return values


def _normalize_need(
    values: pd.Series,
    direction: str,
    prefix: str,
) -> tuple[pd.Series, float, float]:
    minimum = float(values.min())
    maximum = float(values.max())

    if math.isclose(minimum, maximum):
        raise RuntimeError(
            f"Cannot min-max normalize {prefix}: all observations have the same value."
        )

    if direction == "lower_is_more_need":
        normalized = (maximum - values) / (maximum - minimum)
    elif direction == "higher_is_more_need":
        normalized = (values - minimum) / (maximum - minimum)
    else:
        raise ValueError(f"Unsupported direction for {prefix}: {direction}")

    if not normalized.between(0.0, 1.0).all():
        raise RuntimeError(f"Normalized values for {prefix} fell outside [0, 1].")

    return normalized, minimum, maximum


def _prepare_feature(
    rows: pd.DataFrame,
    prefix: str,
    config: dict,
    districts: pd.DataFrame,
) -> tuple[pd.DataFrame, dict]:
    """Validate one source feature and return its normalized, provenance-rich rows."""
    key = config["indicator_key"]
    feature_rows = rows.loc[rows["indicator_key"] == key].copy()

    if len(feature_rows) != config["expected_rows"]:
        raise RuntimeError(
            f"Expected {config['expected_rows']} observations for {prefix}; "
            f"found {len(feature_rows)}."
        )

    entity_column = config["entity_column"]
    if feature_rows[entity_column].isna().any():
        raise RuntimeError(f"Null {entity_column} found for {prefix}.")

    if feature_rows[entity_column].duplicated().any():
        duplicates = feature_rows.loc[
            feature_rows[entity_column].duplicated(keep=False), entity_column
        ].tolist()
        raise RuntimeError(f"Duplicate {prefix} observations: {duplicates[:10]}")

    _validate_source_metadata(feature_rows, prefix, config)
    values = _validate_numeric_values(feature_rows, prefix)
    feature_rows["indicator_value"] = values

    normalized, minimum, maximum = _normalize_need(
        values,
        config["direction"],
        prefix,
    )
    feature_rows["need_score"] = normalized
    # No fallback has been applied at this stage.
    # State-level observations remain genuine state-level context.
    feature_rows["is_imputed"] = False
    feature_rows["imputation_method"] = None
    feature_rows["is_state_context"] = config["geography_level"] == "state"

    if config["geography_level"] == "district":
        known_districts = set(districts["district_id"])
        observed_districts = set(feature_rows["district_id"])
        if observed_districts != known_districts:
            missing = sorted(known_districts - observed_districts)
            unexpected = sorted(observed_districts - known_districts)
            raise RuntimeError(
                f"District coverage mismatch for {prefix}. "
                f"Missing: {missing[:10]}; unexpected: {unexpected[:10]}"
            )

        district_state_lookup = districts.set_index("district_id")["state_id"]
        expected_state_ids = feature_rows["district_id"].map(district_state_lookup)
        if not expected_state_ids.equals(feature_rows["state_id"]):
            raise RuntimeError(
                f"State/district relationship mismatch found in {prefix} observations."
            )
    else:
        district_state_ids = set(districts["state_id"])
        observed_state_ids = set(feature_rows["state_id"])
        if observed_state_ids != district_state_ids:
            missing = sorted(district_state_ids - observed_state_ids)
            unexpected = sorted(observed_state_ids - district_state_ids)
            raise RuntimeError(
                f"State coverage mismatch for {prefix}. "
                f"Missing: {missing[:10]}; unexpected: {unexpected[:10]}"
            )

    # Keep the source geography explicit. State-level rows will be broadcast to
    # districts only in the derived matrix, never written back as district facts.
    output_columns = [
        entity_column,
        "indicator_key",
        "indicator_value",
        "need_score",
        "unit",
        "source_name",
        "publisher",
        "reference_year",
        "reference_period",
        "geography_level",
        "data_source_id",
        "source_url",
        "is_imputed",
        "imputation_method",
        "is_state_context",
    ]

    output = feature_rows[output_columns].copy()
    output = output.rename(
        columns={
            "indicator_key": f"{prefix}_indicator_key",
            "indicator_value": f"{prefix}_raw",
            "need_score": f"{prefix}_need",
            "unit": f"{prefix}_unit",
            "source_name": f"{prefix}_source_name",
            "publisher": f"{prefix}_publisher",
            "reference_year": f"{prefix}_source_reference_year",
            "reference_period": f"{prefix}_reference_period",
            "geography_level": f"{prefix}_source_geography_level",
            "data_source_id": f"{prefix}_data_source_id",
            "source_url": f"{prefix}_source_url",
            "is_imputed": f"{prefix}_is_imputed",
            "imputation_method": f"{prefix}_imputation_method",
            "is_state_context": f"{prefix}_is_state_context",
        }
    )

    metadata = {
        "indicator_key": key,
        "geography_level": config["geography_level"],
        "source_name": config["source_name"],
        "publisher": config["publisher"],
        "source_reference_year": int(config["reference_year"]),
        "reference_period": config["reference_period"],
        "unit": config["unit"],
        "observations_before_state_broadcast": int(len(feature_rows)),
        "normalization": {
            "method": "min_max_need_score",
            "direction": config["direction"],
            "fit_geography": config["geography_level"],
            "minimum": minimum,
            "maximum": maximum,
        },
    }

    return output, metadata


def main() -> int:
    with engine.connect() as conn:
        districts = pd.read_sql_query(DISTRICTS_SQL, conn)
        district_features = pd.read_sql_query(
            DISTRICT_FEATURES_SQL,
            conn,
            params={"indicator_keys": INDICATOR_KEYS},
        )
        state_features = pd.read_sql_query(
            STATE_FEATURES_SQL,
            conn,
            params={"indicator_keys": INDICATOR_KEYS},
        )

    if len(districts) != EXPECTED_DISTRICTS:
        raise RuntimeError(
            f"Expected {EXPECTED_DISTRICTS} districts; found {len(districts)}."
        )
    if districts["district_id"].duplicated().any():
        raise RuntimeError("Duplicate district IDs found in districts table.")

    if districts["state_id"].nunique() != EXPECTED_STATES:
        raise RuntimeError(
            f"Expected {EXPECTED_STATES} states; "
            f"found {districts['state_id'].nunique()}."
        )

    if district_features.empty or state_features.empty:
        raise RuntimeError("One or more frozen feature observations are missing.")

    if set(district_features["indicator_key"]) != {
        FEATURES["literacy"]["indicator_key"],
        FEATURES["schooling"]["indicator_key"],
    }:
        raise RuntimeError(
            "District query returned an unexpected set of indicator keys."
        )

    if set(state_features["indicator_key"]) != {
        FEATURES["unemployment"]["indicator_key"],
        FEATURES["wpr"]["indicator_key"],
    }:
        raise RuntimeError("State query returned an unexpected set of indicator keys.")

    if district_features.duplicated(["district_id", "indicator_key"]).any():
        raise RuntimeError("Duplicate district/indicator observations found.")

    if state_features.duplicated(["state_id", "indicator_key"]).any():
        raise RuntimeError("Duplicate state/indicator observations found.")

    matrix = districts.copy()
    feature_metadata = {}
    long_feature_rows = []

    # Confirm whether any logged fallback rule applies to these features.
    logged_fallback_keys = {indicator_key for _, indicator_key, *_ in STATE_FALLBACKS}

    applicable_fallbacks = set(INDICATOR_KEYS) & logged_fallback_keys

    if applicable_fallbacks:
        raise RuntimeError(
            "A logged fallback applies to a frozen feature. "
            "Review its handling before building the matrix: "
            f"{sorted(applicable_fallbacks)}"
        )

    for prefix, config in FEATURES.items():

        source_rows = (
            district_features
            if config["geography_level"] == "district"
            else state_features
        )

        prepared, metadata = _prepare_feature(
            source_rows,
            prefix,
            config,
            districts,
        )

        feature_metadata[prefix] = metadata

        join_key = config["entity_column"]
        need_column = f"{prefix}_need"

        # Align every feature to district IDs.
        if config["geography_level"] == "district":

            aligned = prepared[["district_id", need_column]].copy()

        else:
            aligned = districts[["district_id", "state_id"]].merge(
                prepared[["state_id", need_column]],
                on="state_id",
                how="left",
                validate="many_to_one",
            )

        aligned["feature_name"] = prefix

        aligned = aligned.rename(columns={need_column: "need_score"})

        long_feature_rows.append(aligned[["district_id", "feature_name", "need_score"]])

        # Keep raw values and source provenance separately.
        # Normalized feature values will come from the pivot below.
        provenance = prepared.drop(columns=[need_column])

        matrix = matrix.merge(
            provenance,
            on=join_key,
            how="left",
            validate=("one_to_one" if join_key == "district_id" else "many_to_one"),
        )

        for flag_column in [
            f"{prefix}_is_imputed",
            f"{prefix}_is_state_context",
        ]:
            if matrix[flag_column].isna().any():
                raise RuntimeError(f"Missing flag values for {flag_column}")

    # Convert long feature records into one row per district.
    feature_long = pd.concat(
        long_feature_rows,
        ignore_index=True,
    )

    if feature_long.duplicated(["district_id", "feature_name"]).any():
        raise RuntimeError(
            "Duplicate district-feature combinations found before pivot."
        )

    # pandas pivot: one row per district, one column per feature.
    feature_wide = feature_long.pivot(
        index="district_id",
        columns="feature_name",
        values="need_score",
    )

    if set(feature_wide.columns) != set(FEATURES):
        raise RuntimeError("Pivot produced an unexpected feature set.")

    if len(feature_wide) != EXPECTED_DISTRICTS:
        raise RuntimeError(
            f"Expected {EXPECTED_DISTRICTS} pivot rows; " f"found {len(feature_wide)}."
        )

    feature_wide = feature_wide.rename(
        columns={prefix: f"{prefix}_need" for prefix in FEATURES}
    )

    matrix = matrix.merge(
        feature_wide,
        left_on="district_id",
        right_index=True,
        how="left",
        validate="one_to_one",
    )

    # Validate the final feature values and provenance.
    for prefix in FEATURES:
        need_column = f"{prefix}_need"

        if matrix[need_column].isna().any():
            raise RuntimeError(f"Missing normalized values in {need_column}")

        if matrix[f"{prefix}_is_imputed"].isna().any():
            raise RuntimeError(f"Missing imputation flags for {prefix}")

    # Domain scores reduce the effect of treating correlated indicators as four
    # unrelated dimensions. The 50:50 domain split is a provisional baseline.
    matrix["education_need"] = (
        matrix["literacy_need"] + matrix["schooling_need"]
    ) / 2.0
    matrix["youth_labour_market_need"] = (
        matrix["unemployment_need"] + matrix["wpr_need"]
    ) / 2.0
    matrix["impact_score_equal_domain_baseline"] = (
        DOMAIN_WEIGHTS["education"] * matrix["education_need"]
        + DOMAIN_WEIGHTS["youth_labour_market"] * matrix["youth_labour_market_need"]
    )

    score_column = "impact_score_equal_domain_baseline"
    if not matrix[score_column].between(0.0, 1.0).all():
        raise RuntimeError("Baseline impact scores fell outside [0, 1].")

    matrix = matrix.sort_values(["state", "district"]).reset_index(drop=True)

    expected_need_columns = [f"{prefix}_need" for prefix in FEATURES]
    if matrix[expected_need_columns].isna().any().any():
        raise RuntimeError("Null normalized feature values found in final matrix.")

    imputation_audit = {}
    for prefix, config in FEATURES.items():
        flag_column = f"{prefix}_is_imputed"
        context_column = f"{prefix}_is_state_context"

        imputed_count = int(matrix[flag_column].sum())
        context_count = int(matrix[context_column].sum())

        imputation_audit[prefix] = {
            "source_geography_level": config["geography_level"],
            "imputed_district_cells": imputed_count,
            "total_district_cells": len(matrix),
            "imputation_rate": float(matrix[flag_column].mean()),
            "state_context_cells": context_count,
        }

        metadata = {
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
            "record_count": int(len(matrix)),
            "unique_districts": int(matrix["district_id"].nunique()),
            "unique_states": int(matrix["state_id"].nunique()),
            "feature_count": len(FEATURES),
            "features": feature_metadata,
            "impact_score_baseline": {
                "status": "provisional_baseline_not_approved_policy",
                "formula": "0.5 * education_need + 0.5 * youth_labour_market_need",
                "domain_weights": DOMAIN_WEIGHTS,
                "effective_indicator_weights": {
                    "literacy": 0.25,
                    "schooling": 0.25,
                    "unemployment": 0.25,
                    "wpr": 0.25,
                },
            },
            "interpretation_notes": [
                "Higher normalized values indicate greater measured need.",
                "NFHS-5 education measures are female education proxies for ages 15-49, not direct youth education measures.",
                "PLFS youth labour-market measures cover ages 15-29 and remain state-level features.",
                "State-level PLFS values are repeated across districts only in this derived matrix; source geography remains labelled state.",
                "NFHS-5 reference period is 2019-21; PLFS reference period is Jan-Dec 2025.",
                "The different reference periods mean this is not a synchronized single-year snapshot.",
                "The baseline weights are provisional and must be approved before production targeting.",
                "The four frozen features have complete direct source coverage; no imputation was required.",
                "PLFS values are repeated as state-level context, not represented as district-level source observations.",
                "State contextual values have is_state_context=True and is_imputed=False.",
                "The approved NFHS state fallback rules apply to other indicators, not these four frozen features.",
            ],
            "imputation_audit": {
                "flag_semantics": (
                    "True means a value substituted for a missing source observation. "
                    "State-level contextual values are not classified as imputed."
                ),
                "logged_fallback_rules_applicable": len(applicable_fallbacks),
                "features": imputation_audit,
            },
        }

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    matrix.to_csv(OUTPUT_CSV, index=False)
    OUTPUT_METADATA.write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    print("District feature matrix export complete")
    print(f"CSV: {OUTPUT_CSV}")
    print(f"Metadata: {OUTPUT_METADATA}")
    print(f"District rows: {len(matrix)}")
    print(f"Unique districts: {matrix['district_id'].nunique()}")
    print(f"Unique states: {matrix['state_id'].nunique()}")
    print(f"Normalized feature columns: {', '.join(expected_need_columns)}")
    print(
        "Provisional baseline impact score range: "
        f"{matrix[score_column].min():.5f} - {matrix[score_column].max():.5f}"
    )
    print("State-level PLFS values retain source_geography_level='state'.")
    print("Raw regional_indicators and district_segments are unchanged.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
