"""Machine Learning model training, validation-based selection, calibration, and persistence."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import joblib
import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import RandomForestClassifier
from sklearn.frozen import FrozenEstimator
from sklearn.linear_model import LogisticRegression
from sklearn.tree import DecisionTreeClassifier
from sklearn.utils.class_weight import compute_sample_weight
from xgboost import XGBClassifier

from config.settings import (
    BINARY_MODEL_PREFIX,
    EVALUATION_SUMMARY_FILENAME,
    MODELS_DIR,
    MULTICLASS_MODEL_PREFIX,
    RANDOM_STATE,
)
from src.model_evaluation import evaluate_classifier
from src.preprocessing import PreparedDatasets

SUPPORTED_MODELS = [
    "Logistic Regression",
    "Decision Tree",
    "Random Forest",
    "XGBoost",
]


def _build_estimator(
    name: str,
    n_classes: int,
    scale_pos_weight: float = 1.0,
    params: Optional[Dict[str, Any]] = None,
    random_state: int = RANDOM_STATE,
) -> Any:
    cfg = params or {}
    if name == "Logistic Regression":
        return LogisticRegression(
            C=float(cfg.get("C", 1.0)),
            max_iter=int(cfg.get("max_iter", 1000)),
            class_weight="balanced",
            random_state=random_state,
        )
    if name == "Decision Tree":
        return DecisionTreeClassifier(
            max_depth=cfg.get("max_depth", 14),
            min_samples_split=int(cfg.get("min_samples_split", 4)),
            class_weight="balanced",
            random_state=random_state,
        )
    if name == "Random Forest":
        return RandomForestClassifier(
            n_estimators=int(cfg.get("n_estimators", 120)),
            max_depth=cfg.get("max_depth", 18),
            min_samples_split=int(cfg.get("min_samples_split", 4)),
            class_weight="balanced",
            random_state=random_state,
            n_jobs=-1,
        )
    if name == "XGBoost":
        is_binary = n_classes <= 2
        return XGBClassifier(
            n_estimators=int(cfg.get("n_estimators", 150)),
            max_depth=int(cfg.get("max_depth", 6)),
            learning_rate=float(cfg.get("learning_rate", 0.1)),
            subsample=0.85,
            colsample_bytree=0.85,
            objective="binary:logistic" if is_binary else "multi:softprob",
            eval_metric="logloss" if is_binary else "mlogloss",
            scale_pos_weight=scale_pos_weight if is_binary else 1.0,
            random_state=random_state,
            n_jobs=-1,
            tree_method="hist",
        )
    raise ValueError(f"Unsupported model: {name}")


def _maybe_calibrate(estimator: Any, X_cal: np.ndarray, y_cal: np.ndarray, enable: bool) -> Any:
    """Calibrate probabilities on dedicated calibration data using FrozenEstimator + sigmoid (Platt) scaling."""
    if not enable:
        return estimator
    unique, counts = np.unique(y_cal, return_counts=True)
    if len(unique) < 2 or counts.min() < 5:
        return estimator
    calibrated = CalibratedClassifierCV(
        estimator=FrozenEstimator(estimator),
        method="sigmoid",
    )
    calibrated.fit(X_cal, y_cal)
    return calibrated


def _train_task_models(
    task_name: str,
    X_train: np.ndarray,
    y_train: np.ndarray,
    X_cal: np.ndarray,
    y_cal: np.ndarray,
    X_val: np.ndarray,
    y_val: np.ndarray,
    X_test: np.ndarray,
    y_test: np.ndarray,
    class_names: List[str],
    model_names: List[str],
    model_params: Optional[Dict[str, Dict[str, Any]]] = None,
    calibrate_probabilities: bool = True,
    random_state: int = RANDOM_STATE,
    progress_callback: Optional[Callable[[str, float], None]] = None,
) -> Dict[str, Any]:
    n_classes = len(class_names)
    pos_count = int((y_train == 1).sum())
    neg_count = int((y_train == 0).sum())
    spw = float(neg_count / max(pos_count, 1)) if n_classes == 2 else 1.0

    results: Dict[str, Any] = {}
    trained_models: Dict[str, Any] = {}
    raw_models: Dict[str, Any] = {}
    calibration_verified: Dict[str, bool] = {}

    for idx, name in enumerate(model_names):
        if progress_callback:
            progress_callback(f"Training {task_name}: {name}", (idx + 0.1) / len(model_names))

        params = (model_params or {}).get(name, {})
        estimator = _build_estimator(
            name=name,
            n_classes=n_classes,
            scale_pos_weight=spw,
            params=params,
            random_state=random_state,
        )

        t0 = time.perf_counter()
        if name == "XGBoost" and n_classes > 2:
            sample_weights = compute_sample_weight("balanced", y_train)
            estimator.fit(X_train, y_train, sample_weight=sample_weights)
        else:
            estimator.fit(X_train, y_train)
        train_time = time.perf_counter() - t0

        raw_models[name] = estimator
        served_model = _maybe_calibrate(estimator, X_cal, y_cal, enable=calibrate_probabilities)
        trained_models[name] = served_model
        calibration_verified[name] = isinstance(served_model, CalibratedClassifierCV)

        val_metrics = evaluate_classifier(
            served_model, X_val, y_val, class_names=class_names, train_time_sec=train_time
        )
        test_metrics = evaluate_classifier(
            served_model, X_test, y_test, class_names=class_names, train_time_sec=train_time
        )

        results[name] = {
            "validation": val_metrics,
            "test": test_metrics,
        }

    # Select best model strictly by validation Macro F1-score (with Recall tie-breaker)
    best_model_name = max(
        results.keys(),
        key=lambda m: (
            results[m]["validation"]["f1_macro"],
            results[m]["validation"]["recall_macro"],
        ),
    )

    return {
        "best_model_name": best_model_name,
        "metrics": results,
        "trained_models": trained_models,
        "raw_models": raw_models,
        "class_names": class_names,
        "calibration_verified": calibration_verified,
    }


def train_and_evaluate_all(
    prepared: PreparedDatasets,
    model_names: Optional[List[str]] = None,
    model_params: Optional[Dict[str, Dict[str, Any]]] = None,
    calibrate_probabilities: bool = True,
    models_dir: Path = MODELS_DIR,
    random_state: int = RANDOM_STATE,
    progress_callback: Optional[Callable[[str, float], None]] = None,
) -> Dict[str, Any]:
    """Train both binary and multiclass models, persist artifacts, and return evaluation summary."""
    selected_models = model_names or SUPPORTED_MODELS
    models_dir.mkdir(parents=True, exist_ok=True)

    binary_outcome = _train_task_models(
        task_name="Binary (Normal vs Malicious)",
        X_train=prepared.X_train,
        y_train=prepared.y_train_bin,
        X_cal=prepared.X_cal,
        y_cal=prepared.y_cal_bin,
        X_val=prepared.X_val,
        y_val=prepared.y_val_bin,
        X_test=prepared.X_test,
        y_test=prepared.y_test_bin,
        class_names=["Normal", "Malicious"],
        model_names=selected_models,
        model_params=model_params,
        calibrate_probabilities=calibrate_probabilities,
        random_state=random_state,
        progress_callback=progress_callback,
    )

    multi_classes = [str(c) for c in prepared.label_encoder.classes_]
    if len(multi_classes) >= 2:
        multi_outcome = _train_task_models(
            task_name="Multiclass (Attack Categories)",
            X_train=prepared.X_train,
            y_train=prepared.y_train_multi,
            X_cal=prepared.X_cal,
            y_cal=prepared.y_cal_multi,
            X_val=prepared.X_val,
            y_val=prepared.y_val_multi,
            X_test=prepared.X_test,
            y_test=prepared.y_test_multi,
            class_names=multi_classes,
            model_names=selected_models,
            model_params=model_params,
            calibrate_probabilities=calibrate_probabilities,
            random_state=random_state,
            progress_callback=progress_callback,
        )
    else:
        multi_outcome = binary_outcome

    # Persist all trained models + raw uncalibrated models (for SHAP TreeExplainer)
    for name, mdl in binary_outcome["trained_models"].items():
        slug = name.lower().replace(" ", "_")
        joblib.dump(mdl, models_dir / f"{BINARY_MODEL_PREFIX}{slug}.joblib", compress=3)
        joblib.dump(
            binary_outcome["raw_models"][name],
            models_dir / f"{BINARY_MODEL_PREFIX}{slug}_raw.joblib",
            compress=3,
        )

    for name, mdl in multi_outcome["trained_models"].items():
        slug = name.lower().replace(" ", "_")
        joblib.dump(mdl, models_dir / f"{MULTICLASS_MODEL_PREFIX}{slug}.joblib", compress=3)
        joblib.dump(
            multi_outcome["raw_models"][name],
            models_dir / f"{MULTICLASS_MODEL_PREFIX}{slug}_raw.joblib",
            compress=3,
        )

    summary = {
        "best_binary_model": binary_outcome["best_model_name"],
        "best_multiclass_model": multi_outcome["best_model_name"],
        "binary_class_names": binary_outcome["class_names"],
        "multiclass_class_names": multi_outcome["class_names"],
        "binary_metrics": binary_outcome["metrics"],
        "multiclass_metrics": multi_outcome["metrics"],
        "selected_features": prepared.selected_feature_names,
        "preprocessing_summary": prepared.summary.to_dict(),
        "calibrated_probabilities": calibrate_probabilities,
        "calibration_method": "FrozenEstimator + CalibratedClassifierCV(method='sigmoid')",
        "calibration_verified": {
            "binary": binary_outcome["calibration_verified"],
            "multiclass": multi_outcome["calibration_verified"],
        },
        "split_strategy": prepared.split_strategy,
        "multiclass_xgb_sample_weighted": True,
    }

    (models_dir / EVALUATION_SUMMARY_FILENAME).write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    from src.prediction import clear_inference_cache

    clear_inference_cache(models_dir)
    return summary


def load_evaluation_summary(models_dir: Path = MODELS_DIR) -> Optional[Dict[str, Any]]:
    path = models_dir / EVALUATION_SUMMARY_FILENAME
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def load_trained_model(task: str, model_name: str, raw: bool = False, models_dir: Path = MODELS_DIR) -> Any:
    prefix = BINARY_MODEL_PREFIX if task == "binary" else MULTICLASS_MODEL_PREFIX
    slug = model_name.lower().replace(" ", "_")
    suffix = "_raw.joblib" if raw else ".joblib"
    path = models_dir / f"{prefix}{slug}{suffix}"
    if not path.exists():
        raise FileNotFoundError(f"Model file not found: {path}")
    return joblib.load(path)
