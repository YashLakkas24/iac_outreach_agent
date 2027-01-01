"""Persist district targeting artifacts to PostgreSQL.

Dry-run:
    python -m etl.load_district_segments --program-id <UUID> --dry-run

Commit:
    python -m etl.load_district_segments --program-id <UUID> --commit
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import uuid

from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

import pandas as pd

from sqlalchemy import bindparam, text

from app.db.database import engine

BASE_DIR = Path(__file__).resolve().parents[1]
PROCESSED_DIR = BASE_DIR / "data" / "processed"

SEGMENTS_CSV = PROCESSED_DIR / "district_segments.csv"
SEGMENTS_METADATA = PROCESSED_DIR / "district_segments_metadata.json"

SUPPORTED_CHANNELS = {"whatsapp", "email", "sms", "voice"}

REQUIRED_COLUMNS = {
    "district_id",
    "state_id",
    "district",
    "state",
    "impact_score",
    "cluster_id",
    "persona_label",
    "preferred_channel",
    "model_version",
    "model_feature_set",
    "scoring_model_version",
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()

    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


def normalize_uuid(value: Any, field: str) -> str:
    if pd.isna(value):
        raise RuntimeError(f"{field} contains a null UUID.")

    try:
        return str(uuid.UUID(str(value).strip()))
    except ValueError as exc:
        raise RuntimeError(f"Invalid UUID in {field}: {value!r}") from exc


def read_metadata() -> dict[str, Any]:
    if not SEGMENTS_METADATA.exists():
        raise FileNotFoundError(SEGMENTS_METADATA)

    metadata = json.loads(SEGMENTS_METADATA.read_text(encoding="utf-8"))

    if not isinstance(metadata, dict):
        raise RuntimeError("Segmentation metadata must be a JSON object.")

    return metadata


def load_artifacts(
    expected_districts: int,
    expected_states: int,
) -> tuple[pd.DataFrame, dict[str, Any]]:

    if not SEGMENTS_CSV.exists():
        raise FileNotFoundError(SEGMENTS_CSV)

    metadata = read_metadata()

    df = pd.read_csv(
        SEGMENTS_CSV,
        dtype={
            "district_id": "string",
            "state_id": "string",
        },
    )

    missing = REQUIRED_COLUMNS - set(df.columns)

    if missing:
        raise RuntimeError(f"Segmentation CSV is missing columns: {sorted(missing)}")

    if len(df) != expected_districts:
        raise RuntimeError(f"Expected {expected_districts} rows, found {len(df)}.")

    # Validate district and state UUIDs.
    df["district_id"] = df["district_id"].map(
        lambda value: normalize_uuid(value, "district_id")
    )

    df["state_id"] = df["state_id"].map(lambda value: normalize_uuid(value, "state_id"))

    if df["district_id"].duplicated().any():
        raise RuntimeError("Duplicate district IDs found.")

    if df["state_id"].nunique() != expected_states:
        raise RuntimeError(
            f"Expected {expected_states} states, " f"found {df['state_id'].nunique()}."
        )

    for column in ("district", "state", "persona_label"):
        if df[column].isna().any():
            raise RuntimeError(f"{column} contains null values.")

        if df[column].astype(str).str.strip().eq("").any():
            raise RuntimeError(f"{column} contains blank values.")

    if df["persona_label"].astype(str).str.len().gt(100).any():
        raise RuntimeError("persona_label exceeds VARCHAR(100).")

    # Validate impact scores.
    df["impact_score"] = pd.to_numeric(
        df["impact_score"],
        errors="raise",
    )

    if not all(
        math.isfinite(float(value)) and 0 <= float(value) <= 1
        for value in df["impact_score"]
    ):
        raise RuntimeError("Invalid impact_score values.")

    # Validate cluster IDs.
    cluster_values = pd.to_numeric(
        df["cluster_id"],
        errors="raise",
    )

    if (
        cluster_values.isna().any()
        or (cluster_values < 0).any()
        or (cluster_values % 1 != 0).any()
    ):
        raise RuntimeError("Invalid cluster_id values.")

    df["cluster_id"] = cluster_values.astype(int)

    # Validate channel assignments.
    df["preferred_channel"] = (
        df["preferred_channel"].astype(str).str.strip().str.lower()
    )

    invalid_channels = set(df["preferred_channel"]) - SUPPORTED_CHANNELS

    if invalid_channels:
        raise RuntimeError(f"Unsupported channels: {sorted(invalid_channels)}")

    # Validate model provenance.
    for column in (
        "model_version",
        "model_feature_set",
        "scoring_model_version",
    ):
        if df[column].isna().any():
            raise RuntimeError(f"{column} contains null values.")

        if df[column].nunique() != 1:
            raise RuntimeError(f"Expected one {column} across the segmentation output.")

    if metadata.get("model_version") != df["model_version"].iloc[0]:
        raise RuntimeError("Model version mismatch between CSV and metadata.")

    if metadata.get("feature_set") != df["model_feature_set"].iloc[0]:
        raise RuntimeError("Feature set mismatch between CSV and metadata.")

    parameters = metadata.get("parameters", {})

    if parameters.get("n_clusters") != df["cluster_id"].nunique():
        raise RuntimeError("Cluster count does not match metadata.")

    # Validate persona mapping.
    persona_mapping = metadata.get("persona_mapping", {})

    for cluster_id, group in df.groupby("cluster_id"):
        mapping = persona_mapping.get(str(cluster_id))

        if not mapping:
            raise RuntimeError(f"Missing persona mapping for cluster {cluster_id}.")

        if set(group["persona_label"]) != {mapping.get("persona_label")}:
            raise RuntimeError(f"Persona mismatch for cluster {cluster_id}.")

    # Validate scoring provenance.
    impact_metadata = metadata.get("impact_score", {})

    scoring_version = impact_metadata.get("scoring_model_version")

    if scoring_version != df["scoring_model_version"].iloc[0]:
        raise RuntimeError("Scoring model version mismatch.")

    if not isinstance(impact_metadata.get("weights"), dict):
        raise RuntimeError("Impact-score weights missing from metadata.")

    # Validate the operational channel policy.
    channel_policy = metadata.get("channel_policy", {})

    if not isinstance(channel_policy, dict):
        raise RuntimeError("Channel policy missing from metadata.")

    configured_channel = channel_policy.get("default_preferred_channel")

    if configured_channel not in SUPPORTED_CHANNELS:
        raise RuntimeError("Invalid default channel in metadata.")

    if set(df["preferred_channel"]) != {configured_channel}:
        raise RuntimeError(
            "CSV channel assignments do not match the configured policy."
        )

    if channel_policy.get("is_candidate_specific_preference") is not False:
        raise RuntimeError("District channel must not represent candidate preference.")

    if channel_policy.get("requires_candidate_channel_consent") is not True:
        raise RuntimeError("Candidate channel consent must remain mandatory.")

    return df, metadata


def prepare_provenance(
    program_id: str,
    metadata: dict[str, Any],
) -> tuple[str, dict[str, Any]]:

    csv_hash = sha256_file(SEGMENTS_CSV)
    metadata_hash = sha256_file(SEGMENTS_METADATA)

    impact = metadata["impact_score"]
    channel_policy = metadata["channel_policy"]

    fingerprint_payload = {
        "program_id": program_id,
        "csv_sha256": csv_hash,
        "model_version": metadata["model_version"],
        "feature_set": metadata["feature_set"],
        "features": metadata.get("features", []),
        "algorithm": metadata.get("algorithm"),
        "parameters": metadata.get("parameters", {}),
        "scoring_model_version": impact["scoring_model_version"],
        "weights": impact["weights"],
        "channel_policy": channel_policy,
    }

    fingerprint_json = json.dumps(
        fingerprint_payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )

    fingerprint = hashlib.sha256(fingerprint_json.encode("utf-8")).hexdigest()

    criteria = {
        "run_type": "district_targeting_segmentation",
        "run_fingerprint": fingerprint,
        "model_version": metadata["model_version"],
        "feature_set": metadata["feature_set"],
        "features": metadata.get("features", []),
        "algorithm": metadata.get("algorithm"),
        "parameters": metadata.get("parameters", {}),
        "selection_evidence": metadata.get("selection_evidence", {}),
        "persona_mapping": metadata.get("persona_mapping", {}),
        "scoring": impact,
        "channel_policy": channel_policy,
        "source_feature_metadata": metadata.get("source_feature_metadata", {}),
        "source_artifacts": {
            "segments_csv": {
                "path": str(SEGMENTS_CSV.relative_to(BASE_DIR)),
                "sha256": csv_hash,
            },
            "segments_metadata": {
                "path": str(SEGMENTS_METADATA.relative_to(BASE_DIR)),
                "sha256": metadata_hash,
                "created_at_utc": metadata.get("created_at_utc"),
            },
        },
    }

    return fingerprint, criteria


def validate_database_mappings(
    conn,
    program_id: str,
    df: pd.DataFrame,
) -> str:

    program = (
        conn.execute(
            text("""
            SELECT id, name, is_demo, status
            FROM programs
            WHERE id = :program_id
        """),
            {"program_id": program_id},
        )
        .mappings()
        .one_or_none()
    )

    if program is None:
        raise RuntimeError(f"Program not found: {program_id}")

    if not program["is_demo"]:
        raise RuntimeError("This loader currently expects a demo program.")

    district_ids = [uuid.UUID(value) for value in df["district_id"].tolist()]

    district_query = text("""
        SELECT id, state_id
        FROM districts
        WHERE id IN :district_ids
    """).bindparams(bindparam("district_ids", expanding=True))

    database_districts = (
        conn.execute(
            district_query,
            {"district_ids": district_ids},
        )
        .mappings()
        .all()
    )

    database_mapping = {
        str(row["id"]): str(row["state_id"]) for row in database_districts
    }

    if len(database_mapping) != len(df):
        missing = set(df["district_id"]) - set(database_mapping)

        raise RuntimeError(
            f"District mapping mismatch. Missing {len(missing)} "
            f"districts from PostgreSQL."
        )

    for row in df.itertuples(index=False):
        actual_state_id = database_mapping[row.district_id]

        if actual_state_id != row.state_id:
            raise RuntimeError(f"State mismatch for district {row.district_id}.")

    return str(program["name"])


def make_result_summary(df: pd.DataFrame) -> dict[str, Any]:

    cluster_counts = (
        df.groupby(
            ["cluster_id", "persona_label"],
            as_index=False,
        )
        .size()
        .rename(columns={"size": "district_count"})
        .to_dict(orient="records")
    )

    return {
        "record_count": int(len(df)),
        "unique_districts": int(df["district_id"].nunique()),
        "unique_states": int(df["state_id"].nunique()),
        "cluster_distribution": cluster_counts,
        "channel_distribution": {
            str(key): int(value)
            for key, value in df["preferred_channel"].value_counts().items()
        },
        "impact_score": {
            "minimum": float(df["impact_score"].min()),
            "maximum": float(df["impact_score"].max()),
            "mean": float(df["impact_score"].mean()),
        },
    }


def persist_segments(
    conn,
    program_id: str,
    fingerprint: str,
    criteria: dict[str, Any],
    summary: dict[str, Any],
    df: pd.DataFrame,
) -> tuple[str, bool]:

    # Serialize concurrent executions of the same artifact.
    conn.execute(
        text("""
            SELECT pg_advisory_xact_lock(
                hashtextextended(:fingerprint, 0)
            )
        """),
        {"fingerprint": fingerprint},
    )

    existing_run = conn.execute(
        text("""
            SELECT id
            FROM targeting_runs
            WHERE program_id = :program_id
              AND criteria->>'run_fingerprint' = :fingerprint
            ORDER BY created_at DESC
            LIMIT 1
        """),
        {
            "program_id": program_id,
            "fingerprint": fingerprint,
        },
    ).scalar_one_or_none()

    created_new_run = existing_run is None

    if created_new_run:
        run_id = conn.execute(
            text("""
                INSERT INTO targeting_runs (
                    program_id,
                    criteria,
                    result_summary,
                    status,
                    started_at,
                    completed_at
                )
                VALUES (
                    :program_id,
                    CAST(:criteria AS JSONB),
                    CAST(:summary AS JSONB),
                    'completed',
                    NOW(),
                    NOW()
                )
                RETURNING id
            """),
            {
                "program_id": program_id,
                "criteria": json.dumps(criteria),
                "summary": json.dumps(summary),
            },
        ).scalar_one()

    else:
        run_id = existing_run

    rows = []

    for row in df.itertuples(index=False):
        score = Decimal(str(row.impact_score)).quantize(
            Decimal("0.00001"),
            rounding=ROUND_HALF_UP,
        )

        rows.append(
            {
                "run_id": run_id,
                "district_id": uuid.UUID(row.district_id),
                "impact_score": score,
                "cluster_id": int(row.cluster_id),
                "persona_label": str(row.persona_label),
                "preferred_channel": str(row.preferred_channel),
            }
        )

    upsert_sql = text("""
        INSERT INTO district_segments (
            run_id,
            district_id,
            impact_score,
            cluster_id,
            persona_label,
            preferred_channel
        )
        VALUES (
            :run_id,
            :district_id,
            :impact_score,
            :cluster_id,
            :persona_label,
            :preferred_channel
        )
        ON CONFLICT (run_id, district_id)
        DO UPDATE SET
            impact_score = EXCLUDED.impact_score,
            cluster_id = EXCLUDED.cluster_id,
            persona_label = EXCLUDED.persona_label,
            preferred_channel = EXCLUDED.preferred_channel
    """)

    conn.execute(upsert_sql, rows)

    stored = (
        conn.execute(
            text("""
            SELECT
                COUNT(*) AS row_count,
                COUNT(DISTINCT district_id) AS unique_districts
            FROM district_segments
            WHERE run_id = :run_id
        """),
            {"run_id": run_id},
        )
        .mappings()
        .one()
    )

    if stored["row_count"] != len(df) or stored["unique_districts"] != len(df):
        raise RuntimeError("Database verification failed after segment insertion.")

    # Verify the actual cluster/channel distribution.
    actual_distribution = (
        conn.execute(
            text("""
            SELECT
                cluster_id,
                persona_label,
                preferred_channel,
                COUNT(*) AS district_count
            FROM district_segments
            WHERE run_id = :run_id
            GROUP BY cluster_id, persona_label, preferred_channel
        """),
            {"run_id": run_id},
        )
        .mappings()
        .all()
    )
    expected_counts = df.groupby(
        ["cluster_id", "persona_label", "preferred_channel"]
    ).size()

    expected_distribution = {
        (
            int(cluster_id),
            str(persona_label),
            str(channel),
        ): int(count)
        for (cluster_id, persona_label, channel), count in expected_counts.items()
    }
    actual = {
        (
            int(row["cluster_id"]),
            row["persona_label"],
            row["preferred_channel"],
        ): int(row["district_count"])
        for row in actual_distribution
    }

    if actual != expected_distribution:
        raise RuntimeError("Saved persona/channel distribution does not match the CSV.")

    summary["database_verification"] = {
        "row_count": int(stored["row_count"]),
        "unique_districts": int(stored["unique_districts"]),
        "distribution_verified": True,
    }

    conn.execute(
        text("""
            UPDATE targeting_runs
            SET
                criteria = CAST(:criteria AS JSONB),
                result_summary = CAST(:summary AS JSONB),
                status = 'completed',
                completed_at = NOW()
            WHERE id = :run_id
        """),
        {
            "run_id": run_id,
            "criteria": json.dumps(criteria),
            "summary": json.dumps(summary),
        },
    )

    return str(run_id), created_new_run


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Persist district targeting results to PostgreSQL."
    )

    parser.add_argument(
        "--program-id",
        required=True,
        help="Existing programs.id UUID.",
    )

    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--commit", action="store_true")

    parser.add_argument("--expected-districts", type=int, default=501)
    parser.add_argument("--expected-states", type=int, default=15)

    args = parser.parse_args()

    program_id = normalize_uuid(args.program_id, "program_id")

    df, metadata = load_artifacts(
        args.expected_districts,
        args.expected_states,
    )

    fingerprint, criteria = prepare_provenance(
        program_id,
        metadata,
    )

    summary = make_result_summary(df)

    if args.dry_run:
        with engine.connect() as conn:
            program_name = validate_database_mappings(
                conn,
                program_id,
                df,
            )

            existing = conn.execute(
                text("""
                    SELECT id
                    FROM targeting_runs
                    WHERE program_id = :program_id
                      AND criteria->>'run_fingerprint' = :fingerprint
                    LIMIT 1
                """),
                {
                    "program_id": program_id,
                    "fingerprint": fingerprint,
                },
            ).scalar_one_or_none()

        print("\nTARGETING RUN DRY RUN")
        print("---------------------")
        print(f"Program: {program_name}")
        print(f"Program ID: {program_id}")
        print(f"District rows: {len(df)}")
        print(f"Unique districts: {df['district_id'].nunique()}")
        print(f"Unique states: {df['state_id'].nunique()}")
        print(f"Clusters: {df['cluster_id'].nunique()}")
        print(f"Existing matching run: {existing or 'No'}")
        print(f"Run fingerprint: {fingerprint}")
        print("\nCluster distribution:")
        print(df.groupby("persona_label").size().to_string())
        print("\nChannel distribution:")
        print(df["preferred_channel"].value_counts().to_string())
        print("\nDRY RUN COMPLETE. No database records were written.")

        return 0

    with engine.begin() as conn:
        program_name = validate_database_mappings(
            conn,
            program_id,
            df,
        )

        run_id, created_new_run = persist_segments(
            conn,
            program_id,
            fingerprint,
            criteria,
            summary,
            df,
        )

    print("\nTARGETING RUN PERSISTED")
    print("-----------------------")
    print(f"Program: {program_name}")
    print(f"Targeting run ID: {run_id}")
    print(f"New targeting run: {created_new_run}")
    print(f"District segments saved: {len(df)}")
    print(f"Unique districts: {df['district_id'].nunique()}")
    print(f"Unique states: {df['state_id'].nunique()}")
    print("Database transaction: committed")
    print("Verification: passed")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
