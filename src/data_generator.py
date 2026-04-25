"""
Project Lumos — Synthetic NetFlow Data Generator
=================================================
Generates realistic synthetic network flow records that simulate
both normal enterprise traffic and Shadow AI traffic patterns.

AI model traffic exhibits a distinct "signature":
  - Long-lived connections (WebSocket / SSE streams)
  - Large outbound bursts (prompts, code, documents)
  - Streaming inbound data (token-by-token responses)
  - Consistent destination ports (443)
  - Bimodal packet size distribution
"""

import numpy as np
import pandas as pd
import uuid
import json
from pathlib import Path
from datetime import datetime, timedelta


# ---------------------------------------------------------------------------
# Internal IP pool (simulated corporate LAN)
# ---------------------------------------------------------------------------
INTERNAL_SUBNETS = ["10.0.1.", "10.0.2.", "10.0.3.", "10.0.4.", "192.168.10."]


def _random_internal_ip(rng: np.random.Generator) -> str:
    subnet = rng.choice(INTERNAL_SUBNETS)
    return f"{subnet}{rng.integers(2, 254)}"


def _random_external_ip(rng: np.random.Generator, prefix: str | None = None) -> str:
    if prefix:
        # Fill remaining octets from the prefix
        parts = prefix.rstrip(".").split(".")
        while len(parts) < 4:
            parts.append(str(rng.integers(1, 255)))
        return ".".join(parts[:4])
    return f"{rng.integers(1,224)}.{rng.integers(0,255)}.{rng.integers(0,255)}.{rng.integers(1,255)}"


# ---------------------------------------------------------------------------
# Traffic profile generators
# ---------------------------------------------------------------------------

def _generate_web_browsing(n: int, rng: np.random.Generator) -> list[dict]:
    """Normal HTTP/S web browsing — short, many destinations."""
    flows = []
    for _ in range(n):
        duration = rng.exponential(1.5) + 0.1
        bytes_out = int(rng.integers(200, 3000))
        bytes_in = int(rng.integers(500, 80000))
        pkts_out = max(1, int(bytes_out / rng.integers(100, 600)))
        pkts_in = max(1, int(bytes_in / rng.integers(200, 1400)))
        flows.append({
            "flow_id": str(uuid.uuid4()),
            "src_ip": _random_internal_ip(rng),
            "dst_ip": _random_external_ip(rng),
            "src_port": int(rng.integers(1024, 65535)),
            "dst_port": int(rng.choice([80, 443, 443, 443])),
            "protocol": "TCP",
            "duration_sec": round(duration, 3),
            "packets_out": pkts_out,
            "packets_in": pkts_in,
            "bytes_out": bytes_out,
            "bytes_in": bytes_in,
            "avg_pkt_size_out": round(bytes_out / pkts_out, 1),
            "avg_pkt_size_in": round(bytes_in / pkts_in, 1),
            "iat_mean_ms": round(float(rng.uniform(5, 200)), 2),
            "iat_std_ms": round(float(rng.uniform(2, 150)), 2),
            "dst_hostname": None,
            "traffic_label": "web_browsing",
            "provider_label": None,
        })
    return flows


