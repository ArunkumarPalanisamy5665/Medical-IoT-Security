"""Download and assemble a real, balanced CICIoMT2024 dataset from public HuggingFace mirror."""

from __future__ import annotations

import csv
import io
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import pandas as pd
import requests

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from config.settings import DATASETS_RAW_DIR
from src.data_loader import discover_available_datasets

HF_BASE = "https://huggingface.co/datasets/somnath0100/CICIoMT2024Small/resolve/main/CSVS"

# Scenario CSVs from CICIoMT2024 (streaming cap keeps download fast and 8 GB RAM safe)
CICIOMT_SCENARIOS: List[Tuple[str, str, int, int]] = [
    # (filename, attack_category, binary_label, max_rows_to_stream)
    ("Benign_train.pcap_Flow.csv", "Normal", 0, 15000),
    ("TCP_IP-DDoS-ICMP1_train.pcap_Flow.csv", "DDoS", 1, 4000),
    ("TCP_IP-DDoS-SYN1_train.pcap_Flow.csv", "DDoS", 1, 4000),
    ("MQTT-DoS-Publish_Flood_train.pcap_Flow.csv", "DoS", 1, 4000),
    ("MQTT-DoS-Connect_Flood_train.pcap_Flow.csv", "DoS", 1, 4000),
    ("MQTT-Malformed_Data_train.pcap_Flow.csv", "MQTT", 1, 5000),
    ("Recon-VulScan_train.pcap_Flow.csv", "Recon", 1, 4000),
    ("Recon-OS_Scan_train.pcap_Flow.csv", "Recon", 1, 4000),
    ("ARP_Spoofing_train.pcap_Flow.csv", "Spoofing", 1, 5000),
]


def _stream_csv_rows(url: str, max_rows: int) -> pd.DataFrame:
    """Stream up to max_rows from a remote CSV without downloading multi-GB files."""
    rows: List[List[str]] = []
    header: List[str] | None = None

    with requests.get(url, stream=True, timeout=60) as resp:
        resp.raise_for_status()
        lines_iter = resp.iter_lines(decode_unicode=True)
        for line in lines_iter:
            if not line:
                continue
            parsed = next(csv.reader([line]))
            if header is None:
                header = parsed
                continue
            rows.append(parsed)
            if len(rows) >= max_rows:
                break

    if not header or not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows, columns=header)


def download_dataset() -> Path | None:
    DATASETS_RAW_DIR.mkdir(parents=True, exist_ok=True)
    existing = discover_available_datasets(DATASETS_RAW_DIR)
    if existing:
        print(f"Found existing dataset(s): {[p.name for p in existing]}")
        return existing[0]

    frames: List[pd.DataFrame] = []
    for filename, category, bin_label, cap in CICIOMT_SCENARIOS:
        url = f"{HF_BASE}/{filename}"
        print(f"Streaming up to {cap:,} real CICIoMT2024 flows from {filename} ({category})...")
        try:
            df_part = _stream_csv_rows(url, cap)
            if df_part.empty:
                continue
            df_part["Label"] = bin_label
            df_part["Attack_Category"] = category
            frames.append(df_part)
            print(f"  -> Retrieved {len(df_part):,} rows")
        except Exception as exc:
            print(f"  -> Skipped {filename}: {exc}")

    if not frames:
        raise RuntimeError(
            "Could not download CICIoMT2024 CSVs. Please download manually from "
            "https://www.unb.ca/cic/datasets/iomt-dataset-2024.html into datasets/raw/."
        )

    combined = pd.concat(frames, ignore_index=True)
    out_path = DATASETS_RAW_DIR / "CICIoMT2024_dataset.csv"
    combined.to_csv(out_path, index=False)
    print(
        f"\nSaved real CICIoMT2024 multi-protocol dataset ({len(combined):,} rows) to {out_path}"
    )
    print("Category counts:", combined["Attack_Category"].value_counts().to_dict())
    return out_path


if __name__ == "__main__":
    download_dataset()
