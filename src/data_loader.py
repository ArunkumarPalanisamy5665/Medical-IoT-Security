"""Dataset loading, schema detection, validation, and profiling for IoMT traffic CSVs."""

from __future__ import annotations

import json
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from config.settings import (
    DATASET_PROFILE_FILENAME,
    DATASETS_RAW_DIR,
    MAX_IN_MEMORY_ROWS,
    MODELS_DIR,
    RANDOM_STATE,
)

# Columns that leak testbed identity (MAC/IP/timestamps/flow IDs) and must be excluded from ML features
IDENTIFIER_COLUMNS = {
    "srcmac",
    "dstmac",
    "srcaddr",
    "dstaddr",
    "src_ip",
    "dst_ip",
    "source ip",
    "destination ip",
    "flow id",
    "flow_id",
    "timestamp",
    "stime",
    "ltime",
    "flgs",  # In WUSTL-EHMS-2020, raw Flgs/MACs can correlate with testbed setup
    "src_port",
    "dst_port",
    "srcport",
    "dstport",
    "source_port",
    "destination_port",
}

# Candidate target column names across CICIoMT2024, WUSTL-EHMS-2020, and custom IoMT CSVs
BINARY_TARGET_CANDIDATES = ["label", "binary_label", "is_attack", "target", "class"]
CATEGORY_TARGET_CANDIDATES = ["attack_category", "attack_type", "category", "subcategory", "label", "attack"]


@dataclass
class DatasetValidationResult:
    is_valid: bool
    dataset_name: str
    schema_type: str
    row_count_total: int
    row_count_loaded: int
    was_sampled: bool
    column_count: int
    feature_columns: List[str]
    numeric_columns: List[str]
    categorical_columns: List[str]
    dropped_identifier_columns: List[str]
    missing_values_total: int
    infinite_values_total: int
    duplicate_rows: int
    binary_distribution: Dict[str, int]
    category_distribution: Dict[str, int]
    imbalance_ratio: float
    warnings: List[str]
    errors: List[str]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def discover_available_datasets(raw_dir: Path = DATASETS_RAW_DIR) -> List[Path]:
    """Return sorted list of CSV files in the raw datasets directory."""
    if not raw_dir.exists():
        return []
    return sorted(
        [p for p in raw_dir.rglob("*.csv") if p.is_file() and not p.name.startswith(".")],
        key=lambda p: p.stat().st_size,
    )


def _normalize_col_name(col: str) -> str:
    return str(col).strip().lower().replace(" ", "_")


def detect_schema_type(columns: List[str]) -> str:
    """Identify whether the CSV matches CICIoMT2024, WUSTL-EHMS-2020, or a generic IoMT schema."""
    norm = {_normalize_col_name(c) for c in columns}
    if {"srcbytes", "dstbytes", "dur"}.issubset(norm) and (
        "temp" in norm or "spo2" in norm or "pulse_rate" in norm or "heart_rate" in norm
    ):
        return "WUSTL-EHMS-2020"
    if (
        {"header_length", "protocol_type", "syn_count"}.issubset(norm)
        or {"flow_duration", "total_fwd_packet", "fwd_header_length"}.issubset(norm)
        or ("tot_sum" in norm and "iat" in norm)
    ):
        return "CICIoMT2024"
    return "Generic-IoMT"


def _map_ciciomt_category(raw_label: str) -> str:
    val = str(raw_label).strip().lower()
    if any(k in val for k in ("benign", "normal")):
        return "Normal"
    if "ddos" in val:
        return "DDoS"
    if "dos" in val:
        return "DoS"
    if "mqtt" in val:
        return "MQTT"
    if "recon" in val or "scan" in val or "ping" in val:
        return "Recon"
    if "spoof" in val or "arp" in val:
        return "Spoofing"
    if "mitm" in val:
        return "MITM"
    return str(raw_label).strip() or "Attack"


