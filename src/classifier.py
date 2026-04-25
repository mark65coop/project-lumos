"""
Project Lumos — Shadow AI Classifier
=====================================
Maps K-Means clusters to AI providers by comparing cluster centroids
against the known AI Provider Fingerprint database.

Classification strategy:
  1. Analyze each cluster's feature profile
  2. Check for AI traffic indicators (burst score, streaming ratio, duration)
  3. Cross-reference destination IPs/hostnames with fingerprint DB
  4. Assign risk levels and compliance status
"""

import json
import numpy as np
import pandas as pd
from pathlib import Path


def _compute_cluster_profiles(features: pd.DataFrame, labels: np.ndarray,
                              raw_df: pd.DataFrame) -> list[dict]:
    """Build a statistical profile for each cluster."""
    profiles = []
    for cluster_id in sorted(np.unique(labels)):
        mask = labels == cluster_id
        cluster_features = features[mask]
        cluster_raw = raw_df[mask]

        # Aggregate destination info
        dst_hosts = cluster_raw["dst_hostname"].dropna().value_counts()
        dst_ips = cluster_raw["dst_ip"].value_counts()
        top_hosts = dst_hosts.head(5).to_dict() if len(dst_hosts) > 0 else {}
        top_dst_ips = dst_ips.head(10).index.tolist()

        profile = {
            "cluster_id": int(cluster_id),
            "size": int(mask.sum()),
            "pct": round(float(mask.sum() / len(labels) * 100), 1),
            "mean_bytes_out": float(cluster_features["bytes_out"].mean()),
            "mean_bytes_in": float(cluster_features["bytes_in"].mean()),
            "mean_byte_ratio": float(cluster_features["byte_ratio_out"].mean()),
            "mean_duration": float(cluster_features["duration_sec"].mean()),
            "mean_burst_score": float(cluster_features["burst_score"].mean()),
            "mean_streaming_ratio": float(cluster_features["streaming_ratio"].mean()),
            "mean_pkt_asymmetry": float(cluster_features["pkt_size_asymmetry"].mean()),
            "mean_iat_mean": float(cluster_features["iat_mean_ms"].mean()),
            "mean_iat_cv": float(cluster_features["iat_cv"].mean()),
            "mean_dst_entropy": float(cluster_features["dst_entropy"].mean()),
            "mean_conn_reuse": float(cluster_features["connection_reuse"].mean()),
            "https_pct": float(cluster_features["is_https"].mean() * 100),
            "top_hostnames": top_hosts,
            "top_dst_ips": top_dst_ips,
            "unique_src_ips": int(cluster_raw["src_ip"].nunique()),
        }
        profiles.append(profile)
    return profiles


def _is_ai_traffic_cluster(profile: dict) -> bool:
    """
    Heuristic: does this cluster look like AI API traffic?

    AI traffic has a distinctive signature:
      - High burst score (large outbound prompts)
      - High streaming ratio (many small inbound SSE packets)
      - Medium-long duration (waiting for responses)
      - High packet asymmetry (large out, small streaming in)
      - Almost exclusively HTTPS
      - Higher IAT mean (inter-token delays)
      - Low destination entropy (same API repeatedly)
    """
    checks = [
        profile["mean_burst_score"] > 8.0,           # Strong burst pattern
        profile["mean_streaming_ratio"] > 15.0,       # High streaming (many in vs out pkts)
        profile["mean_duration"] > 8.0,               # Long-lived connections
        profile["mean_pkt_asymmetry"] > 3.0,          # Large out, small in packets
        profile["https_pct"] > 95,                    # Nearly all HTTPS
        profile["mean_iat_mean"] > 15.0,              # Token-level inter-arrival
        profile["mean_conn_reuse"] > 3.0,             # Same destination repeatedly
    ]
    return sum(checks) >= 5


def _match_provider(profile: dict, fingerprints: dict) -> dict | None:
    """Try to match a cluster to a known AI provider via IP/hostname."""
    for prov_key, prov in fingerprints["providers"].items():
        # Check hostnames
        known_hosts = set(prov.get("hostnames", []))
        cluster_hosts = set(profile.get("top_hostnames", {}).keys())
        if known_hosts & cluster_hosts:
            return {"key": prov_key, "match_type": "hostname", **prov}

        # Check IP prefixes
        for ip in profile.get("top_dst_ips", []):
            for prefix in prov.get("ip_prefixes", []):
                if ip.startswith(prefix):
                    return {"key": prov_key, "match_type": "ip_prefix", **prov}
    return None


def _label_normal_cluster(profile: dict) -> str:
    """Assign a human-readable label to a non-AI cluster."""
    d = profile["mean_duration"]
    br = profile["mean_byte_ratio"]
    bi = profile["mean_bytes_in"]

    if d < 0.6 and bi < 1000:
        return "DNS / NTP"
    if d > 30 and bi > 400000:
        return "Video Streaming"
    if bi > 80000 or profile["mean_bytes_out"] > 40000:
        return "File Transfer"
    if br > 0.3 and d < 5:
        return "Web Browsing"
    return "SaaS Application"


