"""Recorded Dataset Replay Engine using genuine held-out CICIoMT2024 test records."""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd
from sklearn.model_selection import train_test_split

from config.settings import MODELS_DIR, RANDOM_STATE, TEST_RATIO, TRAIN_RATIO, VAL_RATIO
from src.prediction import predict_records
from src.preprocessing import _safe_stratify

REPLAY_SCENARIOS = [
    "Mixed Held-Out Stream",
    "Normal",
    "Recon",
    "DoS",
    "DDoS",
    "MQTT",
    "Spoofing",
]

_LABEL_COLS = {"binary_label", "attack_category", "_actual_binary", "_actual_category"}


@dataclass
class ReplaySessionState:
    """Session-isolated state for Recorded Dataset Replay Simulation."""

    status: str = "idle"  # idle | running | paused | stopped
    run_id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    scenario: str = "Mixed Held-Out Stream"
    cursor: int = 0
    total_records: int = 0
    interval_sec: float = 0.8
    batch_size: int = 1
    correct_binary: int = 0
    incorrect_binary: int = 0
    correct_category: int = 0
    incorrect_category: int = 0
    history: List[Dict[str, Any]] = field(default_factory=list)
    input_rows: List[Dict[str, Any]] = field(default_factory=list)

    @property
    def replayed_count(self) -> int:
        return len(self.history)

    @property
    def binary_accuracy_pct(self) -> float:
        total = self.correct_binary + self.incorrect_binary
        return round((self.correct_binary / total) * 100.0, 2) if total else 0.0

    @property
    def category_accuracy_pct(self) -> float:
        total = self.correct_category + self.incorrect_category
        return round((self.correct_category / total) * 100.0, 2) if total else 0.0


def build_heldout_replay_pool(
    df: pd.DataFrame,
    random_state: int = RANDOM_STATE,
    models_dir: Path = MODELS_DIR,
) -> pd.DataFrame:
    """
    Load the exact persisted held-out test manifest (models/heldout_test_manifest.csv)
    when available and schema-compatible, or reconstruct the 15% held-out split
    so replay never uses training, calibration, or validation records.
    """
    manifest_path = models_dir / "heldout_test_manifest.csv"
    if manifest_path.exists():
        manifest_df = pd.read_csv(manifest_path, low_memory=False)
        if not manifest_df.empty and (
            df is None
            or (len(df) >= len(manifest_df) and set(manifest_df.columns).issubset(set(df.columns)))
        ):
            out = manifest_df.reset_index(drop=True).copy()
            out["_actual_binary"] = out["binary_label"].map({0: "Normal", 1: "Malicious"}).fillna("Malicious")
            out["_actual_category"] = out["attack_category"].astype(str)
            return out

    if "binary_label" not in df.columns or "attack_category" not in df.columns:
        raise ValueError("Dataset must contain 'binary_label' and 'attack_category' columns.")

    work_df = df.copy()
    if "_capture_timestamp" in work_df.columns:
        work_df = work_df.drop(columns=["_capture_timestamp"])
    work_df = work_df.drop_duplicates().reset_index(drop=True)
    strat_all = _safe_stratify(work_df["attack_category"].astype(str))
    _, df_temp = train_test_split(
        work_df,
        test_size=0.40,
        random_state=random_state,
        stratify=strat_all,
    )
    strat_temp = _safe_stratify(df_temp["attack_category"].astype(str))
    _, df_val_test = train_test_split(
        df_temp,
        test_size=0.75,
        random_state=random_state,
        stratify=strat_temp,
    )
    strat_vt = _safe_stratify(df_val_test["attack_category"].astype(str))
    _, df_test = train_test_split(
        df_val_test,
        test_size=0.50,
        random_state=random_state,
        stratify=strat_vt,
    )
    out = df_test.reset_index(drop=True).copy()
    out["_actual_binary"] = out["binary_label"].map({0: "Normal", 1: "Malicious"}).fillna("Malicious")
    out["_actual_category"] = out["attack_category"].astype(str)
    return out