def extract_targets(df: pd.DataFrame, schema_type: str) -> Tuple[pd.Series, pd.Series, List[str]]:
    """
    Extract normalized binary_label (0=Normal, 1=Malicious) and attack_category strings.
    Returns (binary_label, attack_category, target_source_columns_to_drop).
    """
    col_map = {_normalize_col_name(c): c for c in df.columns}
    cols_to_drop: List[str] = []

    # Locate category column first if distinct from binary label
    cat_col: Optional[str] = None
    for cand in CATEGORY_TARGET_CANDIDATES:
        if cand in col_map:
            cat_col = col_map[cand]
            break

    bin_col: Optional[str] = None
    for cand in BINARY_TARGET_CANDIDATES:
        if cand in col_map:
            bin_col = col_map[cand]
            break

    if bin_col is None and cat_col is None:
        raise ValueError(
            "Dataset must contain a target column such as 'Label', 'Attack_Category', 'Class', or 'Target'."
        )

    if bin_col is not None:
        cols_to_drop.append(bin_col)
    if cat_col is not None and cat_col not in cols_to_drop:
        cols_to_drop.append(cat_col)

    # Derive binary_label
    if bin_col is not None:
        raw_bin = df[bin_col]
        if pd.api.types.is_numeric_dtype(raw_bin):
            binary = (raw_bin.fillna(0).astype(float) != 0).astype(int)
        else:
            binary = raw_bin.astype(str).str.strip().str.lower().apply(
                lambda x: 0 if x in {"0", "normal", "benign", "false", "no"} else 1
            )
    else:
        raw_cat = df[cat_col].astype(str).str.strip().str.lower()
        binary = raw_cat.apply(lambda x: 0 if x in {"0", "normal", "benign"} else 1)

    # Derive attack_category
    if cat_col is not None and cat_col != bin_col:
        raw_cat_series = df[cat_col].astype(str).apply(_map_ciciomt_category)
        # Ensure Normal rows consistently map to "Normal"
        category = np.where(binary == 0, "Normal", raw_cat_series)
        category_series = pd.Series(category, index=df.index, name="attack_category")
    elif bin_col is not None and not pd.api.types.is_numeric_dtype(df[bin_col]):
        raw_cat_series = df[bin_col].astype(str).apply(_map_ciciomt_category)
        category_series = pd.Series(
            np.where(binary == 0, "Normal", raw_cat_series),
            index=df.index,
            name="attack_category",
        )
    else:
        default_attack = "MITM" if schema_type == "WUSTL-EHMS-2020" else "Attack"
        category_series = pd.Series(
            np.where(binary == 0, "Normal", default_attack),
            index=df.index,
            name="attack_category",
        )

    return binary.rename("binary_label"), category_series, cols_to_drop


