"""Production KMeans clustering for district-level education personas.

This module contains the model configuration and fitting logic used by
etl.build_district_segments. It deliberately clusters only district-level
NFHS-5 education features. State-level PLFS values remain context for scoring
and are not used as district-level cluster inputs.

Run the complete segmentation pipeline with:
    python -m etl.build_district_segments
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans

MODEL_VERSION = "district_education_kmeans_v1"
FEATURE_SET = "district_education_only"
FEATURE_COLUMNS = ["literacy_need", "schooling_need"]

N_CLUSTERS = 2
RANDOM_STATE = 42
N_INIT = 20
INIT = "k-means++"
ALGORITHM = "lloyd"
EXPECTED_DISTRICTS = 501

LOWER_PERSONA = "Lower Relative Women's Education-Need Proxy"
HIGHER_PERSONA = "Higher Relative Women's Education-Need Proxy"

# Results from the saved exploratory evaluation for the education-only
# feature set. These are decision evidence, not values used to fit the model.
SELECTION_EVIDENCE: dict[str, Any] = {
    "feature_set": FEATURE_SET,
    "features": FEATURE_COLUMNS,
    "evaluated_k": [2, 3, 4, 5, 6, 7, 8],
    "selected_k": N_CLUSTERS,
    "selection_basis": (
        "k=2 had the highest silhouette score and lowest Davies-Bouldin score "
        "among the evaluated education-only candidates. It also produced "
        "balanced clusters and lower state concentration than k>=3."
    ),
    "metrics": {
        "2": {
            "silhouette": 0.487253,
            "davies_bouldin": 0.720792,
            "calinski_harabasz": 699.334988,
            "min_cluster_size": 206,
            "max_cluster_size": 295,
            "max_dominant_state_share": 0.160194,
        },
        "3": {
            "silhouette": 0.432310,
            "davies_bouldin": 0.769763,
            "calinski_harabasz": 709.030138,
            "min_cluster_size": 102,
            "max_cluster_size": 232,
            "max_dominant_state_share": 0.205882,
        },
        "4": {
            "silhouette": 0.391984,
            "davies_bouldin": 0.807495,
            "calinski_harabasz": 681.876421,
            "min_cluster_size": 68,
            "max_cluster_size": 203,
            "max_dominant_state_share": 0.367647,
        },
        "5": {
            "silhouette": 0.396670,
            "davies_bouldin": 0.825707,
            "calinski_harabasz": 690.4249,
            "min_cluster_size": 68,
            "max_cluster_size": 134,
            "max_dominant_state_share": 0.367647,
        },
        "6": {
            "silhouette": 0.390915,
            "davies_bouldin": 0.785559,
            "calinski_harabasz": 696.648785,
            "min_cluster_size": 37,
            "max_cluster_size": 129,
            "max_dominant_state_share": 0.367647,
        },
        "7": {
            "silhouette": 0.374430,
            "davies_bouldin": 0.853190,
            "calinski_harabasz": 688.3774,
            "min_cluster_size": 34,
            "max_cluster_size": 95,
            "max_dominant_state_share": 0.382353,
        },
        "8": {
            "silhouette": 0.371583,
            "davies_bouldin": 0.831877,
            "calinski_harabasz": 681.519423,
            "min_cluster_size": 29,
            "max_cluster_size": 93,
            "max_dominant_state_share": 0.379310,
        },
    },
    "stability_check": {
        "runs": 30,
        "k_2_mean_ari": 1.0,
        "k_2_min_ari": 1.0,
        "k_3_mean_ari": 0.9671,
        "k_3_min_ari": 0.9156,
        "note": "Stability figures are from the separately run seed-sensitivity check.",
    },
    "decision_note": (
        "The requested k=3-8 candidates were evaluated. k=2 was retained as "
        "the simpler baseline because it performed better on silhouette and "
        "Davies-Bouldin separation, had balanced cluster sizes, and was fully "
        "stable in the 30-seed check. Calinski-Harabasz alone favoured k=3; "
        "that single metric was not treated as decisive."
    ),
}


def _validate_clustering_input(matrix: pd.DataFrame) -> np.ndarray:
    """Validate the district rows and return the scaled model matrix."""
    required = {"district_id", *FEATURE_COLUMNS}
    missing = sorted(required - set(matrix.columns))
    if missing:
        raise RuntimeError(f"Clustering input is missing columns: {missing}")

    if len(matrix) != EXPECTED_DISTRICTS:
        raise RuntimeError(
            f"Expected {EXPECTED_DISTRICTS} district rows; found {len(matrix)}."
        )
    if matrix["district_id"].isna().any() or matrix["district_id"].duplicated().any():
        raise RuntimeError("district_id must be non-null and unique.")

    features = matrix[FEATURE_COLUMNS].apply(pd.to_numeric, errors="raise")
    values = features.to_numpy(dtype=float)

    if not np.isfinite(values).all():
        raise RuntimeError("Clustering features contain missing or non-finite values.")
    if ((values < 0.0) | (values > 1.0)).any():
        raise RuntimeError("Clustering features must be scaled to [0, 1].")

    if np.any(np.ptp(values, axis=0) <= 1e-12):
        raise RuntimeError("At least one clustering feature has no variation.")

    return values


def _persona_mapping(
    model: KMeans,
) -> tuple[dict[int, str], dict[int, str], dict[str, dict[str, Any]]]:
    """Map arbitrary KMeans cluster IDs to personas using centroid need."""
    if model.cluster_centers_.shape != (N_CLUSTERS, len(FEATURE_COLUMNS)):
        raise RuntimeError(
            "KMeans returned an unexpected centroid shape: "
            f"{model.cluster_centers_.shape}."
        )

    centroid_rows: list[dict[str, Any]] = []
    for cluster_id, centroid in enumerate(model.cluster_centers_):
        literacy, schooling = (float(value) for value in centroid)
        centroid_rows.append(
            {
                "cluster_id": int(cluster_id),
                "literacy_need": literacy,
                "schooling_need": schooling,
                "education_need_centroid": (literacy + schooling) / 2.0,
            }
        )

    ordered = sorted(
        centroid_rows,
        key=lambda row: (
            row["education_need_centroid"],
            row["literacy_need"],
            row["schooling_need"],
        ),
    )
    if math.isclose(
        ordered[0]["education_need_centroid"],
        ordered[1]["education_need_centroid"],
        rel_tol=0.0,
        abs_tol=1e-12,
    ):
        raise RuntimeError(
            "The two cluster centroids have indistinguishable mean education need; "
            "persona ordering cannot be established safely."
        )

    lower_id = ordered[0]["cluster_id"]
    higher_id = ordered[1]["cluster_id"]

    labels = {
        lower_id: LOWER_PERSONA,
        higher_id: HIGHER_PERSONA,
    }
    descriptions = {
        lower_id: (
            "District grouped with the lower centroid on the women's literacy and "
            "10+ years schooling need proxies. This is a relative district-level "
            "education-access profile, not an individual youth assessment."
        ),
        higher_id: (
            "District grouped with the higher centroid on the women's literacy and "
            "10+ years schooling need proxies. This is a relative district-level "
            "education-access profile, not an individual youth assessment."
        ),
    }

    centroid_metadata = {
        str(row["cluster_id"]): {
            **row,
            "persona_label": labels[row["cluster_id"]],
        }
        for row in centroid_rows
    }
    return labels, descriptions, centroid_metadata


def fit_and_label_clusters(
    matrix: pd.DataFrame,
) -> tuple[np.ndarray, dict[int, str], dict[int, str], dict[str, dict[str, Any]]]:
    """Fit the selected production model and return labels plus persona metadata.

    The returned cluster IDs are the raw KMeans IDs. They must not be interpreted
    as ordered persona IDs. Use the returned persona mapping for human-readable
    interpretation.
    """
    X = _validate_clustering_input(matrix)

    model = KMeans(
        n_clusters=N_CLUSTERS,
        init=INIT,
        random_state=RANDOM_STATE,
        n_init=N_INIT,
        algorithm=ALGORITHM,
    )
    raw_labels = model.fit_predict(X)

    unique_labels = np.unique(raw_labels)
    if len(unique_labels) != N_CLUSTERS:
        raise RuntimeError(
            f"KMeans produced {len(unique_labels)} clusters; expected {N_CLUSTERS}."
        )

    persona_labels, persona_descriptions, centroids = _persona_mapping(model)

    if set(persona_labels) != set(int(value) for value in unique_labels):
        raise RuntimeError("Persona mapping does not cover every fitted cluster ID.")

    return (
        raw_labels.astype(int),
        persona_labels,
        persona_descriptions,
        centroids,
    )