def _generate_saas_traffic(n: int, rng: np.random.Generator) -> list[dict]:
    """SaaS application traffic — Office 365, Salesforce, etc."""
    saas_hosts = [
        ("outlook.office365.com", "52.96."),
        ("login.microsoftonline.com", "20.190."),
        ("app.salesforce.com", "136.147."),
        ("slack-msgs.com", "54.192."),
        ("zoom.us", "3.235."),
    ]
    flows = []
    for _ in range(n):
        host, prefix = saas_hosts[rng.integers(0, len(saas_hosts))]
        duration = rng.uniform(0.5, 30)
        bytes_out = int(rng.integers(300, 15000))
        bytes_in = int(rng.integers(1000, 50000))
        pkts_out = max(1, int(bytes_out / rng.integers(200, 800)))
        pkts_in = max(1, int(bytes_in / rng.integers(300, 1200)))
        flows.append({
            "flow_id": str(uuid.uuid4()),
            "src_ip": _random_internal_ip(rng),
            "dst_ip": _random_external_ip(rng, prefix),
            "src_port": int(rng.integers(1024, 65535)),
            "dst_port": 443,
            "protocol": "TCP",
            "duration_sec": round(duration, 3),
            "packets_out": pkts_out,
            "packets_in": pkts_in,
            "bytes_out": bytes_out,
            "bytes_in": bytes_in,
            "avg_pkt_size_out": round(bytes_out / pkts_out, 1),
            "avg_pkt_size_in": round(bytes_in / pkts_in, 1),
            "iat_mean_ms": round(float(rng.uniform(10, 300)), 2),
            "iat_std_ms": round(float(rng.uniform(5, 200)), 2),
            "dst_hostname": host,
            "traffic_label": "saas_application",
            "provider_label": None,
        })
    return flows


def _generate_file_transfer(n: int, rng: np.random.Generator) -> list[dict]:
    """Large file downloads / uploads — bulk data movement."""
    flows = []
    for _ in range(n):
        is_upload = rng.random() < 0.3
        duration = rng.uniform(2, 60)
        if is_upload:
            bytes_out = int(rng.integers(50000, 5000000))
            bytes_in = int(rng.integers(500, 5000))
        else:
            bytes_out = int(rng.integers(300, 3000))
            bytes_in = int(rng.integers(100000, 10000000))
        pkts_out = max(1, int(bytes_out / rng.integers(500, 1400)))
        pkts_in = max(1, int(bytes_in / rng.integers(800, 1400)))
        flows.append({
            "flow_id": str(uuid.uuid4()),
            "src_ip": _random_internal_ip(rng),
            "dst_ip": _random_external_ip(rng),
            "src_port": int(rng.integers(1024, 65535)),
            "dst_port": int(rng.choice([443, 22, 21, 8443])),
            "protocol": "TCP",
            "duration_sec": round(duration, 3),
            "packets_out": pkts_out,
            "packets_in": pkts_in,
            "bytes_out": bytes_out,
            "bytes_in": bytes_in,
            "avg_pkt_size_out": round(bytes_out / pkts_out, 1),
            "avg_pkt_size_in": round(bytes_in / pkts_in, 1),
            "iat_mean_ms": round(float(rng.uniform(0.5, 10)), 2),
            "iat_std_ms": round(float(rng.uniform(0.2, 5)), 2),
            "dst_hostname": None,
            "traffic_label": "file_transfer",
            "provider_label": None,
        })
    return flows


def _generate_video_streaming(n: int, rng: np.random.Generator) -> list[dict]:
    """Video streaming (YouTube, Teams, etc.) — long, consistent inbound."""
    flows = []
    for _ in range(n):
        duration = rng.uniform(30, 600)
        bytes_out = int(rng.integers(5000, 30000))
        bytes_in = int(rng.integers(500000, 50000000))
        pkts_out = max(1, int(bytes_out / rng.integers(100, 400)))
        pkts_in = max(1, int(bytes_in / rng.integers(1000, 1400)))
        flows.append({
            "flow_id": str(uuid.uuid4()),
            "src_ip": _random_internal_ip(rng),
            "dst_ip": _random_external_ip(rng, rng.choice(["142.250.", "23.246.", "103.4."])),
            "src_port": int(rng.integers(1024, 65535)),
            "dst_port": 443,
            "protocol": "TCP",
            "duration_sec": round(duration, 3),
            "packets_out": pkts_out,
            "packets_in": pkts_in,
            "bytes_out": bytes_out,
            "bytes_in": bytes_in,
            "avg_pkt_size_out": round(bytes_out / pkts_out, 1),
            "avg_pkt_size_in": round(bytes_in / pkts_in, 1),
            "iat_mean_ms": round(float(rng.uniform(1, 20)), 2),
            "iat_std_ms": round(float(rng.uniform(0.5, 8)), 2),
            "dst_hostname": rng.choice(["youtube.com", "teams.microsoft.com", "meet.google.com"]),
            "traffic_label": "video_streaming",
            "provider_label": None,
        })
    return flows


