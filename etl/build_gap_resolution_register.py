"""Generate the auditable gap-resolution register from the DB coverage CSV."""

from pathlib import Path

import pandas as pd

from etl.gap_resolution_config import (
    EXPECTED_FALLBACK_COUNT,
    NFHS_GLOBAL_EXCLUSIONS,
    STATE_FALLBACKS,
)

BASE_DIR = Path(__file__).resolve().parents[1]
INPUT_PATH = BASE_DIR / "data" / "processed" / "indicator_state_coverage.csv"
OUTPUT_PATH = BASE_DIR / "data" / "processed" / "gap_resolution_register.csv"

FALLBACK_LOOKUP = {
    (state, indicator_key): {
        "value": value,
        "reference_period": reference_period,
        "evidence_url": evidence_url,
    }
    for state, indicator_key, value, reference_period, evidence_url in STATE_FALLBACKS
}

OUTPUT_COLUMNS = [
    "indicator_key",
    "state",
    "coverage_pct",
    "decision",
    "imputed_value",
    "imputed_unit",
    "imputation_method",
    "source_geography",
    "source_reference_period",
    "evidence_url",
    "resolution_reason",
]


def main() -> int:
    if not INPUT_PATH.exists():
        raise FileNotFoundError(
            f"Coverage report not found: {INPUT_PATH}. "
            "Run python -m etl.coverage_report first."
        )

    coverage = pd.read_csv(INPUT_PATH)
    if "indicator_key" not in coverage.columns:
        raise RuntimeError("Coverage CSV must contain indicator_key.")

    state_columns = [column for column in coverage.columns if column != "indicator_key"]
    if len(state_columns) != 15:
        raise RuntimeError(
            f"Expected 15 state columns in coverage matrix, found {len(state_columns)}."
        )

    rows = []
    for record in coverage.to_dict(orient="records"):
        indicator_key = str(record["indicator_key"])
        for state in state_columns:
            pct = float(record[state])
            if pct != 0.0:
                continue

            row = {
                "indicator_key": indicator_key,
                "state": state,
                "coverage_pct": pct,
                "decision": "",
                "imputed_value": "",
                "imputed_unit": "",
                "imputation_method": "",
                "source_geography": "",
                "source_reference_period": "",
                "evidence_url": "",
                "resolution_reason": "",
            }

            if indicator_key.startswith("census_2011_"):
                row.update(
                    {
                        "decision": "DROP_FROM_COMMON_SCORING",
                        "source_geography": "district",
                        "evidence_url": (
                            "https://github.com/YashLakkas24/iac_outreach_agent/"
                            "blob/main/etl/load_census2011.py"
                        ),
                        "resolution_reason": (
                            "Census 2011 records undivided Andhra Pradesh. Its "
                            "district-level records cannot be assigned reliably to "
                            "present-day Andhra Pradesh and Telangana. Exclude this "
                            "indicator from the common 15-state score; retain the "
                            "original source observations."
                        ),
                    }
                )
            elif indicator_key in NFHS_GLOBAL_EXCLUSIONS:
                row.update(
                    {
                        "decision": "DROP_FROM_COMMON_SCORING",
                        "source_geography": "state",
                        "evidence_url": (
                            "https://www.mohfw.gov.in/sites/default/files/"
                            "NFHS-5_Phase-II_0.pdf"
                        ),
                        "resolution_reason": (
                            "Tamil Nadu has no NFHS-5 state estimate for this "
                            "indicator. Exclude it globally for comparable scoring; "
                            "do not substitute the older NFHS-4 estimate."
                        ),
                    }
                )
            else:
                fallback = FALLBACK_LOOKUP.get((state, indicator_key))
                if fallback is None:
                    raise RuntimeError(
                        "No approved resolution for missing cell: "
                        f"{indicator_key} / {state}"
                    )
                row.update(
                    {
                        "decision": "STATE_VALUE_FALLBACK_FOR_SCORING",
                        "imputed_value": fallback["value"],
                        "imputed_unit": "%",
                        "imputation_method": "state_value",
                        "source_geography": "state",
                        "source_reference_period": fallback["reference_period"],
                        "evidence_url": fallback["evidence_url"],
                        "resolution_reason": (
                            "Use the official NFHS-5 state total only as a scoring "
                            "fallback. Preserve the source observation at state "
                            "geography and flag derived district features as "
                            "imputed, retaining provenance."
                        ),
                    }
                )
            rows.append(row)

    result = pd.DataFrame(rows, columns=OUTPUT_COLUMNS)
    if len(result) != 188:
        raise RuntimeError(f"Expected 188 gap rows, found {len(result)}.")

    fallback_rows = result[result["decision"] == "STATE_VALUE_FALLBACK_FOR_SCORING"]
    census_keys = {
        key
        for key in result["indicator_key"].unique()
        if key.startswith("census_2011_")
    }
    if len(fallback_rows) != EXPECTED_FALLBACK_COUNT:
        raise RuntimeError(
            f"Expected {EXPECTED_FALLBACK_COUNT} fallback cells, found {len(fallback_rows)}."
        )
    if len(census_keys) != 85:
        raise RuntimeError(
            f"Expected 85 Census indicators in the gap set, found {len(census_keys)}."
        )

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    result.sort_values(["decision", "indicator_key", "state"]).to_csv(
        OUTPUT_PATH, index=False
    )

    print(f"Gap register saved: {OUTPUT_PATH}")
    print(f"Gap cells: {len(result)}")
    print(f"State fallback cells: {len(fallback_rows)}")
    print(f"Dropped cells: {(result['decision'] == 'DROP_FROM_COMMON_SCORING').sum()}")
    print(f"Census indicators excluded: {len(census_keys)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
