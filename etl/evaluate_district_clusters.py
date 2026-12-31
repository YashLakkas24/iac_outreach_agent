"""Evaluate KMeans candidates for the IAC district feature matrix.

This script is exploratory: it compares feature sets and candidate k values.
It does not select production personas or write to PostgreSQL.

Required package:
    pip install scikit-learn

Run from the repository root:
    python -m etl.evaluate_district_clusters
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

try:
    from sklearn.cluster import KMeans
    from sklearn.metrics import (
        calinski_harabasz_score,
        davies_bouldin_score,
        silhouette_score,
    )
except ImportError as exc:  # pragma: no cover - environment-specific message
    raise SystemExit(
        "scikit-learn is required. Install it with: pip install scikit-learn"
    ) from exc


BASE_DIR = Path(__file__).resolve().parents[1]
INPUT_CSV = BASE_DIR / "data" / "processed" / "district_feature_matrix.csv"
OUTPUT_DIR = BASE_DIR / "data" / "processed" / "cluster_evaluation"

EXPECTED_ROWS = 501
RANDOM_STATE = 42
N_INIT = 20
K_VALUES = range(2, 9)


FEATURE_SETS = {
    # District-only baseline: clustering is based only on district observations.
    "district_education_only": ["literacy_need", "schooling_need"],
    # Test whether state-level labour-market context changes segmentation.
    "all_four_features": [
        "literacy_need",
        "schooling_need",
        "unemployment_need",
        "wpr_need",
    ],
    # Equal-domain representation, reducing direct duplication of correlated
    # indicators while retaining both education and labour-market dimensions.
    "two_domain_scores": ["education_need", "youth_labour_market_need"],
}


def validate_input(df: pd.DataFrame) -> None:
    required = {
        "district_id",
        "district",
        "state_id",
        "state",
        "literacy_need",
        "schooling_need",
        "unemployment_need",
        "wpr_need",
        "education_need",
        "youth_labour_market_need",
        "impact_score_equal_domain_baseline",
        "literacy_source_geography_level",
        "schooling_source_geography_level",
        "unemployment_source_geography_level",
        "wpr_source_geography_level",
    }

    missing = required - set(df.columns)
    if missing:
        raise RuntimeError(f"Feature matrix is missing columns: {sorted(missing)}")

    if len(df) != EXPECTED_ROWS:
        raise RuntimeError(f"Expected {EXPECTED_ROWS} rows, found {len(df)}")
    if df["district_id"].isna().any() or df["district_id"].duplicated().any():
        raise RuntimeError("district_id must be non-null and unique")
    if df["state_id"].isna().any() or df["state"].isna().any():
        raise RuntimeError("State identifiers/names must be non-null")
    if df["state_id"].nunique() != 15:
        raise RuntimeError(f"Expected 15 states, found {df['state_id'].nunique()}")

    for column in [col for cols in FEATURE_SETS.values() for col in cols]:
        values = pd.to_numeric(df[column], errors="raise")
        if values.isna().any() or not np.isfinite(values.to_numpy()).all():
            raise RuntimeError(f"Invalid or missing values in {column}")
        if not values.between(0.0, 1.0).all():
            raise RuntimeError(f"Expected {column} to be scaled to [0, 1]")

    expected_geography = {
        "literacy_source_geography_level": "district",
        "schooling_source_geography_level": "district",
        "unemployment_source_geography_level": "state",
        "wpr_source_geography_level": "state",
    }
    for column, expected in expected_geography.items():
        observed = set(df[column].dropna().unique())
        if observed != {expected}:
            raise RuntimeError(
                f"Unexpected geography in {column}: expected {expected!r}, got {observed}"
            )


def cluster_diagnostics(
    df: pd.DataFrame, labels: np.ndarray, model_name: str, k: int
) -> tuple[dict, list[dict]]:
    work = df[["district_id", "state_id", "state"]].copy()
    work["cluster_id"] = labels
    sizes = work["cluster_id"].value_counts().sort_index()

    state_rows: list[dict] = []
    state_counts_by_cluster = []
    dominant_shares = []

    for cluster_id, group in work.groupby("cluster_id", sort=True):
        counts = group["state"].value_counts()
        dominant_state = str(counts.index[0])
        dominant_share = float(counts.iloc[0] / len(group))
        state_count = int(group["state_id"].nunique())
        state_counts_by_cluster.append(state_count)
        dominant_shares.append(dominant_share)
        state_rows.append(
            {
                "feature_set": model_name,
                "k": k,
                "cluster_id": int(cluster_id),
                "district_count": int(len(group)),
                "state_count": state_count,
                "dominant_state": dominant_state,
                "dominant_state_share": dominant_share,
            }
        )

    summary = {
        "min_cluster_size": int(sizes.min()),
        "median_cluster_size": float(sizes.median()),
        "max_cluster_size": int(sizes.max()),
        "min_states_in_cluster": int(min(state_counts_by_cluster)),
        "mean_states_in_cluster": float(np.mean(state_counts_by_cluster)),
        "max_dominant_state_share": float(max(dominant_shares)),
        "mean_dominant_state_share": float(np.mean(dominant_shares)),
    }
    return summary, state_rows


def main() -> int:
    if not INPUT_CSV.exists():
        raise FileNotFoundError(
            f"Feature matrix not found: {INPUT_CSV}\n"
            "Run python -m etl.build_district_feature_matrix first."
        )

    df = pd.read_csv(INPUT_CSV)
    validate_input(df)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    metric_rows: list[dict] = []
    profile_rows: list[dict] = []
    state_rows_all: list[dict] = []
    assignment_frames: list[pd.DataFrame] = []

    for feature_set_name, feature_columns in FEATURE_SETS.items():
        X = df[feature_columns].astype(float).to_numpy()

        for k in K_VALUES:
            model = KMeans(
                n_clusters=k,
                random_state=RANDOM_STATE,
                n_init=N_INIT,
                algorithm="lloyd",
            )

            labels = model.fit_predict(X)
            unique_labels = np.unique(labels)

            if len(unique_labels) != k:
                raise RuntimeError(
                    f"KMeans returned {len(unique_labels)} clusters for k={k} "
                    f"({feature_set_name})."
                )

            diagnostics, state_rows = cluster_diagnostics(
                df, labels, feature_set_name, k
            )
            state_rows_all.extend(state_rows)

            metric_rows.append(
                {
                    "feature_set": feature_set_name,
                    "features": ",".join(feature_columns),
                    "k": k,
                    "silhouette_score": float(silhouette_score(X, labels)),
                    "calinski_harabasz_score": float(
                        calinski_harabasz_score(X, labels)
                    ),
                    "davies_bouldin_score": float(davies_bouldin_score(X, labels)),
                    "inertia": float(model.inertia_),
                    **diagnostics,
                }
            )

            assignment = df[["district_id", "district", "state", "state_id"]].copy()
            assignment.insert(0, "feature_set", feature_set_name)
            assignment.insert(1, "k", k)
            assignment["cluster_id"] = labels.astype(int)
            assignment_frames.append(assignment)

            profile = df[
                [
                    "literacy_need",
                    "schooling_need",
                    "unemployment_need",
                    "wpr_need",
                    "education_need",
                    "youth_labour_market_need",
                    "impact_score_equal_domain_baseline",
                ]
            ].copy()
            profile["cluster_id"] = labels
            grouped = profile.groupby("cluster_id").mean(numeric_only=True)
            counts = pd.Series(labels).value_counts().sort_index()
            for cluster_id, values in grouped.iterrows():
                profile_rows.append(
                    {
                        "feature_set": feature_set_name,
                        "k": k,
                        "cluster_id": int(cluster_id),
                        "district_count": int(counts.loc[cluster_id]),
                        **{col: float(value) for col, value in values.items()},
                    }
                )
    metrics = pd.DataFrame(metric_rows).sort_values(
        ["feature_set", "silhouette_score"], ascending=[True, False]
    )
    profiles = pd.DataFrame(profile_rows)
    state_diagnostics = pd.DataFrame(state_rows_all)
    assignments = pd.concat(assignment_frames, ignore_index=True)

    metrics.to_csv(OUTPUT_DIR / "kmeans_metrics.csv", index=False)
    profiles.to_csv(OUTPUT_DIR / "kmeans_cluster_profiles.csv", index=False)
    state_diagnostics.to_csv(OUTPUT_DIR / "kmeans_state_concentration.csv", index=False)
    assignments.to_csv(OUTPUT_DIR / "kmeans_candidate_assignments.csv", index=False)

    print("KMeans evaluation complete (exploratory; no production k selected)")
    print(f"Input rows: {len(df)}")
    print(f"Feature-set variants: {len(FEATURE_SETS)}")
    print(f"Candidate k values: {min(K_VALUES)}-{max(K_VALUES)}")
    print("\nBest silhouette candidate per feature set:")
    for feature_set_name in FEATURE_SETS:
        best = metrics.loc[metrics["feature_set"] == feature_set_name].iloc[0]
        print(
            f"  {feature_set_name}: k={int(best['k'])}, "
            f"silhouette={best['silhouette_score']:.4f}, "
            f"cluster_sizes={int(best['min_cluster_size'])}/"
            f"{int(best['max_cluster_size'])}, "
            f"max_dominant_state_share={best['max_dominant_state_share']:.3f}"
        )

    print(f"\nOutputs: {OUTPUT_DIR}")
    print("  kmeans_metrics.csv")
    print("  kmeans_cluster_profiles.csv")
    print("  kmeans_state_concentration.csv")
    print("  kmeans_candidate_assignments.csv")
    print(
        "Review silhouette, cluster balance, state concentration and profiles together."
    )
    print("No database writes were performed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
