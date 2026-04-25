"""
Project Lumos — Feature Engineering
====================================
Extracts ML-ready features from raw NetFlow records that capture
the distinct "signature" of AI model traffic.
"""

import numpy as np
import pandas as pd
from collections import Counter


def compute_destination_entropy(df: pd.DataFrame) -> pd.Series:
    """Per source IP, Shannon entropy of destination IPs."""
    entropy_map = {}
    for src_ip, group in df.groupby("src_ip"):
        dst_counts = Counter(group["dst_ip"])
        total = sum(dst_counts.values())
        probs = np.array([c / total for c in dst_counts.values()])
        entropy = -np.sum(probs * np.log2(probs + 1e-12))
        entropy_map[src_ip] = entropy
    return df["src_ip"].map(entropy_map)


def compute_connection_reuse(df: pd.DataFrame) -> pd.Series:
    """Count how many times the same (src_ip, dst_ip) pair appears."""
    return df.groupby(["src_ip", "dst_ip"])["flow_id"].transform("count")


def extract_features(df: pd.DataFrame) -> pd.DataFrame:
    """Extract ML features from raw flow records."""
    print("[Lumos] Extracting features from flow records...")
    features = pd.DataFrame(index=df.index)

    features["bytes_out"] = df["bytes_out"]
    features["bytes_in"] = df["bytes_in"]
    features["total_bytes"] = df["bytes_out"] + df["bytes_in"]
    features["byte_ratio_out"] = df["bytes_out"] / (df["bytes_out"] + df["bytes_in"] + 1)
    features["packets_out"] = df["packets_out"]
    features["packets_in"] = df["packets_in"]
    features["total_packets"] = df["packets_out"] + df["packets_in"]
    features["avg_pkt_size_out"] = df["avg_pkt_size_out"]
    features["avg_pkt_size_in"] = df["avg_pkt_size_in"]
    features["pkt_size_asymmetry"] = df["avg_pkt_size_out"] / (df["avg_pkt_size_in"] + 1)
    features["duration_sec"] = df["duration_sec"]
    features["log_duration"] = np.log1p(df["duration_sec"])
    features["throughput_out"] = df["bytes_out"] / (df["duration_sec"] + 0.001)
    features["throughput_in"] = df["bytes_in"] / (df["duration_sec"] + 0.001)
    features["iat_mean_ms"] = df["iat_mean_ms"]
    features["iat_std_ms"] = df["iat_std_ms"]
    features["iat_cv"] = df["iat_std_ms"] / (df["iat_mean_ms"] + 0.01)
    features["burst_score"] = np.log1p(
        (df["bytes_out"] / (df["duration_sec"] + 0.01)) *
        (df["packets_in"] / (df["packets_out"] + 1))
    )
    features["dst_entropy"] = compute_destination_entropy(df)
    features["connection_reuse"] = compute_connection_reuse(df)
    features["is_https"] = (df["dst_port"] == 443).astype(int)
    features["streaming_ratio"] = df["packets_in"] / (df["packets_out"] + 1)

    print(f"[Lumos] Extracted {len(features.columns)} features from {len(features)} flows")
    return features
