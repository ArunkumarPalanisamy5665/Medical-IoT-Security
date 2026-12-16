"""Threat Prediction & Risk Assessment Router (Batch CSV, Held-Out Demo, Single Record)."""

from __future__ import annotations

import io
from typing import Dict, Optional

import pandas as pd
from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from pydantic import BaseModel

from api.deps import require_permission
from api.state import (
    get_active_dataset,
    get_user_last_prediction,
    set_user_last_prediction,
)
from config.settings import AUTH_DB_PATH, MODELS_DIR
from src.billing_service import QuotaExceededError, consume_quota
from src.prediction import get_cached_bundle, get_cached_eval_summary, predict_records
from src.replay_engine import build_heldout_replay_pool
from src.report_generator import sanitize_csv_dataframe
from src.risk_assessment import compute_risk_assessment

router = APIRouter(prefix="/api/predict", tags=["Prediction & Risk"])

MAX_PREDICT_CSV_BYTES = 25 * 1024 * 1024


class DemoPredictRequest(BaseModel):
    binary_model: Optional[str] = None
    multiclass_model: Optional[str] = None
    sample_size: int = 200
    idempotency_key: Optional[str] = None


class SinglePredictRequest(BaseModel):
    features: Dict[str, float]
    binary_model: Optional[str] = None
    multiclass_model: Optional[str] = None
    idempotency_key: Optional[str] = None


def _run_prediction_with_quota(
    user: dict,
    X_df: pd.DataFrame,
    binary_model: Optional[str],
    multiclass_model: Optional[str],
    idempotency_key: Optional[str] = None,
) -> dict:
    try:
        results_df, warnings_list = predict_records(
            X_df,
            binary_model_name=binary_model,
            multiclass_model_name=multiclass_model,
            models_dir=MODELS_DIR,
            use_cache=True,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    try:
        billing = consume_quota(
            flows=len(results_df),
            idempotency_key=idempotency_key,
            db_path=AUTH_DB_PATH,
        )
    except QuotaExceededError as exc:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc))

    set_user_last_prediction(user["id"], X_df, results_df)
    mal_count = int((results_df["Prediction"] == "Malicious").sum())
    risk_dist = results_df["Risk_Level"].value_counts().to_dict()
    return {
        "total_records": len(results_df),
        "malicious_count": mal_count,
        "normal_count": len(results_df) - mal_count,
        "risk_distribution": risk_dist,
        "warnings": warnings_list,
        "predictions": results_df.to_dict(orient="records"),
        "billing": billing,
        "disclaimer": "Model Confidence is a calibrated score, not a clinically or empirically validated attack probability.",
    }


@router.get("/schema")
def get_prediction_schema(user: dict = Depends(require_permission("run_prediction"))):
    try:
        bundle = get_cached_bundle(MODELS_DIR)
        eval_sum = get_cached_eval_summary(MODELS_DIR)
    except FileNotFoundError:
        return {"ready": False, "selected_features": [], "defaults": {}, "binary_models": [], "multiclass_models": []}

    top_feats = bundle["selected_feature_names"][:10]
    _, active_df, _ = get_active_dataset()
    defaults: Dict[str, float] = {}
    for f in top_feats:
        if active_df is not None and f in active_df.columns and pd.api.types.is_numeric_dtype(active_df[f]):
            defaults[f] = round(float(active_df[f].median()), 4)
        else:
            defaults[f] = 0.0

    return {
        "ready": True,
        "selected_features": top_feats,
        "defaults": defaults,
        "binary_models": list(eval_sum.get("binary_metrics", {}).keys()),
        "multiclass_models": list(eval_sum.get("multiclass_metrics", {}).keys()),
        "best_binary_model": eval_sum.get("best_binary_model"),
        "best_multiclass_model": eval_sum.get("best_multiclass_model"),
    }


@router.post("/demo")
def predict_heldout_demo(
    payload: DemoPredictRequest,
    user: dict = Depends(require_permission("run_prediction", "predict_demo")),
):
    _, active_df, _ = get_active_dataset()
    if active_df is None or active_df.empty:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No active dataset loaded.")

    heldout = build_heldout_replay_pool(active_df)
    n = min(max(1, payload.sample_size), len(heldout), 1000)
    sample_df = heldout.drop(
        columns=["binary_label", "attack_category", "_actual_binary", "_actual_category"],
        errors="ignore",
    ).sample(n=n, random_state=42)

    return _run_prediction_with_quota(
        user,
        sample_df,
        payload.binary_model,
        payload.multiclass_model,
        idempotency_key=payload.idempotency_key,
    )


@router.post("/batch")
async def predict_batch_csv(
    file: UploadFile = File(...),
    binary_model: Optional[str] = Form(default=None),
    multiclass_model: Optional[str] = Form(default=None),
    idempotency_key: Optional[str] = Form(default=None),
    user: dict = Depends(require_permission("run_prediction", "predict_batch")),
):
    if not (file.filename or "").lower().endswith(".csv"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only .csv files are permitted.")
    raw = await file.read()
    if len(raw) == 0 or len(raw) > MAX_PREDICT_CSV_BYTES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="CSV must be non-empty and under 25 MB.")

    try:
        df = pd.read_csv(io.BytesIO(raw), low_memory=False)
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Failed to parse CSV file.")
    if df.empty:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded CSV has no rows.")

    df = df.drop(columns=["binary_label", "attack_category"], errors="ignore")
    return _run_prediction_with_quota(
        user,
        df,
        binary_model,
        multiclass_model,
        idempotency_key=idempotency_key,
    )


@router.post("/single")
def predict_single_record(
    payload: SinglePredictRequest,
    user: dict = Depends(require_permission("run_prediction", "predict_single")),
):
    if not payload.features:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Feature dictionary cannot be empty.")
    row_df = pd.DataFrame([payload.features])
    out = _run_prediction_with_quota(
        user,
        row_df,
        payload.binary_model,
        payload.multiclass_model,
        idempotency_key=payload.idempotency_key,
    )
    first = out["predictions"][0]
    risk_obj = compute_risk_assessment(
        is_malicious=(first["Prediction"] == "Malicious"),
        attack_category=first["Attack_Category"],
        model_confidence=first["Confidence_Pct"] / 100.0,
    )
    out["risk_details"] = {
        "severity_weight": risk_obj.severity_weight,
        "explanation": risk_obj.explanation,
        "recommendations": risk_obj.recommendations,
        "disclaimer": risk_obj.disclaimer,
    }
    return out


@router.get("/export-csv")
def export_last_predictions_csv(user: dict = Depends(require_permission("export_reports"))):
    last = get_user_last_prediction(user["id"])
    if not last or last["results_df"].empty:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No prediction results available to export.")
    safe_df = sanitize_csv_dataframe(last["results_df"])
    csv_bytes = safe_df.to_csv(index=False).encode("utf-8")
    return Response(
        content=csv_bytes,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="iomt_threat_predictions.csv"'},
    )
