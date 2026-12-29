import argparse
import hashlib
import math
import re
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

import pandas as pd
from sqlalchemy import bindparam, text

from app.db.database import engine

BASE_DIR = Path(__file__).resolve().parents[1]

UNMATCHED_REPORT = (
    BASE_DIR / "data" / "processed" / "unmatched" / "nfhs5_unmatched_districts.csv"
)
SOURCE_FILE = Path("data/raw/nfhs/NFHS_5_India_Districts_Factsheet_Data.xls")

SOURCE_NAME = "NFHS-5 District Factsheets"
REFERENCE_YEAR = 2021
REFERENCE_PERIOD = "2019-21"

STATES = [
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
]

STATE_ALIASES = {
    "maharastra": "maharashtra",
}


UPSERT_SQL = text("""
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
        'district'
    )
    ON CONFLICT (
        data_source_id,
        district_id,
        indicator_key,
        (COALESCE(reference_period, ''))
    )
    WHERE geography_level = 'district'
    DO UPDATE SET
        indicator_value = EXCLUDED.indicator_value,
        unit = EXCLUDED.unit
""")

COUNT_SQL = text("""
    SELECT COUNT(*)
    FROM regional_indicators
    WHERE data_source_id = :data_source_id
      AND district_id IN :district_ids
""").bindparams(bindparam("district_ids", expanding=True))


def normalize(value):
    """Lowercase, trim and collapse whitespace."""
    if pd.isna(value):
        return ""

    return re.sub(r"\s+", " ", str(value)).strip().casefold()


def make_indicator_key(label):
    """Create a stable indicator key within VARCHAR(100)."""
    slug = re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_")
    digest = hashlib.sha1(label.encode("utf-8")).hexdigest()[:10]

    return f"{(slug or 'indicator')[:89]}_{digest}"


def get_unit(label):
    if "%" in label:
        return "%"

    if re.search(r"\bRs\.", label, re.IGNORECASE):
        return "INR"

    return None


def load_workbook(target_states):
    if not SOURCE_FILE.exists():
        raise FileNotFoundError(f"NFHS-5 file not found: {SOURCE_FILE}")

    df = pd.read_excel(
        SOURCE_FILE,
        sheet_name="Sheet1",
        engine="calamine",
    )

    required = {"District Names", "State/UT"}

    if not required.issubset(df.columns):
        raise ValueError(f"Missing required columns: {required - set(df.columns)}")

    # Normalize source state names.
    df["source_state_normalized"] = df["State/UT"].map(normalize)

    # Apply the known NFHS spelling correction.
    df["source_state_normalized"] = df["source_state_normalized"].replace(STATE_ALIASES)

    canonical_states = {normalize(state): state for state in STATES}

    df["state_name"] = df["source_state_normalized"].map(canonical_states)

    # Keep only the selected project states.
    df = df[df["state_name"].isin(target_states)].copy()

    df["district_name_normalized"] = df["District Names"].map(normalize)

    df = df[df["district_name_normalized"] != ""]

    if df.empty:
        raise ValueError("No NFHS-5 rows found for the selected states.")

    duplicates = df.duplicated(
        ["state_name", "district_name_normalized"],
        keep=False,
    )

    if duplicates.any():
        print("Duplicate source district records:")
        print(
            df.loc[
                duplicates,
                ["State/UT", "District Names"],
            ].to_string(index=False)
        )
        raise ValueError("Duplicate district records found.")

    indicator_columns = [
        col
        for col in df.columns
        if col
        not in {
            "District Names",
            "State/UT",
            "source_state_normalized",
            "state_name",
            "district_name_normalized",
        }
    ]

    indicator_keys = [make_indicator_key(col) for col in indicator_columns]

    if len(indicator_keys) != len(set(indicator_keys)):
        raise ValueError("Duplicate generated indicator keys.")

    return df, indicator_columns


def load_database_mappings(target_states):
    with engine.connect() as conn:
        state_rows = conn.execute(text("SELECT id, name FROM states")).mappings().all()

        district_rows = conn.execute(text("""
                SELECT id, state_id, name
                FROM districts
            """)).mappings().all()

        alias_rows = conn.execute(text("""
                SELECT da.alias, da.district_id, d.state_id
                FROM district_aliases da
                JOIN districts d ON d.id = da.district_id
            """)).mappings().all()

        source_rows = (
            conn.execute(
                text("""
                SELECT id
                FROM data_sources
                WHERE source_name = :source_name
                  AND reference_year = :reference_year
            """),
                {
                    "source_name": SOURCE_NAME,
                    "reference_year": REFERENCE_YEAR,
                },
            )
            .scalars()
            .all()
        )

    if len(source_rows) != 1:
        raise ValueError(
            f"Expected exactly one NFHS-5 data source, found {len(source_rows)}."
        )

    state_lookup = {normalize(row["name"]): row["id"] for row in state_rows}

    missing_states = [
        state for state in target_states if normalize(state) not in state_lookup
    ]

    if missing_states:
        raise ValueError(f"States missing from database: {missing_states}")

    # Exact district-name lookup, scoped by state.
    district_lookup = defaultdict(set)

    for row in district_rows:
        key = (
            row["state_id"],
            normalize(row["name"]),
        )
        district_lookup[key].add(row["id"])

    # Alias lookup, also scoped by state.
    alias_lookup = defaultdict(set)

    for row in alias_rows:
        key = (
            row["state_id"],
            normalize(row["alias"]),
        )
        alias_lookup[key].add(row["district_id"])

    return state_lookup, district_lookup, alias_lookup, source_rows[0]


