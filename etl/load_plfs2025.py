import argparse
import sys
from pathlib import Path

import pandas as pd
from sqlalchemy import bindparam, text

from app.db.database import engine

BASE_DIR = Path(__file__).resolve().parents[1]

CSV_PATH = BASE_DIR / "data" / "processed" / "plfs_2025_youth_state.csv"

SOURCE_NAME = "PLFS Annual Report 2025"
REFERENCE_PERIOD = "Jan-Dec 2025"

TARGET_STATES = {
    "Maharashtra",
    "Gujarat",
    "Rajasthan",
    "Uttar Pradesh",
    "Haryana",
    "Madhya Pradesh",
    "Karnataka",
    "Tamil Nadu",
    "Telangana",
    "Andhra Pradesh",
    "Bihar",
    "West Bengal",
    "Odisha",
    "Jharkhand",
    "Assam",
}

METRICS = {
    "lfpr": "lfpr",
    "wpr": "wpr",
    "ur": "unemployment_rate",
}

SECTORS = [
    "rural",
    "urban",
    "rural_urban",
]

EXPECTED_COLUMNS = [
    "state",
    *[f"{metric}_{sector}_person" for metric in METRICS for sector in SECTORS],
]


def normalize(value):
    return " ".join(str(value).strip().lower().split())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    if not CSV_PATH.exists():
        raise FileNotFoundError(CSV_PATH)

    df = pd.read_csv(CSV_PATH)

    missing = set(EXPECTED_COLUMNS) - set(df.columns)

    if missing:
        raise RuntimeError(f"Missing CSV columns: {sorted(missing)}")

    df = df[EXPECTED_COLUMNS].copy()

    if df["state"].duplicated().any():
        raise RuntimeError("Duplicate state rows found in CSV.")

    csv_states = {normalize(state) for state in df["state"]}

    expected_states = {normalize(state) for state in TARGET_STATES}

    if csv_states != expected_states:
        raise RuntimeError(
            f"State mismatch. Missing: {expected_states - csv_states}; "
            f"Unexpected: {csv_states - expected_states}"
        )

    numeric_columns = EXPECTED_COLUMNS[1:]

    for column in numeric_columns:
        df[column] = pd.to_numeric(
            df[column],
            errors="raise",
        )

        if df[column].isna().any():
            raise RuntimeError(f"Missing values found in {column}")

        if not df[column].between(0, 100).all():
            raise RuntimeError(f"Values outside 0-100 in {column}")

    with engine.connect() as conn:
        source = (
            conn.execute(
                text("""
                SELECT id
                FROM data_sources
                WHERE source_name = :name
                  AND reference_year = 2025
            """),
                {"name": SOURCE_NAME},
            )
            .mappings()
            .one_or_none()
        )

        if source is None:
            raise RuntimeError(
                "PLFS source not found. Register it in data_sources first."
            )

        state_rows = conn.execute(text("SELECT id, name FROM states")).mappings().all()

    state_lookup = {normalize(row["name"]): row["id"] for row in state_rows}

    records = []

    for _, row in df.iterrows():
        state_name = str(row["state"]).strip()
        state_id = state_lookup.get(normalize(state_name))

        if state_id is None:
            raise RuntimeError(f"State not found in database: {state_name}")

        for metric, prefix in METRICS.items():
            for sector in SECTORS:
                column = f"{metric}_{sector}_person"

                indicator_key = (
                    f"plfs_2025_youth_{prefix}_{sector}_" "person_15_29_usual_ps_ss"
                )

                records.append(
                    {
                        "data_source_id": source["id"],
                        "state_id": state_id,
                        "district_id": None,
                        "indicator_key": indicator_key,
                        "indicator_value": float(row[column]),
                        "unit": "%",
                        "reference_period": REFERENCE_PERIOD,
                        "geography_level": "state",
                    }
                )

    state_ids = list({record["state_id"] for record in records})

    indicator_keys = list({record["indicator_key"] for record in records})

    existing_query = text("""
        SELECT COUNT(*)
        FROM regional_indicators
        WHERE data_source_id = :source_id
          AND geography_level = 'state'
          AND reference_period = :period
          AND state_id IN :state_ids
          AND indicator_key IN :indicator_keys
    """).bindparams(
        bindparam("state_ids", expanding=True),
        bindparam("indicator_keys", expanding=True),
    )

    with engine.connect() as conn:
        existing_count = conn.execute(
            existing_query,
            {
                "source_id": source["id"],
                "period": REFERENCE_PERIOD,
                "state_ids": state_ids,
                "indicator_keys": indicator_keys,
            },
        ).scalar_one()

    new_count = len(records) - existing_count

    print("\nPLFS 2025 ingestion summary")
    print("---------------------------")
    print(f"States: {len(df)}")
    print(f"Indicators per state: {len(METRICS) * len(SECTORS)}")
    print(f"Total observations: {len(records)}")
    print(f"Already existing: {existing_count}")
    print(f"New observations: {new_count}")

    if args.dry_run:
        print("\nDRY RUN: No rows inserted.")
        return 0

    upsert_query = text("""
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
            :district_id,
            :indicator_key,
            :indicator_value,
            :unit,
            :reference_period,
            :geography_level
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

    with engine.begin() as conn:
        conn.execute(upsert_query, records)

    print("\nPLFS 2025 ingestion completed.")
    print(f"Inserted: {new_count}")
    print(f"Updated: {existing_count}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
