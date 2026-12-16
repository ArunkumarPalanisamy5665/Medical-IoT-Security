"""Single-record and batch CSV cybersecurity threat prediction with schema validation."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd

from config.settings import (
    BINARY_MODEL_PREFIX,
    EVALUATION_SUMMARY_FILENAME,
    MODELS_DIR,
    MULTICLASS_MODEL_PREFIX,
    PREPROCESSOR_FILENAME,
)
from src.model_training import load_evaluation_summary, load_trained_model
from src.preprocessing import load_preprocessing_bundle
from src.risk_assessment import compute_risk_assessment

_CACHE_LOCK = threading.RLock()
_ARTIFACT_CACHE: Dict[Tuple[Any, ...], Tuple[int, Any]] = {}


def _file_mtime_ns(path: Path) -> int:
    try:
        return path.stat().st_mtime_ns
    except FileNotFoundError:
        return -1


def clear_inference_cache(models_dir: Path | str | None = None) -> None:
    """Invalidate cached preprocessing bundles, evaluation summaries, and trained models."""
    with _CACHE_LOCK:
        if models_dir is None:
            _ARTIFACT_CACHE.clear()
            return
        resolved = str(Path(models_dir).resolve())
        keys_to_drop = [k for k in _ARTIFACT_CACHE if k[0] == resolved]
        for k in keys_to_drop:
            _ARTIFACT_CACHE.pop(k, None)


def get_cached_bundle(models_dir: Path = MODELS_DIR) -> Dict[str, Any]:
    """Thread-safe cached loader for the preprocessing bundle with mtime invalidation."""
    resolved_dir = Path(models_dir).resolve()
    key = (str(resolved_dir), "bundle")
    target = resolved_dir / PREPROCESSOR_FILENAME
    mtime = _file_mtime_ns(target)
    with _CACHE_LOCK:
        entry = _ARTIFACT_CACHE.get(key)
        if entry is not None and entry[0] == mtime:
            return entry[1]
        bundle = load_preprocessing_bundle(resolved_dir)
        _ARTIFACT_CACHE[key] = (_file_mtime_ns(target), bundle)
        return bundle


def get_cached_eval_summary(models_dir: Path = MODELS_DIR) -> Dict[str, Any]:
    """Thread-safe cached loader for evaluation_summary.json with mtime invalidation."""
    resolved_dir = Path(models_dir).resolve()
    key = (str(resolved_dir), "eval_summary")
    target = resolved_dir / EVALUATION_SUMMARY_FILENAME
    mtime = _file_mtime_ns(target)
    with _CACHE_LOCK:
        entry = _ARTIFACT_CACHE.get(key)
        if entry is not None and entry[0] == mtime:
            return entry[1]
        summary = load_evaluation_summary(resolved_dir) or {}
        _ARTIFACT_CACHE[key] = (_file_mtime_ns(target), summary)
        return summary


def get_cached_model(
    task: str,
    model_name: str,
    raw: bool = False,
    models_dir: Path = MODELS_DIR,
) -> Any:
    """Thread-safe cached loader for binary/multiclass trained models with mtime invalidation."""
    resolved_dir = Path(models_dir).resolve()
    prefix = BINARY_MODEL_PREFIX if task == "binary" else MULTICLASS_MODEL_PREFIX
    slug = model_name.lower().replace(" ", "_")
    suffix = "_raw.joblib" if raw else ".joblib"
    target = resolved_dir / f"{prefix}{slug}{suffix}"
    key = (str(resolved_dir), "model", task, model_name, raw)
    mtime = _file_mtime_ns(target)
    with _CACHE_LOCK:
        entry = _ARTIFACT_CACHE.get(key)
        if entry is not None and entry[0] == mtime:
            return entry[1]
        model = load_trained_model(task, model_name, raw=raw, models_dir=resolved_dir)
        _ARTIFACT_CACHE[key] = (_file_mtime_ns(target), model)
        return model


def validate_and_align_input(
    input_df: pd.DataFrame,
    bundle: Dict[str, Any],
) -> Tuple[pd.DataFrame, List[str]]:
    """
    Validate unseen input DataFrame against the persisted training schema.
    Missing optional columns are filled with NaN (handled by training imputer);
    numeric columns are coerced safely and infinities converted to NaN.
    """
    raw_cols: List[str] = bundle["raw_feature_columns"]
    numeric_cols: List[str] = bundle["numeric_columns"]
    warnings_list: List[str] = []

    df_clean = input_df.copy()
    df_clean.columns = [str(c).strip() for c in df_clean.columns]

    missing_cols = [c for c in raw_cols if c not in df_clean.columns]
    if len(missing_cols) == len(raw_cols):
        raise ValueError(
            "Uploaded CSV shares zero feature columns with the trained model schema."
        )
    if missing_cols:
        warnings_list.append(
            f"{len(missing_cols)} expected feature columns were missing and will be imputed using training medians."
        )
        for col in missing_cols:
            df_clean[col] = np.nan

    aligned = df_clean[raw_cols].copy()
    for col in numeric_cols:
        vals = pd.to_numeric(aligned[col], errors="coerce")
        vals = vals.replace([np.inf, -np.inf], np.nan)
        aligned[col] = vals.astype(np.float32)

    return aligned, warnings_list


def transform_for_inference(aligned_df: pd.DataFrame, bundle: Dict[str, Any]) -> np.ndarray:
    """Apply persisted preprocessor and feature-selection indices."""
    preprocessor = bundle["preprocessor"]
    selected_indices: List[int] = bundle["selected_indices"]
    transformed = preprocessor.transform(aligned_df).astype(np.float32)
    return transformed[:, selected_indices]


def predict_records(
    input_df: pd.DataFrame,
    binary_model_name: str | None = None,
    multiclass_model_name: str | None = None,
    models_dir=MODELS_DIR,
    use_cache: bool = True,
) -> Tuple[pd.DataFrame, List[str]]:
    """Run binary detection, multiclass categorization, and risk assessment on unseen records."""
    if use_cache:
        bundle = get_cached_bundle(models_dir)
        eval_summary = get_cached_eval_summary(models_dir)
    else:
        bundle = load_preprocessing_bundle(models_dir)
        eval_summary = load_evaluation_summary(models_dir) or {}

    bin_name = binary_model_name or eval_summary.get("best_binary_model", "Random Forest")
    multi_name = multiclass_model_name or eval_summary.get("best_multiclass_model", "Random Forest")

    if use_cache:
        bin_model = get_cached_model("binary", bin_name, raw=False, models_dir=models_dir)
        multi_model = get_cached_model("multiclass", multi_name, raw=False, models_dir=models_dir)
    else:
        bin_model = load_trained_model("binary", bin_name, raw=False, models_dir=models_dir)
        multi_model = load_trained_model("multiclass", multi_name, raw=False, models_dir=models_dir)
    label_encoder = bundle["label_encoder"]

    aligned, warnings_list = validate_and_align_input(input_df, bundle)
    X_inf = transform_for_inference(aligned, bundle)

    bin_preds = bin_model.predict(X_inf)
    if hasattr(bin_model, "predict_proba"):
        bin_probs = bin_model.predict_proba(X_inf)
        bin_conf = np.max(bin_probs, axis=1)
    else:
        bin_conf = np.ones(len(bin_preds), dtype=float)

    multi_preds = multi_model.predict(X_inf)
    multi_labels = label_encoder.inverse_transform(multi_preds.astype(int))
    if hasattr(multi_model, "predict_proba"):
        multi_probs = multi_model.predict_proba(X_inf)
        multi_conf = np.max(multi_probs, axis=1)
    else:
        multi_conf = bin_conf

    # Compute bounded anomaly context using training-derived 99th percentile feature L2 norm
    norms = np.linalg.norm(X_inf, axis=1)
    p99 = float(bundle.get("train_norm_p99", 0.0) or 0.0)
    if p99 <= 0.0:
        p99 = float(np.percentile(norms, 99)) if len(norms) > 1 else max(float(norms[0]), 1.0)
    anom_scores = np.clip(norms / max(p99, 1e-6), 0.0, 1.0)

    records = []
    for i in range(len(X_inf)):
        is_mal = int(bin_preds[i]) == 1
        cat = str(multi_labels[i]) if is_mal else "Normal"
        if is_mal and cat.lower() in {"normal", "benign"}:
            cat = "Attack"
        conf = float(multi_conf[i]) if is_mal else float(bin_conf[i])

        risk = compute_risk_assessment(
            is_malicious=is_mal,
            attack_category=cat,
            model_confidence=conf,
            anomaly_context_score=float(anom_scores[i]),
        )
        records.append(
            {
                "Record_Index": i,
                "Prediction": "Malicious" if is_mal else "Normal",
                "Attack_Category": cat,
                "Confidence_Pct": round(conf * 100.0, 2),
                "Risk_Score": risk.risk_score,
                "Risk_Level": risk.risk_level,
                "Risk_Explanation": risk.explanation,
                "Top_Recommendation": risk.recommendations[0] if risk.recommendations else "",
            }
        )

    return pd.DataFrame(records), warnings_list