def match_districts(
    df,
    state_lookup,
    district_lookup,
    alias_lookup,
):
    matched = []
    unmatched = []

    for index, row in df.iterrows():
        state_name = row["state_name"]
        district_name = row["District Names"]

        state_id = state_lookup[normalize(state_name)]

        key = (
            state_id,
            normalize(district_name),
        )

        candidates = district_lookup.get(key, set())

        if len(candidates) == 1:
            district_id = next(iter(candidates))

        elif len(candidates) > 1:
            unmatched.append((state_name, district_name, "Ambiguous exact match"))
            continue

        else:
            candidates = alias_lookup.get(key, set())

            if len(candidates) == 1:
                district_id = next(iter(candidates))

            elif len(candidates) > 1:
                unmatched.append((state_name, district_name, "Ambiguous alias match"))
                continue

            else:
                unmatched.append((state_name, district_name, "No matching district"))
                continue

        matched.append(
            {
                "index": index,
                "state_id": state_id,
                "district_id": district_id,
            }
        )

    return matched, unmatched


def build_observations(df, indicator_columns, matched, data_source_id):
    observations = []
    skipped = 0

    for column in indicator_columns:
        numeric_values = pd.to_numeric(
            df[column],
            errors="coerce",
        )

        indicator_key = make_indicator_key(column)
        unit = get_unit(column)

        for match in matched:
            index = match["index"]
            value = numeric_values.at[index]

            if pd.isna(value) or not math.isfinite(float(value)):
                skipped += 1
                continue

            observations.append(
                {
                    "data_source_id": data_source_id,
                    "state_id": match["state_id"],
                    "district_id": match["district_id"],
                    "indicator_key": indicator_key,
                    "indicator_value": Decimal(str(value)),
                    "unit": unit,
                    "reference_period": REFERENCE_PERIOD,
                }
            )

    return observations, skipped


def run_loader(target_states):
    print("Loading NFHS-5 workbook...")

    df, indicator_columns = load_workbook(target_states)

    (
        state_lookup,
        district_lookup,
        alias_lookup,
        data_source_id,
    ) = load_database_mappings(target_states)

    matched, unmatched = match_districts(
        df,
        state_lookup,
        district_lookup,
        alias_lookup,
    )

    print(f"Source district rows: {len(df)}")
    print(f"Matched districts: {len(matched)}")
    print(f"Indicator columns: {len(indicator_columns)}")
    print(f"Unmatched districts: {len(unmatched)}")
    UNMATCHED_REPORT.parent.mkdir(parents=True, exist_ok=True)

    pd.DataFrame(
        unmatched,
        columns=["state", "district", "reason"],
    ).to_csv(UNMATCHED_REPORT, index=False)

    print(f"Unmatched report saved: {UNMATCHED_REPORT}")
    if unmatched:
        print("\nUnmatched district names:")

        for state, district, reason in unmatched:
            print(f"  {state} | {district} | {reason}")

        raise SystemExit("Loader stopped. No observations were inserted.")

    observations, skipped = build_observations(
        df,
        indicator_columns,
        matched,
        data_source_id,
    )

    district_ids = list({item["district_id"] for item in matched})

    if not observations:
        raise SystemExit("No numeric observations found.")

    with engine.begin() as conn:
        before_count = conn.execute(
            COUNT_SQL,
            {
                "data_source_id": data_source_id,
                "district_ids": district_ids,
            },
        ).scalar_one()

        batch_size = 1000

        for start in range(0, len(observations), batch_size):
            batch = observations[start : start + batch_size]
            conn.execute(UPSERT_SQL, batch)

        after_count = conn.execute(
            COUNT_SQL,
            {
                "data_source_id": data_source_id,
                "district_ids": district_ids,
            },
        ).scalar_one()

    inserted = after_count - before_count
    updated = len(observations) - inserted

    print("\nNFHS-5 ingestion summary")
    print("------------------------")
    print(f"States processed: {len(target_states)}")
    print(f"Districts matched: {len(matched)}")
    print(f"Indicator columns: {len(indicator_columns)}")
    print(f"Valid observations: {len(observations)}")
    print(f"Inserted: {inserted}")
    print(f"Updated: {updated}")
    print(f"Skipped missing/non-numeric: {skipped}")
    print(f"Unmatched districts: {len(unmatched)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--state",
        help="Process one state only. Omit to process all 15 states.",
    )

    args = parser.parse_args()

    if args.state and args.state not in STATES:
        parser.error(f"State must be one of: {', '.join(STATES)}")

    selected_states = [args.state] if args.state else STATES

    run_loader(selected_states)
