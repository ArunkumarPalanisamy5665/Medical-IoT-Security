"""Thread-safe, user-isolated runtime state and background job tracking."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any, Dict, Optional

import pandas as pd

from config.settings import DATASETS_RAW_DIR
from src.data_loader import discover_available_datasets, load_csv_dataset
from src.replay_engine import ReplaySessionState

_STATE_LOCK = threading.RLock()
_TRAIN_LOCK = threading.Lock()

# Shared read-only dataset cache (keyed by resolved file path)
_ACTIVE_DATASET_PATH: Optional[Path] = None
_ACTIVE_DF: Optional[pd.DataFrame] = None
_ACTIVE_PROFILE: Optional[Dict[str, Any]] = None

# User-isolated state (keyed by user_id)
_USER_REPLAY_STATES: Dict[int, ReplaySessionState] = {}
_USER_REPLAY_MODELS: Dict[int, Dict[str, Optional[str]]] = {}
_USER_REPLAY_STREAMS: Dict[int, pd.DataFrame] = {}
_USER_LAST_PREDS: Dict[int, Dict[str, Any]] = {}

# Background jobs (keyed by job_id)
_JOBS: Dict[str, Dict[str, Any]] = {}


def get_active_dataset() -> tuple[Optional[Path], Optional[pd.DataFrame], Optional[Dict[str, Any]]]:
    global _ACTIVE_DATASET_PATH, _ACTIVE_DF, _ACTIVE_PROFILE
    with _STATE_LOCK:
        if _ACTIVE_DF is None:
            datasets = discover_available_datasets(DATASETS_RAW_DIR)
            if datasets:
                df, val = load_csv_dataset(datasets[0])
                _ACTIVE_DATASET_PATH = datasets[0]
                _ACTIVE_DF = df
                _ACTIVE_PROFILE = val.to_dict()
        return _ACTIVE_DATASET_PATH, _ACTIVE_DF, _ACTIVE_PROFILE


def set_active_dataset(path: Path, df: pd.DataFrame, profile: Dict[str, Any]) -> None:
    global _ACTIVE_DATASET_PATH, _ACTIVE_DF, _ACTIVE_PROFILE
    with _STATE_LOCK:
        _ACTIVE_DATASET_PATH = path
        _ACTIVE_DF = df
        _ACTIVE_PROFILE = profile


def get_user_replay_state(user_id: int) -> ReplaySessionState:
    with _STATE_LOCK:
        if user_id not in _USER_REPLAY_STATES:
            _USER_REPLAY_STATES[user_id] = ReplaySessionState()
        return _USER_REPLAY_STATES[user_id]


def set_user_replay_stream(
    user_id: int,
    stream_df: pd.DataFrame,
    binary_model: Optional[str],
    multiclass_model: Optional[str],
) -> None:
    with _STATE_LOCK:
        _USER_REPLAY_STREAMS[user_id] = stream_df
        _USER_REPLAY_MODELS[user_id] = {
            "binary_model": binary_model,
            "multiclass_model": multiclass_model,
        }


def get_user_replay_context(user_id: int) -> tuple[ReplaySessionState, Optional[pd.DataFrame], Dict[str, Optional[str]]]:
    with _STATE_LOCK:
        state = get_user_replay_state(user_id)
        stream_df = _USER_REPLAY_STREAMS.get(user_id)
        models_cfg = _USER_REPLAY_MODELS.get(user_id, {"binary_model": None, "multiclass_model": None})
        return state, stream_df, models_cfg


def set_user_last_prediction(user_id: int, inputs_df: pd.DataFrame, results_df: pd.DataFrame) -> None:
    with _STATE_LOCK:
        _USER_LAST_PREDS[user_id] = {
            "inputs_df": inputs_df.reset_index(drop=True),
            "results_df": results_df.reset_index(drop=True),
        }


def get_user_last_prediction(user_id: int) -> Optional[Dict[str, Any]]:
    with _STATE_LOCK:
        return _USER_LAST_PREDS.get(user_id)


def create_job(job_id: str, job_type: str, username: str) -> Dict[str, Any]:
    with _STATE_LOCK:
        job = {
            "job_id": job_id,
            "job_type": job_type,
            "created_by": username,
            "status": "running",
            "progress": 0.0,
            "message": "Initializing...",
            "result": None,
            "error": None,
        }
        _JOBS[job_id] = job
        return dict(job)


def update_job(job_id: str, **kwargs: Any) -> None:
    with _STATE_LOCK:
        if job_id in _JOBS:
            _JOBS[job_id].update(kwargs)


def get_job(job_id: str) -> Optional[Dict[str, Any]]:
    with _STATE_LOCK:
        job = _JOBS.get(job_id)
        return dict(job) if job else None
