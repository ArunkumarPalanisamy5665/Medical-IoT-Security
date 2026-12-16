"""Explainable AI (SHAP), Security Reports, User Management & Audit Logs Router."""

from __future__ import annotations

import json
from typing import Optional

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field

from api.deps import get_session_token, require_permission
from api.state import get_user_last_prediction
from config.settings import AUTH_DB_PATH, DATASET_PROFILE_FILENAME, MODELS_DIR, REPORTS_DIR
from src.auth_service import (
    admin_reset_password,
    create_user,
    get_audit_logs,
    list_users,
    log_audit_event,
    update_user_account,
)
from src.billing_service import QuotaExceededError, consume_quota
from src.explainable_ai import explain_single_record, load_shap_summary
from src.prediction import (
    get_cached_bundle,
    get_cached_eval_summary,
    get_cached_model,
    transform_for_inference,
    validate_and_align_input,
)
from src.report_generator import export_csv_report, export_pdf_report, sanitize_csv_dataframe

router = APIRouter(prefix="/api", tags=["XAI, Reports & Users"])


class LocalShapRequest(BaseModel):
    record_index: int = Field(default=0, ge=0)


class CreateUserRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=32)
    full_name: str = Field(..., min_length=1, max_length=80)
    role: str
    password: str = Field(..., min_length=8, max_length=256)


class UpdateUserRequest(BaseModel):
    role: Optional[str] = None
    is_active: Optional[bool] = None
    full_name: Optional[str] = None


class ResetPasswordRequest(BaseModel):
    new_password: str = Field(..., min_length=8, max_length=256)


@router.get("/xai/global")
def get_global_shap(user: dict = Depends(require_permission("view_xai"))):
    shap_sum = load_shap_summary(MODELS_DIR)
    eval_sum = get_cached_eval_summary(MODELS_DIR)
    last = get_user_last_prediction(user["id"])
    last_count = len(last["results_df"]) if last else 0
    return {
        "shap_summary": shap_sum,
        "best_binary_model": (eval_sum or {}).get("best_binary_model"),
        "available_prediction_records": last_count,
        "note": "SHAP attributions show feature contributions to model output, not causal relationships.",
    }


@router.post("/xai/local")
def compute_local_shap(
    payload: LocalShapRequest,
    user: dict = Depends(require_permission("view_xai", "xai_local")),
):
    last = get_user_last_prediction(user["id"])
    if not last or last["inputs_df"].empty:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Run a batch or demo prediction first to inspect individual record SHAP explanations.",
        )
    if payload.record_index >= len(last["inputs_df"]):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Record index out of range.")

    bundle = get_cached_bundle(MODELS_DIR)
    eval_sum = get_cached_eval_summary(MODELS_DIR) or {}
    best_model = eval_sum.get("best_binary_model", "XGBoost")
    raw_model = get_cached_model("binary", best_model, raw=True, models_dir=MODELS_DIR)

    aligned, _ = validate_and_align_input(last["inputs_df"], bundle)
    X_all = transform_for_inference(aligned, bundle)
    explanation = explain_single_record(
        raw_model=raw_model,
        X_background=X_all,
        X_record=X_all[payload.record_index],
        feature_names=bundle["selected_feature_names"],
    )
    pred_row = last["results_df"].iloc[payload.record_index].to_dict()
    return {
        "model": best_model,
        "record_index": payload.record_index,
        "prediction": pred_row,
        "explanation": explanation,
    }


