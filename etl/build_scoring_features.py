"""Build district-level scoring features with explicit state-level fallback flags.

This is a derived scoring export. It never writes state fallback values into
regional_indicators as district observations.
"""

from pathlib import Path

import pandas as pd
from sqlalchemy import bindparam, text

from app.db.database import engine
from etl.gap_resolution_config import (
    EXPECTED_FALLBACK_COUNT,
    NFHS_STATE_SOURCE_NAME,
    STATE_FALLBACKS,
    is_excluded_from_common_score,
)

BASE_DIR = Path(__file__).resolve().parents[1]
OUTPUT_PATH = BASE_DIR / "data" / "processed" / "district_scoring_features.csv"

DISTRICT_SOURCE_NAMES = (
    "NFHS-5 District Factsheets",
    "Census 2011 District Data",
)

DISTRICTS_SQL = text("""
    SELECT
        s.id::text AS state_id,
        s.name AS state,
        d.id::text AS district_id,
        d.name AS district
    FROM districts d
    JOIN states s ON s.id = d.state_id
    ORDER BY s.name, d.name
""")

DISTRICT_FEATURES_SQL = text("""
    SELECT
        s.id::text AS state_id,
        s.name AS state,
        d.id::text AS district_id,
        d.name AS district,
        ri.indicator_key,
        ri.indicator_value::double precision AS feature_value,
        ri.unit,
        ds.source_name,
        ds.source_url AS evidence_url,
        ri.reference_period AS source_reference_period
    FROM regional_indicators ri
    JOIN data_sources ds ON ds.id = ri.data_source_id
    JOIN states s ON s.id = ri.state_id
    JOIN districts d ON d.id = ri.district_id
    WHERE ri.geography_level = 'district'
      AND ds.source_name IN :source_names
    ORDER BY s.name, d.name, ri.indicator_key
""").bindparams(bindparam("source_names", expanding=True))

STATE_FEATURES_SQL = text("""
    SELECT
        s.id::text AS state_id,
        s.name AS state,
        ri.indicator_key,
        ri.indicator_value::double precision AS feature_value,
        ri.unit,
        ds.source_name,
        ri.reference_period AS source_reference_period
    FROM regional_indicators ri
    JOIN data_sources ds ON ds.id = ri.data_source_id
    JOIN states s ON s.id = ri.state_id
    WHERE ri.geography_level = 'state'
      AND ri.district_id IS NULL
      AND ds.source_name = :source_name
    ORDER BY s.name, ri.indicator_key
""")

OUTPUT_COLUMNS = [
    "state_id",
    "state",
    "district_id",
    "district",
    "indicator_key",
    "feature_value",
    "unit",
    "source_name",
    "source_reference_period",
    "source_geography_level",
    "is_imputed",
    "imputation_method",
    "evidence_url",
]


def main() -> int:
    with engine.connect() as conn:
        districts = pd.read_sql_query(DISTRICTS_SQL, conn)
        direct = pd.read_sql_query(
            DISTRICT_FEATURES_SQL,
            conn,
            params={"source_names": list(DISTRICT_SOURCE_NAMES)},
        )
        state_source = pd.read_sql_query(
            STATE_FEATURES_SQL,
            conn,
            params={"source_name": NFHS_STATE_SOURCE_NAME},
        )

    if districts.empty:
        raise RuntimeError("No districts found in the database.")

    if len(state_source) != EXPECTED_FALLBACK_COUNT:
        raise RuntimeError(
            f"Expected {EXPECTED_FALLBACK_COUNT} state factsheet observations; "
            f"found {len(state_source)}. Run "
            "python -m etl.load_nfhs5_state_fallbacks first."
        )

    # Verify the stored source observations exactly match the reviewed values.
    expected = {
        (state, indicator_key): (float(value), reference_period)
        for state, indicator_key, value, reference_period, _ in STATE_FALLBACKS
    }
    stored = {
        (row.state, row.indicator_key): (
            float(row.feature_value),
            row.source_reference_period,
        )
        for row in state_source.itertuples(index=False)
    }
    if stored != expected:
        raise RuntimeError(
            "NFHS state factsheet values differ from the approved configuration. "
            "Do not build scoring features until reconciled."
        )

    direct = direct[
        ~direct["indicator_key"].map(is_excluded_from_common_score)
    ].copy()
    direct["source_geography_level"] = "district"
    direct["is_imputed"] = False
    direct["imputation_method"] = None

    # Only the approved 16 state-indicator pairs can generate scoring fallbacks.
    approved = {
        (state, indicator_key): evidence_url
        for state, indicator_key, _, _, evidence_url in STATE_FALLBACKS
    }
    direct_pairs = set(zip(direct["district_id"], direct["indicator_key"]))

    fallback_rows = []
    for row in state_source.itertuples(index=False):
        key = (row.state, row.indicator_key)
        if key not in approved:
            raise RuntimeError(
                f"Unexpected state-level NFHS feature found: {key}"
            )

        state_districts = districts[districts["state_id"] == row.state_id]
        if state_districts.empty:
            raise RuntimeError(f"No districts found for state {row.state}.")

        for district in state_districts.itertuples(index=False):
            # Never replace an observed district value with a state fallback.
            if (district.district_id, row.indicator_key) in direct_pairs:
                continue

            fallback_rows.append(
                {
                    "state_id": row.state_id,
                    "state": row.state,
                    "district_id": district.district_id,
                    "district": district.district,
                    "indicator_key": row.indicator_key,
                    "feature_value": float(row.feature_value),
                    "unit": row.unit,
                    "source_name": row.source_name,
                    "source_reference_period": row.source_reference_period,
                    "source_geography_level": "state",
                    "is_imputed": True,
                    "imputation_method": "state_value",
                    "evidence_url": approved[key],
                }
            )

    direct = direct[OUTPUT_COLUMNS]
    fallbacks = pd.DataFrame(fallback_rows, columns=OUTPUT_COLUMNS)
    result = pd.concat([direct, fallbacks], ignore_index=True)

    duplicate_mask = result.duplicated(
        ["district_id", "indicator_key"], keep=False
    )
    if duplicate_mask.any():
        duplicates = result.loc[
            duplicate_mask, ["state", "district", "indicator_key"]
        ]
        raise RuntimeError(
            "Duplicate scoring features detected:\n"
            + duplicates.to_string(index=False)
        )

    leaked = sorted(
        {
            key
            for key in result["indicator_key"].unique()
            if is_excluded_from_common_score(key)
        }
    )
    if leaked:
        raise RuntimeError(f"Excluded indicators leaked into scoring export: {leaked}")

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    result.sort_values(
        ["state", "district", "indicator_key"]
    ).to_csv(OUTPUT_PATH, index=False)

    imputed_count = int(result["is_imputed"].sum())
    print("District scoring feature export complete")
    print(f"Output: {OUTPUT_PATH}")
    print(f"Direct district features: {len(direct)}")
    print(f"Flagged state-value fallbacks: {imputed_count}")
    print(f"Total scoring features: {len(result)}")
    print("Raw regional_indicators and district coverage are unchanged.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