def _generate_dns_ntp(n: int, rng: np.random.Generator) -> list[dict]:
    """DNS / NTP — very short, small packets, UDP."""
    flows = []
    for _ in range(n):
        is_dns = rng.random() < 0.8
        bytes_out = int(rng.integers(40, 120))
        bytes_in = int(rng.integers(60, 500))
        flows.append({
            "flow_id": str(uuid.uuid4()),
            "src_ip": _random_internal_ip(rng),
            "dst_ip": _random_external_ip(rng, rng.choice(["8.8.", "1.1.", "208.67."])),
            "src_port": int(rng.integers(1024, 65535)),
            "dst_port": 53 if is_dns else 123,
            "protocol": "UDP",
            "duration_sec": round(float(rng.uniform(0.01, 0.5)), 3),
            "packets_out": 1,
            "packets_in": 1,
            "bytes_out": bytes_out,
            "bytes_in": bytes_in,
            "avg_pkt_size_out": float(bytes_out),
            "avg_pkt_size_in": float(bytes_in),
            "iat_mean_ms": round(float(rng.uniform(0.5, 5)), 2),
            "iat_std_ms": round(float(rng.uniform(0.1, 2)), 2),
            "dst_hostname": None,
            "traffic_label": "dns_ntp",
            "provider_label": None,
        })
    return flows


