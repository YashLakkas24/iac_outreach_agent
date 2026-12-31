"""Load reviewed NFHS-5 state factsheet values at state geography only."""

from decimal import Decimal

from sqlalchemy import text

from app.db.database import engine
from etl.gap_resolution_config import (
    EXPECTED_FALLBACK_COUNT,
    NFHS_REFERENCE_YEAR,
    NFHS_STATE_SOURCE_NAME,
    PHASE_I_URL,
    PHASE_II_URL,
    STATE_FALLBACKS,
)

PUBLISHER = "Ministry of Health & Family Welfare, Government of India"
SOURCE_NOTES = (
    "Sixteen reviewed NFHS-5 state totals, transcribed from official Phase-I "
    f"factsheets ({PHASE_I_URL}) and Phase-II factsheets ({PHASE_II_URL}). "
    "These are state-geography source observations, not district imputations."
)

SOURCE_LOOKUP_SQL = text("""
    SELECT id
    FROM data_sources
    WHERE source_name = :source_name
      AND reference_year = :reference_year
""")

SOURCE_INSERT_SQL = text("""
    INSERT INTO data_sources (
        source_name, publisher, source_url, reference_year, notes
    )
    VALUES (
        :source_name, :publisher, :source_url, :reference_year, :notes
    )
    RETURNING id
""")

STATE_UPSERT_SQL = text("""
    INSERT INTO regional_indicators (
        data_source_id,
        state_id,
        district_id,
        indicator_key,
        indicator_value,
        unit,
        reference_period,
        geography_level
    )
    VALUES (
        :data_source_id,
        :state_id,
        NULL,
        :indicator_key,
        :indicator_value,
        '%',
        :reference_period,
        'state'
    )
    ON CONFLICT (
        data_source_id,
        state_id,
        indicator_key,
        (COALESCE(reference_period, ''))
    )
    WHERE geography_level = 'state'
    DO UPDATE SET
        indicator_value = EXCLUDED.indicator_value,
        unit = EXCLUDED.unit
""")


def main() -> int:
    if len(STATE_FALLBACKS) != EXPECTED_FALLBACK_COUNT:
        raise RuntimeError(
            f"Expected {EXPECTED_FALLBACK_COUNT} fallback definitions; "
            f"found {len(STATE_FALLBACKS)}."
        )

    state_indicator_pairs = [
        (state, indicator_key) for state, indicator_key, *_ in STATE_FALLBACKS
    ]
    if len(state_indicator_pairs) != len(set(state_indicator_pairs)):
        raise RuntimeError("Duplicate state/indicator fallback definition.")

    with engine.begin() as conn:
        matching_sources = (
            conn.execute(
                SOURCE_LOOKUP_SQL,
                {
                    "source_name": NFHS_STATE_SOURCE_NAME,
                    "reference_year": NFHS_REFERENCE_YEAR,
                },
            )
            .scalars()
            .all()
        )

        if len(matching_sources) > 1:
            raise RuntimeError(
                f"Found {len(matching_sources)} data_sources rows for "
                f"{NFHS_STATE_SOURCE_NAME!r} and {NFHS_REFERENCE_YEAR}."
            )

        if matching_sources:
            source_id = matching_sources[0]
        else:
            source_id = conn.execute(
                SOURCE_INSERT_SQL,
                {
                    "source_name": NFHS_STATE_SOURCE_NAME,
                    "publisher": PUBLISHER,
                    "source_url": PHASE_I_URL,
                    "reference_year": NFHS_REFERENCE_YEAR,
                    "notes": SOURCE_NOTES,
                },
            ).scalar_one()

        state_rows = conn.execute(text("SELECT id, name FROM states")).mappings().all()
        state_ids = {row["name"]: row["id"] for row in state_rows}

        required_states = {state for state, *_ in STATE_FALLBACKS}
        missing_states = sorted(required_states - set(state_ids))
        if missing_states:
            raise RuntimeError(f"States missing from database: {missing_states}")

        payload = [
            {
                "data_source_id": source_id,
                "state_id": state_ids[state],
                "indicator_key": indicator_key,
                "indicator_value": Decimal(str(value)),
                "reference_period": reference_period,
            }
            for state, indicator_key, value, reference_period, _ in STATE_FALLBACKS
        ]

        before_count = conn.execute(
            text("""
                SELECT COUNT(*)
                FROM regional_indicators
                WHERE data_source_id = :source_id
            """),
            {"source_id": source_id},
        ).scalar_one()

        conn.execute(STATE_UPSERT_SQL, payload)

        after_count = conn.execute(
            text("""
                SELECT COUNT(*)
                FROM regional_indicators
                WHERE data_source_id = :source_id
            """),
            {"source_id": source_id},
        ).scalar_one()

        state_rows_count = conn.execute(
            text("""
                SELECT COUNT(*)
                FROM regional_indicators
                WHERE data_source_id = :source_id
                  AND geography_level = 'state'
                  AND district_id IS NULL
            """),
            {"source_id": source_id},
        ).scalar_one()

        if state_rows_count != EXPECTED_FALLBACK_COUNT:
            raise RuntimeError(
                f"Expected exactly {EXPECTED_FALLBACK_COUNT} state rows, "
                f"found {state_rows_count}."
            )

    print("NFHS-5 state factsheet loading complete")
    print(f"State observations defined: {len(payload)}")
    print(f"Source rows before: {before_count}")
    print(f"Source rows after: {after_count}")
    print("Geography: state (district_id = NULL)")
    print("These are raw state source observations, not imputed district rows.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
