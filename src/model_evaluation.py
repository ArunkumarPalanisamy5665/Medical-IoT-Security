"""Model evaluation metrics: Accuracy, P/R/F1, Macro-F1, FPR, FNR, ROC-AUC, and latency."""

from __future__ import annotations

import time
from typing import Any, Dict, List, Optional

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)


def _compute_fpr_fnr(cm: np.ndarray) -> tuple[float, float]:
    """Compute macro-averaged False Positive Rate and False Negative Rate from confusion matrix."""
    if cm.shape == (2, 2):
        tn, fp, fn, tp = cm.ravel()
        fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0
        fnr = fn / (fn + tp) if (fn + tp) > 0 else 0.0
        return float(fpr), float(fnr)

    # Multiclass macro-averaged FPR & FNR
    total = cm.sum()
    fprs, fnrs = [], []
    for i in range(cm.shape[0]):
        tp = cm[i, i]
        fn = cm[i, :].sum() - tp
        fp = cm[:, i].sum() - tp
        tn = total - (tp + fn + fp)
        fprs.append(fp / (fp + tn) if (fp + tn) > 0 else 0.0)
        fnrs.append(fn / (fn + tp) if (fn + tp) > 0 else 0.0)
    return float(np.mean(fprs)), float(np.mean(fnrs))


def evaluate_classifier(
    model: Any,
    X_eval: np.ndarray,
    y_eval: np.ndarray,
    class_names: Optional[List[str]] = None,
    train_time_sec: float = 0.0,
) -> Dict[str, Any]:
    """Evaluate a trained classifier on an independent dataset split."""
    t0 = time.perf_counter()
    y_pred = model.predict(X_eval)
    pred_time_sec = time.perf_counter() - t0

    labels = list(range(len(class_names))) if class_names else sorted(np.unique(y_eval).tolist())
    cm = confusion_matrix(y_eval, y_pred, labels=labels)
    fpr, fnr = _compute_fpr_fnr(cm)

    roc_auc: Optional[float] = None
    if hasattr(model, "predict_proba"):
        try:
            y_prob = model.predict_proba(X_eval)
            unique_classes = np.unique(y_eval)
            if len(unique_classes) == 2 and y_prob.shape[1] >= 2:
                roc_auc = float(roc_auc_score(y_eval, y_prob[:, 1]))
            elif len(unique_classes) > 2 and y_prob.shape[1] == len(labels):
                roc_auc = float(
                    roc_auc_score(y_eval, y_prob, multi_class="ovr", average="macro", labels=labels)
                )
        except Exception:
            roc_auc = None

    report_dict = classification_report(
        y_eval,
        y_pred,
        labels=labels,
        target_names=class_names if class_names else [str(l) for l in labels],
        output_dict=True,
        zero_division=0,
    )

    return {
        "accuracy": round(float(accuracy_score(y_eval, y_pred)), 4),
        "precision_macro": round(float(precision_score(y_eval, y_pred, average="macro", zero_division=0)), 4),
        "recall_macro": round(float(recall_score(y_eval, y_pred, average="macro", zero_division=0)), 4),
        "f1_macro": round(float(f1_score(y_eval, y_pred, average="macro", zero_division=0)), 4),
        "precision_weighted": round(float(precision_score(y_eval, y_pred, average="weighted", zero_division=0)), 4),
        "recall_weighted": round(float(recall_score(y_eval, y_pred, average="weighted", zero_division=0)), 4),
        "f1_weighted": round(float(f1_score(y_eval, y_pred, average="weighted", zero_division=0)), 4),
        "fpr": round(fpr, 4),
        "fnr": round(fnr, 4),
        "roc_auc": round(roc_auc, 4) if roc_auc is not None else None,
        "train_time_sec": round(float(train_time_sec), 3),
        "predict_time_sec": round(float(pred_time_sec), 4),
        "confusion_matrix": cm.tolist(),
        "class_names": class_names if class_names else [str(l) for l in labels],
        "classification_report": report_dict,
    }