def _generate_ai_traffic(
    n: int,
    rng: np.random.Generator,
    provider_key: str,
    fingerprints: dict,
) -> list[dict]:
    """
    Generate synthetic AI provider traffic using the fingerprint database.

    AI traffic signature:
      • Burst of large outbound data (the prompt / code / document)
      • Followed by sustained streaming inbound (token-by-token SSE response)
      • Long-lived HTTPS connections
      • Very consistent destination (same API endpoint)
    """
    provider = fingerprints["providers"][provider_key]
    sig = provider["traffic_signature"]
    is_approved = provider_key in fingerprints.get("approved_providers", [])
    prefixes = provider.get("ip_prefixes", [])
    hostnames = provider.get("hostnames", [])

    flows = []
    # Use a small set of source IPs to simulate repeat users
    user_ips = [_random_internal_ip(rng) for _ in range(max(1, n // 5))]

    for _ in range(n):
        duration = rng.uniform(*sig["duration_range_sec"])
        bytes_out = int(rng.integers(*sig["bytes_out_range"]))
        bytes_in = int(rng.integers(*sig["bytes_in_range"]))

        # AI-specific packet distribution: large outbound bursts, many small inbound
        pkts_out = max(1, int(bytes_out / rng.integers(800, 2000)))
        # Streaming inbound → many small packets (SSE chunks ~50-300 bytes each)
        pkts_in = max(1, int(bytes_in / rng.integers(50, 300)))

        iat_mean = rng.uniform(15, 80)  # Higher mean IAT (waiting between tokens)
        iat_std = rng.uniform(*sig["iat_std_range"])

        prefix = rng.choice(prefixes) if prefixes else None

        flows.append({
            "flow_id": str(uuid.uuid4()),
            "src_ip": rng.choice(user_ips),
            "dst_ip": _random_external_ip(rng, prefix),
            "src_port": int(rng.integers(1024, 65535)),
            "dst_port": 443,
            "protocol": "TCP",
            "duration_sec": round(duration, 3),
            "packets_out": pkts_out,
            "packets_in": pkts_in,
            "bytes_out": bytes_out,
            "bytes_in": bytes_in,
            "avg_pkt_size_out": round(bytes_out / pkts_out, 1),
            "avg_pkt_size_in": round(bytes_in / pkts_in, 1),
            "iat_mean_ms": round(iat_mean, 2),
            "iat_std_ms": round(iat_std, 2),
            "dst_hostname": rng.choice(hostnames) if hostnames else None,
            "traffic_label": "approved_ai" if is_approved else "shadow_ai",
            "provider_label": provider_key,
        })
    return flows


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def generate_synthetic_flows(
    total_flows: int = 8000,
    shadow_ai_pct: float = 0.12,
    seed: int = 42,
    fingerprint_path: str | Path | None = None,
) -> pd.DataFrame:
    """
    Generate a complete synthetic NetFlow dataset.

    Parameters
    ----------
    total_flows : int
        Approximate total number of flows to generate.
    shadow_ai_pct : float
        Fraction of flows that should be Shadow AI traffic (0.0–1.0).
    seed : int
        Random seed for reproducibility.
    fingerprint_path : str or Path, optional
        Path to the AI provider fingerprints JSON file.

    Returns
    -------
    pd.DataFrame
        DataFrame of synthetic flow records with ground-truth labels.
    """
    rng = np.random.default_rng(seed)

    if fingerprint_path is None:
        fingerprint_path = Path(__file__).parent.parent / "config" / "ai_provider_fingerprints.json"
    with open(fingerprint_path) as f:
        fingerprints = json.load(f)

    # --- Allocate flow counts by category ---
    n_shadow = int(total_flows * shadow_ai_pct)
    n_approved_ai = int(total_flows * 0.05)
    n_normal = total_flows - n_shadow - n_approved_ai

    # Normal traffic breakdown
    n_web = int(n_normal * 0.35)
    n_saas = int(n_normal * 0.25)
    n_file = int(n_normal * 0.10)
    n_video = int(n_normal * 0.10)
    n_dns = int(n_normal * 0.20)

    # Shadow AI breakdown across providers
    shadow_providers = [k for k in fingerprints["providers"]
                        if k not in fingerprints.get("approved_providers", [])]
    shadow_weights = np.array([0.35, 0.25, 0.15, 0.10, 0.08, 0.07])[:len(shadow_providers)]
    shadow_weights = shadow_weights / shadow_weights.sum()
    shadow_counts = rng.multinomial(n_shadow, shadow_weights)

    print(f"[Lumos] Generating {total_flows} synthetic flows (seed={seed})")
    print(f"        Normal: {n_normal} | Shadow AI: {n_shadow} | Approved AI: {n_approved_ai}")

    all_flows = []

    # Normal traffic
    all_flows.extend(_generate_web_browsing(n_web, rng))
    all_flows.extend(_generate_saas_traffic(n_saas, rng))
    all_flows.extend(_generate_file_transfer(n_file, rng))
    all_flows.extend(_generate_video_streaming(n_video, rng))
    all_flows.extend(_generate_dns_ntp(n_dns, rng))

    # Shadow AI traffic
    for provider_key, count in zip(shadow_providers, shadow_counts):
        all_flows.extend(_generate_ai_traffic(int(count), rng, provider_key, fingerprints))

    # Approved AI traffic
    for approved_key in fingerprints.get("approved_providers", []):
        if approved_key in fingerprints["providers"]:
            all_flows.extend(_generate_ai_traffic(n_approved_ai, rng, approved_key, fingerprints))

    # Assign timestamps spanning a 24-hour window
    base_time = datetime(2026, 4, 24, 0, 0, 0)
    for flow in all_flows:
        offset = timedelta(seconds=float(rng.uniform(0, 86400)))
        flow["timestamp"] = (base_time + offset).isoformat()

    df = pd.DataFrame(all_flows)
    df = df.sort_values("timestamp").reset_index(drop=True)

    print(f"[Lumos] Generated {len(df)} flows across {df['traffic_label'].nunique()} categories")
    print(f"        Label distribution:\n{df['traffic_label'].value_counts().to_string()}")

    return df


if __name__ == "__main__":
    df = generate_synthetic_flows()
    out_path = Path(__file__).parent.parent / "output" / "raw_flows.csv"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_path, index=False)
    print(f"\n[Lumos] Saved to {out_path}")
