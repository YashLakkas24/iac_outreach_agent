import argparse
import hashlib
import re
import sys
from pathlib import Path

import pandas as pd
from sqlalchemy import bindparam, text

from app.db.database import engine

BASE_DIR = Path(__file__).resolve().parents[1]
UNMATCHED_REPORT = (
    BASE_DIR / "data" / "processed" / "unmatched" / "census2011_unmatched_districts.csv"
)
WORKBOOK = BASE_DIR / "data" / "raw" / "census" / "2011-IndiaStateDist-0000.xlsx"

SOURCE_NAME = "Census 2011 District Data"
REFERENCE_PERIOD = "2011"
ALIAS_SOURCE = "Census 2011"

TARGET_STATES = [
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

# Historical Census districts whose boundaries changed
# and whose new child districts exist in the NFHS master.
BOUNDARY_EXCLUSIONS = {
    "Assam": {
        "sonitpur",
        "sivasagar",
        "nagaon",
        "jorhat",
        "dhubri",
        "karbi anglong",
    },
    "Gujarat": {
        "ahmedabad",
        "ahmadabad",
        "bhavnagar",
        "vadodara",
        "jamnagar",
        "junagadh",
        "kheda",
        "panchmahal",
        "panch mahals",
        "rajkot",
        "surendranagar",
    },
    "Haryana": {
        "bhiwani",
    },
    "Madhya Pradesh": {
        "shajapur",
    },
    "Maharashtra": {
        "thane",
    },
    "Uttar Pradesh": {
        "ghaziabad",
        "moradabad",
        "badaun",
        "budaun",
        "muzaffarnagar",
    },
    "West Bengal": {
        "barddhaman",
    },
}


GEOGRAPHY_COLUMNS = {
    "state",
    "district",
    "subdistt",
    "town/village",
    "ward",
    "eb",
    "level",
    "name",
    "tru",
}

# Each group represents one expected historical district.
# Alternative spellings are kept together.
EXPECTED_EXCLUSIONS = {
    "Assam": [
        {"sonitpur"},
        {"sivasagar"},
        {"nagaon"},
        {"jorhat"},
        {"dhubri"},
        {"karbi anglong"},
    ],
    "Gujarat": [
        {"ahmedabad", "ahmadabad"},
        {"bhavnagar"},
        {"vadodara"},
        {"jamnagar"},
        {"junagadh"},
        {"kheda"},
        {"panchmahal", "panch mahals"},
        {"rajkot"},
        {"surendranagar"},
    ],
    "Haryana": [{"bhiwani"}],
    "Madhya Pradesh": [{"shajapur"}],
    "Maharashtra": [{"thane"}],
    "Uttar Pradesh": [
        {"ghaziabad"},
        {"moradabad"},
        {"badaun", "budaun"},
        {"muzaffarnagar"},
    ],
    "West Bengal": [{"barddhaman"}],
}
STATE_ALIASES = {
    "orissa": "Odisha",
}


def normalize(value):
    if pd.isna(value):
        return ""
    return re.sub(r"\s+", " ", str(value)).strip().lower()


def normalize_code(value):
    if pd.isna(value):
        return ""

    try:
        number = float(value)
        if number.is_integer():
            return str(int(number))
    except (TypeError, ValueError):
        pass

    return str(value).strip()


def make_indicator_key(column):
    slug = re.sub(
        r"[^a-z0-9]+",
        "_",
        str(column).lower(),
    ).strip("_")

    digest = hashlib.sha1(str(column).encode("utf-8")).hexdigest()[:8]

    return f"census_2011_{slug[:75]}_{digest}"[:100]


def build_state_mapping(df):
    state_rows = df[
        (df["Level"].map(normalize) == "state") & (df["TRU"].map(normalize) == "total")
    ]

    target_lookup = {normalize(name): name for name in TARGET_STATES}

    code_to_state = {}

    for _, row in state_rows.iterrows():
        code = normalize_code(row["State"])
        source_name = normalize(row["Name"])

        state_name = STATE_ALIASES.get(
            source_name,
            str(row["Name"]).strip(),
        )
        canonical_name = target_lookup.get(normalize(source_name))

        if code and canonical_name:
            code_to_state[code] = canonical_name

    print("Census states recognized:", sorted(set(code_to_state.values())))

    return code_to_state


def load_database_maps(conn):
    source = (
        conn.execute(
            text("""
            SELECT id
            FROM data_sources
            WHERE source_name = :source_name
              AND reference_year = 2011
        """),
            {"source_name": SOURCE_NAME},
        )
        .mappings()
        .one_or_none()
    )

    if source is None:
        raise RuntimeError(
            "Census data source not found. Register it in data_sources first."
        )

    state_rows = conn.execute(text("SELECT id, name FROM states")).mappings().all()

    district_rows = conn.execute(text("""
            SELECT
                d.id,
                d.state_id,
                d.name,
                s.name AS state_name
            FROM districts d
            JOIN states s ON s.id = d.state_id
        """)).mappings().all()

    alias_rows = (
        conn.execute(
            text("""
            SELECT
                da.alias,
                da.district_id,
                d.state_id
            FROM district_aliases da
            JOIN districts d ON d.id = da.district_id
            WHERE lower(btrim(da.source)) = :source
        """),
            {"source": ALIAS_SOURCE.lower()},
        )
        .mappings()
        .all()
    )

    state_ids = {normalize(row["name"]): row["id"] for row in state_rows}

    exact_lookup = {
        (
            row["state_id"],
            normalize(row["name"]),
        ): row["id"]
        for row in district_rows
    }

    alias_lookup = {}

    for row in alias_rows:
        key = (row["state_id"], normalize(row["alias"]))

        if key in alias_lookup and alias_lookup[key] != row["district_id"]:
            raise RuntimeError(f"Ambiguous district alias: {row['alias']}")

        alias_lookup[key] = row["district_id"]

    return (
        source["id"],
        state_ids,
        exact_lookup,
        alias_lookup,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--state",
        choices=TARGET_STATES,
        help="Process only one state.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate matches without inserting data.",
    )
    args = parser.parse_args()

    if not WORKBOOK.exists():
        raise FileNotFoundError(WORKBOOK)

    print("Reading Census 2011 workbook...")

    df = pd.read_excel(
        WORKBOOK,
        sheet_name="Data",
    )

    required = {
        "State",
        "Level",
        "Name",
        "TRU",
    }

    missing_columns = required - set(df.columns)

    if missing_columns:
        raise RuntimeError(f"Missing workbook columns: {sorted(missing_columns)}")

    code_to_state = build_state_mapping(df)

    district_rows = df[
        (df["Level"].map(normalize) == "district")
        & (df["TRU"].map(normalize) == "total")
    ].copy()

    selected_states = [args.state] if args.state else TARGET_STATES

    indicator_columns = []

    numeric_values = {}

    for column in df.columns:
        if normalize(column) in GEOGRAPHY_COLUMNS:
            continue

        numeric_series = pd.to_numeric(
            df[column].astype(str).str.replace(",", "", regex=False),
            errors="coerce",
        )

        if numeric_series.loc[district_rows.index].notna().any():
            indicator_columns.append(column)
            numeric_values[column] = numeric_series

    if not indicator_columns:
        raise RuntimeError("No numeric Census indicator columns found.")

    print(f"District source rows: {len(district_rows)}")
    print(f"Indicator columns: {len(indicator_columns)}")

    with engine.connect() as conn:
        (
            data_source_id,
            state_ids,
            exact_lookup,
            alias_lookup,
        ) = load_database_maps(conn)

    for state in selected_states:
        if normalize(state) not in state_ids:
            raise RuntimeError(f"State missing from database: {state}")

    records = []
    matched_districts = set()
    matched_states = set()
    boundary_excluded = []
    legacy_ap_count = 0
    unmatched = []
    skipped_values = 0

    seen_exclusions = {state: set() for state in selected_states}

    for index, row in district_rows.iterrows():
        state_code = normalize_code(row["State"])
        state_name = code_to_state.get(state_code)

        if not state_name or state_name not in selected_states:
            continue

        district_name = str(row["Name"]).strip()
        district_key = normalize(district_name)

        # 2011 Andhra Pradesh includes the present-day
        # Andhra Pradesh and Telangana territories.
        if state_name == "Andhra Pradesh":
            legacy_ap_count += 1
            continue

        exclusions = BOUNDARY_EXCLUSIONS.get(state_name, set())

        if district_key in exclusions:
            boundary_excluded.append((state_name, district_name))
            seen_exclusions[state_name].add(district_key)
            continue

        state_id = state_ids[normalize(state_name)]

        district_id = exact_lookup.get((state_id, district_key))

        if district_id is None:
            district_id = alias_lookup.get((state_id, district_key))

        if district_id is None:
            unmatched.append((state_name, district_name))
            continue

        matched_districts.add(district_id)
        matched_states.add(state_name)

        for column in indicator_columns:
            value = numeric_values[column].loc[index]

            if pd.isna(value):
                skipped_values += 1
                continue

            unit = "households" if normalize(column) == "no_hh" else "persons"

            records.append(
                {
                    "data_source_id": data_source_id,
                    "state_id": state_id,
                    "district_id": district_id,
                    "indicator_key": make_indicator_key(column),
                    "indicator_value": float(value),
                    "unit": unit,
                    "reference_period": REFERENCE_PERIOD,
                    "geography_level": "district",
                }
            )
    UNMATCHED_REPORT.parent.mkdir(parents=True, exist_ok=True)

    pd.DataFrame(
        unmatched,
        columns=["state", "district"],
    ).to_csv(UNMATCHED_REPORT, index=False)

    print(f"Unmatched report saved: {UNMATCHED_REPORT}")
    # Verify that expected boundary exclusions were actually found.
    missing_exclusions = []

    for state in selected_states:
        for alternatives in EXPECTED_EXCLUSIONS.get(state, []):
            if not (alternatives & seen_exclusions[state]):
                missing_exclusions.append((state, sorted(alternatives)))

    print("\nCensus crosswalk summary")
    print("------------------------")
    print(f"States matched: {len(matched_states)}")
    print(f"Districts matched: {len(matched_districts)}")
    print(f"Boundary exclusions: {len(boundary_excluded)}")
    print(f"Legacy Andhra Pradesh districts skipped: {legacy_ap_count}")
    print(f"Valid observations: {len(records)}")
    print(f"Skipped missing/non-numeric: {skipped_values}")
    print(f"Unmatched districts: {len(unmatched)}")

    if boundary_excluded:
        print("\nBoundary-excluded districts:")
        for state, district in boundary_excluded:
            print(f"  {state}: {district}")

    if unmatched:
        print("\nUnexpected unmatched districts:")
        for state, district in unmatched:
            print(f"  {state}: {district}")

    if missing_exclusions:
        print("\nExpected exclusions not found:")
        for state, alternatives in missing_exclusions:
            print(f"  {state}: {alternatives}")

    if unmatched or missing_exclusions:
        print("\nSTOP: No database rows were inserted.")
        return 1

    if not records:
        print("No observations to insert.")
        return 1

    district_ids = list(matched_districts)

    indicator_keys = list({record["indicator_key"] for record in records})

    existing_query = text("""
        SELECT COUNT(*)
        FROM regional_indicators
        WHERE data_source_id = :source_id
          AND geography_level = 'district'
          AND reference_period = :period
          AND district_id IN :district_ids
          AND indicator_key IN :indicator_keys
    """).bindparams(
        bindparam("district_ids", expanding=True),
        bindparam("indicator_keys", expanding=True),
    )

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
            district_id,
            indicator_key,
            (COALESCE(reference_period, ''))
        )
        WHERE geography_level = 'district'
        DO UPDATE SET
            indicator_value = EXCLUDED.indicator_value,
            unit = EXCLUDED.unit
    """)

    with engine.begin() as conn:
        existing_count = conn.execute(
            existing_query,
            {
                "source_id": data_source_id,
                "period": REFERENCE_PERIOD,
                "district_ids": district_ids,
                "indicator_keys": indicator_keys,
            },
        ).scalar_one()

        estimated_inserted = max(
            0,
            len(records) - existing_count,
        )

        print(f"\nAlready existing: {existing_count}")
        print(f"New observations: {estimated_inserted}")

        if args.dry_run:
            print("\nDRY RUN: No rows inserted.")
            return 0

        batch_size = 2000

        for start in range(0, len(records), batch_size):
            batch = records[start : start + batch_size]
            conn.execute(upsert_query, batch)

    print("\nCensus 2011 ingestion completed.")
    print(f"Inserted: {estimated_inserted}")
    print(f"Updated: {existing_count}")
    print(f"Total processed: {len(records)}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
