"""
Project Lumos — Main Pipeline
==============================
Orchestrates the full Shadow AI discovery pipeline:
  1. Generate (or load) synthetic NetFlow data
  2. Extract ML features
  3. Run K-Means clustering
  4. Classify clusters against AI provider fingerprints
  5. Export results as JSON for the dashboard
"""

import json
import sys
import numpy as np
import pandas as pd
from pathlib import Path
from datetime import datetime

# Add project root to path
PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.data_generator import generate_synthetic_flows
from src.feature_engineering import extract_features
from src.clustering import run_clustering
from src.classifier import classify_clusters


def build_dashboard_payload(raw_df, features, clustering_result, classification) -> dict:
    """Build the JSON payload consumed by the Adminator dashboard."""
    labels = clustering_result["labels"]
    pca = clustering_result["pca_coords"]
    elbow = clustering_result["elbow_analysis"]

    # Scatter plot data (PCA 2D)
    scatter_data = []
    clusters = classification["clusters"]
    for i in range(len(labels)):
        c = clusters[labels[i]]
        scatter_data.append({
            "x": round(float(pca[i, 0]), 4),
            "y": round(float(pca[i, 1]), 4),
            "cluster": int(labels[i]),
            "label": c["label"],
            "risk": c["risk_level"],
            "is_shadow": c["is_shadow"],
        })

    # Downsample scatter for dashboard performance (max 2000 points)
    if len(scatter_data) > 2000:
        rng = np.random.default_rng(42)
        indices = rng.choice(len(scatter_data), 2000, replace=False)
        scatter_data = [scatter_data[i] for i in sorted(indices)]

    # Timeline data: group by hour
    raw_df["hour"] = pd.to_datetime(raw_df["timestamp"]).dt.hour
    timeline = []
    for hour in range(24):
        hour_mask = raw_df["hour"] == hour
        hour_flows = raw_df[hour_mask]
        shadow_mask = hour_flows["traffic_label"] == "shadow_ai"
        timeline.append({
            "hour": hour,
            "total_flows": int(hour_mask.sum()),
            "shadow_flows": int(shadow_mask.sum()),
            "normal_flows": int(hour_mask.sum() - shadow_mask.sum()),
        })

    # Provider volume data for charts
    provider_chart = []
    for key, prov in classification["providers"].items():
        provider_chart.append({
            "name": prov["name"],
            "flow_count": prov["flow_count"],
            "data_volume_mb": round(prov["data_volume_bytes"] / (1024 * 1024), 2),
            "risk_level": prov["risk_level"],
        })

    # Cluster distribution for donut chart
    cluster_dist = []
    for c in clusters:
        cluster_dist.append({
            "label": c["label"],
            "size": c["size"],
            "pct": c["pct"],
            "is_ai": c["is_ai"],
            "risk_level": c["risk_level"],
        })

    payload = {
        "meta": {
            "generated_at": datetime.now().isoformat(),
            "pipeline_version": "1.0.0",
            "total_flows_analyzed": int(len(raw_df)),
            "features_used": list(features.columns),
            "optimal_k": clustering_result["n_clusters"],
            "pca_explained_variance": round(
                float(clustering_result["pca_model"].explained_variance_ratio_.sum()), 4
            ),
        },
        "summary": classification["summary"],
        "detection_metrics": classification.get("detection_metrics", {}),
        "clusters": cluster_dist,
        "providers": provider_chart,
        "scatter": scatter_data,
        "timeline": timeline,
        "elbow": {
            "k_values": elbow["k_range"],
            "inertias": elbow["inertias"],
            "silhouettes": elbow["silhouettes"],
        },
    }
    return payload


def main():
    print("=" * 65)
    print("  PROJECT LUMOS - AI-Powered Security Posture Management")
    print("  Shadow AI Discovery via Network Traffic Analysis")
    print("=" * 65)
    print()

    output_dir = PROJECT_ROOT / "output"
    output_dir.mkdir(parents=True, exist_ok=True)

    # --- Step 1: Generate synthetic data ---
    print("-" * 50)
    print("STEP 1: Data Generation")
    print("-" * 50)
    raw_df = generate_synthetic_flows(total_flows=8000, shadow_ai_pct=0.12, seed=42)
    raw_df.to_csv(output_dir / "raw_flows.csv", index=False)
    print()

    # --- Step 2: Feature engineering ---
    print("-" * 50)
    print("STEP 2: Feature Engineering")
    print("-" * 50)
    features = extract_features(raw_df)
    print()

    # --- Step 3: K-Means clustering ---
    print("-" * 50)
    print("STEP 3: K-Means Clustering")
    print("-" * 50)
    clustering_result = run_clustering(features, seed=42)
    print()

    # --- Step 4: Classification ---
    print("-" * 50)
    print("STEP 4: Shadow AI Classification")
    print("-" * 50)
    classification = classify_clusters(features, clustering_result["labels"],
                                       raw_df)
    print()

    # --- Step 5: Export for dashboard ---
    print("-" * 50)
    print("STEP 5: Export Dashboard Data")
    print("-" * 50)
    payload = build_dashboard_payload(raw_df, features, clustering_result,
                                      classification)

    json_path = output_dir / "lumos_results.json"
    with open(json_path, "w") as f:
        json.dump(payload, f, indent=2)
    print(f"[Lumos] Dashboard payload saved to {json_path}")

    # Summary report
    s = classification["summary"]
    print()
    print("=" * 65)
    print("  LUMOS SCAN COMPLETE")
    print("=" * 65)
    print(f"  Total Flows Analyzed:  {s['total_flows']:,}")
    print(f"  Shadow AI Detected:    {s['shadow_ai_flows']:,} ({s['shadow_ai_pct']}%)")
    print(f"  Overall Risk Level:    {s['overall_risk']}")
    print(f"  Compliance Score:      {s['compliance_score']}/100")
    print(f"  Providers Discovered:  {s['providers_detected']}")

    metrics = classification.get("detection_metrics", {})
    if metrics:
        print(f"\n  Detection Performance:")
        print(f"    Precision: {metrics['precision']:.3f}")
        print(f"    Recall:    {metrics['recall']:.3f}")
        print(f"    F1 Score:  {metrics['f1']:.3f}")

    print("=" * 65)
    print(f"\n  Open the dashboard at: dashboard/index.html")
    print(f"  Results JSON at:       {json_path}")

    return payload


if __name__ == "__main__":
    main()