def filter_replay_scenario(
    heldout_df: pd.DataFrame,
    scenario: str = "Mixed Held-Out Stream",
    max_records: int = 120,
    random_state: int = RANDOM_STATE,
) -> pd.DataFrame:
    """Select a bounded held-out replay stream for the requested traffic scenario."""
    if heldout_df.empty:
        return heldout_df.copy()

    if scenario == "Mixed Held-Out Stream":
        cats = heldout_df["_actual_category"].unique().tolist()
        per_cat = max(1, max_records // max(len(cats), 1))
        chunks = []
        for cat in sorted(cats):
            sub = heldout_df[heldout_df["_actual_category"] == cat]
            chunks.append(sub.sample(n=min(per_cat, len(sub)), random_state=random_state))
        mixed = pd.concat(chunks, ignore_index=True)
        return mixed.sample(frac=1.0, random_state=random_state).head(max_records).reset_index(drop=True)

    matched = heldout_df[
        heldout_df["_actual_category"].str.lower() == scenario.strip().lower()
    ]
    if matched.empty:
        return matched.copy()
    return matched.sample(n=min(max_records, len(matched)), random_state=random_state).reset_index(drop=True)


def start_replay(state: ReplaySessionState, total_records: int, scenario: str) -> ReplaySessionState:
    if state.scenario != scenario or state.status == "idle":
        reset_replay(state, total_records=total_records, scenario=scenario)
    state.total_records = total_records
    state.status = "running" if total_records > 0 else "stopped"
    return state


def pause_replay(state: ReplaySessionState) -> ReplaySessionState:
    if state.status == "running":
        state.status = "paused"
    return state


def resume_replay(state: ReplaySessionState) -> ReplaySessionState:
    if state.status == "paused" and state.cursor < state.total_records:
        state.status = "running"
    return state


def stop_replay(state: ReplaySessionState) -> ReplaySessionState:
    if state.status in {"running", "paused"}:
        state.status = "stopped"
    return state


def reset_replay(
    state: ReplaySessionState,
    total_records: int = 0,
    scenario: Optional[str] = None,
) -> ReplaySessionState:
    state.status = "idle"
    state.run_id = uuid.uuid4().hex[:8]
    if scenario is not None:
        state.scenario = scenario
    state.cursor = 0
    state.total_records = total_records
    state.correct_binary = 0
    state.incorrect_binary = 0
    state.correct_category = 0
    state.incorrect_category = 0
    state.history.clear()
    state.input_rows.clear()
    return state


def step_replay(
    state: ReplaySessionState,
    stream_df: pd.DataFrame,
    binary_model_name: Optional[str] = None,
    multiclass_model_name: Optional[str] = None,
    models_dir: Path = MODELS_DIR,
) -> int:
    """
    Execute genuine ML inference on the next batch of held-out records.
    Ground-truth labels are stripped before inference and used strictly for evaluation.
    Returns number of records processed in this step.
    """
    if state.status != "running" or stream_df.empty:
        return 0

    start_idx = state.cursor
    if start_idx >= len(stream_df):
        state.status = "stopped"
        return 0

    end_idx = min(start_idx + max(1, int(state.batch_size)), len(stream_df))
    batch_raw = stream_df.iloc[start_idx:end_idx].copy()

    # Strictly strip ground-truth labels before calling the ML model
    feature_cols = [c for c in batch_raw.columns if c not in _LABEL_COLS]
    X_input = batch_raw[feature_cols].reset_index(drop=True)

    t0 = time.perf_counter()
    preds_df, _ = predict_records(
        X_input,
        binary_model_name=binary_model_name,
        multiclass_model_name=multiclass_model_name,
        models_dir=models_dir,
        use_cache=True,
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    per_row_ms = round(elapsed_ms / max(len(X_input), 1), 3)

    now_str = datetime.now().strftime("%H:%M:%S")
    for offset in range(len(X_input)):
        actual_bin = str(batch_raw.iloc[offset]["_actual_binary"])
        actual_cat = str(batch_raw.iloc[offset]["_actual_category"])
        pred_row = preds_df.iloc[offset]
        pred_bin = str(pred_row["Prediction"])
        pred_cat = str(pred_row["Attack_Category"])

        bin_ok = pred_bin == actual_bin
        cat_ok = pred_cat.lower() == actual_cat.lower()

        if bin_ok:
            state.correct_binary += 1
        else:
            state.incorrect_binary += 1

        if cat_ok:
            state.correct_category += 1
        else:
            state.incorrect_category += 1

        step_num = start_idx + offset + 1
        row_raw_feats = X_input.iloc[offset]
        flow_meta = {
            "dst_port": int(row_raw_feats.get("Dst Port", 0)) if pd.notna(row_raw_feats.get("Dst Port", 0)) else 0,
            "protocol": int(row_raw_feats.get("Protocol", 0)) if pd.notna(row_raw_feats.get("Protocol", 0)) else 0,
            "flow_duration": float(row_raw_feats.get("Flow Duration", 0.0)) if pd.notna(row_raw_feats.get("Flow Duration", 0.0)) else 0.0,
            "total_packets": int(row_raw_feats.get("Total Fwd Packet", 0)) if pd.notna(row_raw_feats.get("Total Fwd Packet", 0)) else 0,
        }
        event_id = f"replay-{state.run_id}-step-{step_num}"
        model_ver = f"{binary_model_name or 'XGBoost'}+{multiclass_model_name or 'XGBoost'}"
        anom_est = round(min(1.0, float(pred_row["Risk_Score"]) / 100.0), 4)

        state.history.append(
            {
                "Event_ID": event_id,
                "Step": step_num,
                "Timestamp": now_str,
                "Actual_Binary": actual_bin,
                "Predicted_Binary": pred_bin,
                "Binary_Match": bin_ok,
                "Actual_Category": actual_cat,
                "Predicted_Category": pred_cat,
                "Category_Match": cat_ok,
                "Confidence_Pct": float(pred_row["Confidence_Pct"]),
                "Anomaly_Score": anom_est,
                "Risk_Score": float(pred_row["Risk_Score"]),
                "Risk_Level": str(pred_row["Risk_Level"]),
                "Top_Recommendation": str(pred_row["Top_Recommendation"]),
                "Latency_Ms": per_row_ms,
                "Model_Version": model_ver,
                "Flow_Meta": flow_meta,
            }
        )
        state.input_rows.append(row_raw_feats.to_dict())

    state.cursor = end_idx
    if state.cursor >= len(stream_df):
        state.status = "stopped"
    return len(X_input)
