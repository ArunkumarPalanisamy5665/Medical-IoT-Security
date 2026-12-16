"""Optimized Explainable AI (SHAP) module for global and local IoMT traffic explanations."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import shap

from config.settings import (
    MODELS_DIR,
    RANDOM_STATE,
    SHAP_BACKGROUND_SAMPLES,
    SHAP_EXPLAIN_SAMPLES,
    SHAP_SUMMARY_FILENAME,
)


def _extract_positive_class_shap(shap_values: Any, expected_value: Any) -> tuple[np.ndarray, float]:
    """Normalize SHAP output across binary/multiclass/tree/linear explainers into 2D (n_samples, n_features)."""
    if isinstance(shap_values, list):
        # Binary or multiclass list of arrays: pick class 1 (Malicious) if binary, else mean abs across attack classes
        arr = np.asarray(shap_values[1] if len(shap_values) == 2 else shap_values[-1])
        base = float(expected_value[1] if isinstance(expected_value, (list, np.ndarray)) and len(expected_value) > 1 else np.mean(expected_value))
        return arr, base

    arr = np.asarray(shap_values)
    if arr.ndim == 3:
        # shape (n_samples, n_features, n_classes) -> take positive/malicious class index 1
        cls_idx = 1 if arr.shape[2] >= 2 else 0
        arr = arr[:, :, cls_idx]
        base = float(expected_value[cls_idx] if isinstance(expected_value, (list, np.ndarray)) and len(expected_value) > cls_idx else np.mean(expected_value))
        return arr, base

    base = float(np.mean(expected_value)) if isinstance(expected_value, (list, np.ndarray)) else float(expected_value)
    return arr, base


def _build_explainer(model: Any, X_bg: np.ndarray):
    model_type = type(model).__name__.lower()
    if any(k in model_type for k in ("forest", "tree", "xgb", "gradientboosting")):
        return shap.TreeExplainer(model)
    if "logistic" in model_type or "linear" in model_type:
        return shap.LinearExplainer(model, X_bg)
    return shap.KernelExplainer(model.predict_proba, X_bg[:50])


def compute_global_shap_summary(
    raw_model: Any,
    X_sample: np.ndarray,
    feature_names: List[str],
    max_bg: int = SHAP_BACKGROUND_SAMPLES,
    max_explain: int = SHAP_EXPLAIN_SAMPLES,
    random_state: int = RANDOM_STATE,
) -> Dict[str, Any]:
    """Compute bounded global SHAP feature importance without exhausting laptop RAM."""
    rng = np.random.default_rng(random_state)
    n = len(X_sample)
    bg_idx = rng.choice(n, size=min(n, max_bg), replace=False)
    ex_idx = rng.choice(n, size=min(n, max_explain), replace=False)

    X_bg = X_sample[bg_idx]
    X_ex = X_sample[ex_idx]

    explainer = _build_explainer(raw_model, X_bg)
    raw_vals = explainer.shap_values(X_ex)
    vals_2d, base_val = _extract_positive_class_shap(raw_vals, explainer.expected_value)

    mean_abs = np.mean(np.abs(vals_2d), axis=0)
    order = np.argsort(mean_abs)[::-1]

    ranked = [
        {
            "feature": feature_names[i],
            "mean_abs_shap": round(float(mean_abs[i]), 6),
        }
        for i in order
    ]

    return {
        "base_value": round(base_val, 6),
        "samples_explained": int(len(X_ex)),
        "feature_importance": ranked,
    }


def explain_single_record(
    raw_model: Any,
    X_background: np.ndarray,
    X_record: np.ndarray,
    feature_names: List[str],
    top_k: int = 8,
) -> Dict[str, Any]:
    """Generate SHAP contributions and a human-readable explanation for one network flow."""
    row = X_record.reshape(1, -1)
    explainer = _build_explainer(raw_model, X_background[:SHAP_BACKGROUND_SAMPLES])
    raw_vals = explainer.shap_values(row)
    vals_2d, base_val = _extract_positive_class_shap(raw_vals, explainer.expected_value)

    contribs = vals_2d[0]
    order = np.argsort(np.abs(contribs))[::-1][:top_k]

    top_factors = []
    for idx in order:
        val = float(contribs[idx])
        top_factors.append(
            {
                "feature": feature_names[idx],
                "shap_value": round(val, 5),
                "scaled_feature_value": round(float(row[0, idx]), 4),
                "direction": "Increases Threat Risk" if val > 0 else "Supports Normal Traffic",
            }
        )

    risk_drivers = [f["feature"] for f in top_factors if f["shap_value"] > 0][:3]
    normal_drivers = [f["feature"] for f in top_factors if f["shap_value"] <= 0][:2]

    narrative_parts = []
    if risk_drivers:
        narrative_parts.append(
            f"Primary threat-driving features: {', '.join(risk_drivers)}."
        )
    if normal_drivers:
        narrative_parts.append(
            f"Features shifting toward normal baseline: {', '.join(normal_drivers)}."
        )
    if not narrative_parts:
        narrative_parts.append("All inspected features contributed near baseline.")

    return {
        "base_value": round(base_val, 5),
        "top_factors": top_factors,
        "narrative": " ".join(narrative_parts),
    }


def save_shap_summary(summary: Dict[str, Any], models_dir: Path = MODELS_DIR) -> Path:
    models_dir.mkdir(parents=True, exist_ok=True)
    out = models_dir / SHAP_SUMMARY_FILENAME
    out.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return out


def load_shap_summary(models_dir: Path = MODELS_DIR) -> Optional[Dict[str, Any]]:
    path = models_dir / SHAP_SUMMARY_FILENAME
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))