def classify_clusters(features: pd.DataFrame, labels: np.ndarray,
                      raw_df: pd.DataFrame,
                      fingerprint_path: str | Path | None = None) -> dict:
    """
    Classify each cluster as normal traffic or Shadow AI.

    Returns a comprehensive results dict for the dashboard.
    """
    print("[Lumos] Classifying clusters...")

    if fingerprint_path is None:
        fingerprint_path = Path(__file__).parent.parent / "config" / "ai_provider_fingerprints.json"
    with open(fingerprint_path) as f:
        fingerprints = json.load(f)

    approved_list = fingerprints.get("approved_providers", [])
    profiles = _compute_cluster_profiles(features, labels, raw_df)

    classified = []
    shadow_ai_count = 0
    providers_found = {}

    for profile in profiles:
        is_ai = _is_ai_traffic_cluster(profile)
        match = _match_provider(profile, fingerprints) if is_ai else None

        if is_ai and match:
            prov_key = match["key"]
            is_approved = prov_key in approved_list
            risk = "approved" if is_approved else match.get("risk_level", "high")
            label = f"{'✅' if is_approved else '⚠️'} {match['name']}"
            compliance = match.get("compliance", {})

            if not is_approved:
                shadow_ai_count += profile["size"]
                if prov_key not in providers_found:
                    providers_found[prov_key] = {
                        "name": match["name"],
                        "flow_count": 0,
                        "risk_level": risk,
                        "compliance": compliance,
                        "category": match.get("category", "unknown"),
                        "data_volume_bytes": 0,
                    }
                providers_found[prov_key]["flow_count"] += profile["size"]
                providers_found[prov_key]["data_volume_bytes"] += int(
                    profile["mean_bytes_out"] + profile["mean_bytes_in"]
                ) * profile["size"]

            entry = {**profile, "label": label, "is_ai": True,
                     "is_shadow": not is_approved, "risk_level": risk,
                     "provider_key": prov_key, "compliance": compliance}
        elif is_ai:
            shadow_ai_count += profile["size"]
            entry = {**profile, "label": "⚠️ Unknown AI Provider", "is_ai": True,
                     "is_shadow": True, "risk_level": "high",
                     "provider_key": "unknown",
                     "compliance": {"eu_ai_act": "unknown", "traiga": "unknown"}}
            providers_found["unknown"] = providers_found.get("unknown", {
                "name": "Unknown AI Provider", "flow_count": 0,
                "risk_level": "high", "compliance": {"eu_ai_act": "unknown", "traiga": "unknown"},
                "category": "unknown", "data_volume_bytes": 0,
            })
            providers_found["unknown"]["flow_count"] += profile["size"]
        else:
            label = _label_normal_cluster(profile)
            entry = {**profile, "label": label, "is_ai": False,
                     "is_shadow": False, "risk_level": "none",
                     "provider_key": None, "compliance": {}}

        classified.append(entry)

    total = len(labels)
    risk_score = round(shadow_ai_count / total * 100, 1) if total else 0
    if risk_score > 15:
        overall_risk = "CRITICAL"
    elif risk_score > 8:
        overall_risk = "HIGH"
    elif risk_score > 3:
        overall_risk = "MEDIUM"
    else:
        overall_risk = "LOW"

    # Ground truth comparison (for synthetic data evaluation)
    gt_labels = raw_df.get("traffic_label")
    accuracy_info = {}
    if gt_labels is not None:
        gt_is_shadow = (gt_labels == "shadow_ai").values
        pred_is_shadow = np.array([classified[labels[i]]["is_shadow"]
                                   for i in range(len(labels))])
        tp = int(np.sum(gt_is_shadow & pred_is_shadow))
        fp = int(np.sum(~gt_is_shadow & pred_is_shadow))
        fn = int(np.sum(gt_is_shadow & ~pred_is_shadow))
        tn = int(np.sum(~gt_is_shadow & ~pred_is_shadow))
        precision = tp / (tp + fp) if (tp + fp) > 0 else 0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0
        accuracy_info = {"tp": tp, "fp": fp, "fn": fn, "tn": tn,
                         "precision": round(precision, 4),
                         "recall": round(recall, 4), "f1": round(f1, 4)}
        print(f"[Lumos] Detection metrics: P={precision:.3f} R={recall:.3f} F1={f1:.3f}")

    result = {
        "clusters": classified,
        "summary": {
            "total_flows": total,
            "shadow_ai_flows": shadow_ai_count,
            "shadow_ai_pct": risk_score,
            "overall_risk": overall_risk,
            "compliance_score": max(0, round(100 - risk_score * 3.5, 1)),
            "providers_detected": len(providers_found),
        },
        "providers": providers_found,
        "detection_metrics": accuracy_info,
    }

    print(f"[Lumos] Classification complete:")
    print(f"        Shadow AI: {shadow_ai_count}/{total} flows ({risk_score}%)")
    print(f"        Risk Level: {overall_risk}")
    print(f"        Providers found: {list(providers_found.keys())}")

    return result
