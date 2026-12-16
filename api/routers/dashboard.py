"""Security Overview Dashboard & Simulated Subscription/Usage Metering Router."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel

from api.deps import get_session_token, require_permission
from api.state import get_active_dataset
from config.settings import AUTH_DB_PATH, DATASET_PROFILE_FILENAME, MODELS_DIR
from src.billing_service import PLAN_CATALOG, get_subscription_and_usage, update_subscription_plan
from src.prediction import get_cached_eval_summary

router = APIRouter(prefix="/api", tags=["Dashboard & Billing"])


class PlanUpdateRequest(BaseModel):
    plan_tier: str


@router.get("/dashboard/overview")
def dashboard_overview(user: dict = Depends(require_permission("view_dashboard"))):
    ds_path, active_df, active_profile = get_active_dataset()
    prof_path = MODELS_DIR / DATASET_PROFILE_FILENAME
    dataset_profile = active_profile
    if dataset_profile is None and prof_path.exists():
        dataset_profile = json.loads(prof_path.read_text(encoding="utf-8"))

    eval_summary = get_cached_eval_summary(MODELS_DIR) or None

    segment_trend = []
    if active_df is not None and not active_df.empty:
        n_buckets = 10
        indices = np.array_split(np.arange(len(active_df)), n_buckets)
        for idx, chunk in enumerate(indices, start=1):
            sub = active_df.iloc[chunk]
            norm_cnt = int((sub["binary_label"] == 0).sum())
            mal_cnt = int((sub["binary_label"] == 1).sum())
            segment_trend.append({"segment": f"S{idx}", "normal": norm_cnt, "malicious": mal_cnt})

    model_comparison = []
    if eval_summary:
        for m_name, splits in eval_summary.get("binary_metrics", {}).items():
            t = splits.get("test", {})
            model_comparison.append(
                {
                    "model": m_name,
                    "accuracy": t.get("accuracy"),
                    "f1_macro": t.get("f1_macro"),
                    "roc_auc": t.get("roc_auc"),
                    "is_best": m_name == eval_summary.get("best_binary_model"),
                }
            )

    billing = get_subscription_and_usage(AUTH_DB_PATH)
    return {
        "dataset_name": ds_path.name if ds_path else (dataset_profile or {}).get("dataset_name"),
        "dataset_profile": dataset_profile,
        "eval_summary": {
            "best_binary_model": eval_summary.get("best_binary_model"),
            "best_multiclass_model": eval_summary.get("best_multiclass_model"),
            "binary_class_names": eval_summary.get("binary_class_names"),
            "multiclass_class_names": eval_summary.get("multiclass_class_names"),
            "selected_features_count": len(eval_summary.get("selected_features", [])),
            "preprocessing_summary": eval_summary.get("preprocessing_summary"),
            "model_comparison": model_comparison,
        }
        if eval_summary
        else None,
        "segment_trend": segment_trend,
        "billing": billing,
        "system_status": "Models Ready & Evaluated" if eval_summary else "Awaiting Model Training",
    }


@router.get("/billing/plans")
def list_billing_plans():
    """Public pricing catalog (clearly marked simulated for demo mode)."""
    return {
        "disclaimer": "Simulated SaaS Billing — Demonstration Mode",
        "plans": [
            {"id": k, **v} for k, v in PLAN_CATALOG.items()
        ],
    }


@router.get("/billing/status")
def billing_status(user: dict = Depends(require_permission("view_dashboard"))):
    return get_subscription_and_usage(AUTH_DB_PATH)


@router.post("/billing/plan")
def change_billing_plan(
    payload: PlanUpdateRequest,
    request: Request,
    user: dict = Depends(require_permission("manage_users", "billing_plan")),
):
    token = get_session_token(request)
    try:
        return update_subscription_plan(token, payload.plan_tier, db_path=AUTH_DB_PATH)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