@router.get("/reports/export/csv")
def download_assessment_csv(user: dict = Depends(require_permission("export_reports", "report_csv"))):
    eval_sum = get_cached_eval_summary(MODELS_DIR)
    if not eval_sum:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No evaluation summary available.")
    try:
        consume_quota(reports=1, db_path=AUTH_DB_PATH)
    except QuotaExceededError as exc:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc))

    csv_path = export_csv_report(eval_sum, predictions_df=None, output_dir=REPORTS_DIR)
    log_audit_event(
        action="EXPORT_CSV_REPORT",
        resource=csv_path.name,
        status="SUCCESS",
        user_id=user["id"],
        username=user["username"],
        role=user["role"],
        db_path=AUTH_DB_PATH,
    )
    return Response(
        content=csv_path.read_bytes(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="iomt_security_assessment.csv"'},
    )


@router.get("/reports/export/pdf")
def download_assessment_pdf(user: dict = Depends(require_permission("export_reports", "report_pdf"))):
    eval_sum = get_cached_eval_summary(MODELS_DIR)
    prof_path = MODELS_DIR / DATASET_PROFILE_FILENAME
    if not eval_sum or not prof_path.exists():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Dataset profile or evaluation summary missing.")
    try:
        consume_quota(reports=1, db_path=AUTH_DB_PATH)
    except QuotaExceededError as exc:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc))

    profile = json.loads(prof_path.read_text(encoding="utf-8"))
    shap_sum = load_shap_summary(MODELS_DIR)
    pdf_path = export_pdf_report(profile, eval_sum, shap_sum, output_dir=REPORTS_DIR)
    log_audit_event(
        action="EXPORT_PDF_REPORT",
        resource=pdf_path.name,
        status="SUCCESS",
        user_id=user["id"],
        username=user["username"],
        role=user["role"],
        db_path=AUTH_DB_PATH,
    )
    return Response(
        content=pdf_path.read_bytes(),
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="iomt_security_assessment_report.pdf"'},
    )


@router.get("/users")
def api_list_users(request: Request, user: dict = Depends(require_permission("manage_users"))):
    token = get_session_token(request)
    return {"users": list_users(token, db_path=AUTH_DB_PATH)}


@router.post("/users")
def api_create_user(
    payload: CreateUserRequest,
    request: Request,
    user: dict = Depends(require_permission("manage_users", "create_user")),
):
    token = get_session_token(request)
    try:
        created = create_user(
            token,
            payload.username,
            payload.full_name,
            payload.role,
            payload.password,
            db_path=AUTH_DB_PATH,
        )
        return {"user": created}
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.patch("/users/{target_user_id}")
def api_update_user(
    target_user_id: int,
    payload: UpdateUserRequest,
    request: Request,
    user: dict = Depends(require_permission("manage_users", "update_user")),
):
    token = get_session_token(request)
    try:
        updated = update_user_account(
            token,
            target_user_id=target_user_id,
            role=payload.role,
            is_active=payload.is_active,
            full_name=payload.full_name,
            db_path=AUTH_DB_PATH,
        )
        return {"user": updated}
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.post("/users/{target_user_id}/reset-password")
def api_reset_password(
    target_user_id: int,
    payload: ResetPasswordRequest,
    request: Request,
    user: dict = Depends(require_permission("manage_users", "reset_password")),
):
    token = get_session_token(request)
    try:
        admin_reset_password(token, target_user_id, payload.new_password, db_path=AUTH_DB_PATH)
        return {"status": "password_reset"}
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.get("/audit-logs")
def api_audit_logs(
    request: Request,
    limit: int = 300,
    user: dict = Depends(require_permission("view_audit_logs")),
):
    token = get_session_token(request)
    return {"logs": get_audit_logs(token, limit=min(max(1, limit), 1000), db_path=AUTH_DB_PATH)}


@router.get("/audit-logs/export-csv")
def api_export_audit_logs_csv(
    request: Request,
    user: dict = Depends(require_permission("view_audit_logs")),
):
    token = get_session_token(request)
    logs = get_audit_logs(token, limit=1000, db_path=AUTH_DB_PATH)
    df = sanitize_csv_dataframe(pd.DataFrame(logs))
    return Response(
        content=df.to_csv(index=False).encode("utf-8"),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="iomt_security_audit_logs.csv"'},
    )