def load_csv_dataset(
    file_path: Path | str,
    max_rows: int = MAX_IN_MEMORY_ROWS,
    random_state: int = RANDOM_STATE,
) -> Tuple[pd.DataFrame, DatasetValidationResult]:
    """
    Load a CSV dataset safely within laptop memory bounds, validate schema,
    and return (cleaned_dataframe_with_normalized_targets, validation_result).
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Dataset file not found: {path}")

    # Count total lines quickly to decide whether chunked stratified sampling is needed
    with path.open("r", encoding="utf-8", errors="ignore") as f:
        total_rows = max(sum(1 for _ in f) - 1, 0)

    if total_rows == 0:
        raise ValueError(f"Dataset file {path.name} is empty.")

    was_sampled = False
    if total_rows > max_rows:
        was_sampled = True
        rng = np.random.default_rng(random_state)
        keep_prob = min(1.0, (max_rows * 1.05) / total_rows)
        chunks = []
        for chunk in pd.read_csv(path, chunksize=50_000, low_memory=False):
            mask = rng.random(len(chunk)) < keep_prob
            sampled = chunk.loc[mask]
            if not sampled.empty:
                chunks.append(sampled)
        df = pd.concat(chunks, ignore_index=True).iloc[:max_rows].copy()
    else:
        df = pd.read_csv(path, low_memory=False)

    # Strip whitespace from column names
    df.columns = [str(c).strip() for c in df.columns]
    schema_type = detect_schema_type(list(df.columns))

    warnings_list: List[str] = []
    errors_list: List[str] = []
    if was_sampled:
        warnings_list.append(
            f"Dataset had {total_rows:,} rows; deterministically sampled {len(df):,} rows (seed={random_state}) for 8 GB RAM compatibility."
        )

    binary_label, attack_category, target_cols = extract_targets(df, schema_type)

    # Identify identifier / leakage columns to drop from features
    dropped_ids = [
        c for c in df.columns
        if c not in target_cols and _normalize_col_name(c) in IDENTIFIER_COLUMNS
    ]
    feature_df = df.drop(columns=target_cols + dropped_ids, errors="ignore").copy()

    # Count missing, infinite, and duplicate statistics on raw features
    numeric_cols = [c for c in feature_df.columns if pd.api.types.is_numeric_dtype(feature_df[c])]
    categorical_cols = [c for c in feature_df.columns if c not in numeric_cols]

    inf_count = 0
    if numeric_cols:
        num_vals = feature_df[numeric_cols].to_numpy(dtype=np.float64, copy=False)
        inf_count = int(np.isinf(num_vals).sum())
        # Downcast float64 -> float32 to halve memory footprint
        for c in numeric_cols:
            if feature_df[c].dtype == np.float64:
                feature_df[c] = feature_df[c].astype(np.float32)

    missing_count = int(feature_df.isna().sum().sum())
    dup_count = int(feature_df.duplicated().sum())

    if missing_count > 0:
        warnings_list.append(f"Detected {missing_count:,} missing values (will be imputed on training split).")
    if inf_count > 0:
        warnings_list.append(f"Detected {inf_count:,} infinite values (will be converted to NaN and imputed).")
    if dup_count > 0:
        warnings_list.append(f"Detected {dup_count:,} duplicate feature rows.")

    # Attach normalized targets
    feature_df["binary_label"] = binary_label.values
    feature_df["attack_category"] = attack_category.values

    # Preserve capture timestamp internally for per-category chronological splitting
    # without exposing it as an ML input feature.
    for ts_col in df.columns:
        if _normalize_col_name(ts_col) in {"timestamp", "stime", "ltime"}:
            parsed_ts = pd.to_datetime(df[ts_col], errors="coerce")
            if parsed_ts.notna().any():
                feature_df["_capture_timestamp"] = parsed_ts.values
                break

    bin_counts = feature_df["binary_label"].value_counts().to_dict()
    bin_dist = {("Normal" if int(k) == 0 else "Malicious"): int(v) for k, v in bin_counts.items()}
    cat_dist = {str(k): int(v) for k, v in feature_df["attack_category"].value_counts().items()}

    counts_list = list(cat_dist.values())
    imbalance_ratio = round(max(counts_list) / max(min(counts_list), 1), 2) if counts_list else 1.0

    validation = DatasetValidationResult(
        is_valid=len(errors_list) == 0 and len(numeric_cols) + len(categorical_cols) > 0,
        dataset_name=path.name,
        schema_type=schema_type,
        row_count_total=total_rows,
        row_count_loaded=len(feature_df),
        was_sampled=was_sampled,
        column_count=len(df.columns),
        feature_columns=numeric_cols + categorical_cols,
        numeric_columns=numeric_cols,
        categorical_columns=categorical_cols,
        dropped_identifier_columns=dropped_ids,
        missing_values_total=missing_count,
        infinite_values_total=inf_count,
        duplicate_rows=dup_count,
        binary_distribution=bin_dist,
        category_distribution=cat_dist,
        imbalance_ratio=imbalance_ratio,
        warnings=warnings_list,
        errors=errors_list,
    )

    return feature_df, validation


def save_dataset_profile(validation: DatasetValidationResult, output_dir: Path = MODELS_DIR) -> Path:
    """Persist dataset validation profile to JSON for dashboard and reporting."""
    output_dir.mkdir(parents=True, exist_ok=True)
    out_path = output_dir / DATASET_PROFILE_FILENAME
    out_path.write_text(json.dumps(validation.to_dict(), indent=2), encoding="utf-8")
    return out_path
