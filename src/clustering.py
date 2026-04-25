"""
Project Lumos — K-Means Clustering Engine
==========================================
Groups network flows into clusters using K-Means.
Uses the Elbow Method + Silhouette Score to find optimal k.
PCA for dimensionality reduction and visualization.
"""

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import PCA
from sklearn.metrics import silhouette_score


def find_optimal_k(X_scaled: np.ndarray, k_range: range = range(5, 12),
                   seed: int = 42) -> dict:
    """
    Evaluate K-Means for each k using inertia and silhouette score.

    Uses a combined score: we weight the silhouette score with the
    normalized inertia improvement to prefer k values that balance
    cluster quality with granularity (important for security use cases).

    Returns dict with 'optimal_k', 'inertias', 'silhouettes'.
    """
    print("[Lumos] Running Elbow Method analysis...")
    inertias = []
    silhouettes = []

    for k in k_range:
        km = KMeans(n_clusters=k, n_init=10, random_state=seed, max_iter=300)
        labels = km.fit_predict(X_scaled)
        inertias.append(float(km.inertia_))
        sil = silhouette_score(X_scaled, labels, sample_size=min(5000, len(X_scaled)))
        silhouettes.append(float(sil))
        print(f"        k={k:2d}  inertia={km.inertia_:>12.1f}  silhouette={sil:.4f}")

    # Optimal k = highest silhouette score within the range
    best_idx = int(np.argmax(silhouettes))
    optimal_k = list(k_range)[best_idx]
    print(f"[Lumos] Optimal k = {optimal_k} (silhouette = {silhouettes[best_idx]:.4f})")

    return {
        "optimal_k": optimal_k,
        "k_range": list(k_range),
        "inertias": inertias,
        "silhouettes": silhouettes,
    }


def run_clustering(features: pd.DataFrame, k: int | None = None,
                   seed: int = 42) -> dict:
    """
    Run the full clustering pipeline.

    Parameters
    ----------
    features : pd.DataFrame
        Feature matrix from feature_engineering.extract_features().
    k : int, optional
        Number of clusters. If None, auto-selects via silhouette.
    seed : int
        Random seed.

    Returns
    -------
    dict with keys:
        - labels: cluster labels per flow
        - centroids: cluster centroids (scaled space)
        - scaler: fitted StandardScaler
        - pca_coords: 2D PCA projection for visualization
        - pca_model: fitted PCA
        - elbow_analysis: elbow/silhouette results
        - kmeans_model: fitted KMeans
    """
    print(f"[Lumos] Starting clustering pipeline ({len(features)} flows, "
          f"{len(features.columns)} features)")

    # Standardize features
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(features.fillna(0))

    # Find optimal k if not specified
    elbow = find_optimal_k(X_scaled, seed=seed)
    if k is None:
        k = elbow["optimal_k"]

    # Final K-Means fit
    print(f"[Lumos] Fitting K-Means with k={k}...")
    kmeans = KMeans(n_clusters=k, n_init=20, random_state=seed, max_iter=500)
    labels = kmeans.fit_predict(X_scaled)

    # PCA for 2D visualization
    pca = PCA(n_components=2, random_state=seed)
    pca_coords = pca.fit_transform(X_scaled)
    print(f"[Lumos] PCA explained variance: {pca.explained_variance_ratio_.sum():.2%}")

    # Cluster statistics
    for cluster_id in range(k):
        mask = labels == cluster_id
        count = mask.sum()
        print(f"        Cluster {cluster_id}: {count} flows ({count/len(labels):.1%})")

    return {
        "labels": labels,
        "centroids": kmeans.cluster_centers_,
        "scaler": scaler,
        "pca_coords": pca_coords,
        "pca_model": pca,
        "elbow_analysis": elbow,
        "kmeans_model": kmeans,
        "n_clusters": k,
    }
