"""Recorded Dataset Replay Simulation Router (SSE Streaming + User-Isolated State)."""

from __future__ import annotations

import asyncio
import json
import uuid
from typing import Any, Dict, Optional

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from api.deps import get_session_token, require_permission
from api.state import (
    get_active_dataset,
    get_user_replay_context,
    set_user_replay_stream,
)
from config.settings import AUTH_DB_PATH, DATASET_PROFILE_FILENAME, MODELS_DIR, REPORTS_DIR
from src.auth_service import authorize
from src.billing_service import QuotaExceededError, consume_quota
from src.incident_service import record_alert_from_prediction
from src.explainable_ai import explain_single_record, load_shap_summary
from src.prediction import (
    get_cached_bundle,
    get_cached_eval_summary,
    get_cached_model,
    transform_for_inference,
    validate_and_align_input,
)
from src.replay_engine import (
    REPLAY_SCENARIOS,
    ReplaySessionState,
    build_heldout_replay_pool,
    filter_replay_scenario,
    pause_replay,
    reset_replay,
    resume_replay,
    start_replay,
    step_replay,
    stop_replay,
)
from src.report_generator import export_pdf_report, sanitize_csv_dataframe
from src.risk_assessment import compute_risk_assessment

router = APIRouter(prefix="/api/replay", tags=["Dataset Replay"])


class ReplayStartRequest(BaseModel):
    scenario: str = "Mixed Held-Out Stream"
    max_records: int = Field(default=40, ge=5, le=120)
    interval_sec: float = Field(default=0.8, ge=0.2, le=3.0)
    batch_size: int = Field(default=1, ge=1, le=5)
    binary_model: Optional[str] = None
    multiclass_model: Optional[str] = None


class ReplayControlRequest(BaseModel):
    action: str  # pause | resume | stop | reset
    interval_sec: Optional[float] = Field(default=None, ge=0.2, le=3.0)
    batch_size: Optional[int] = Field(default=None, ge=1, le=5)


class ReplayShapRequest(BaseModel):
    step: int = Field(..., ge=1)


def _serialize_replay_state(state: ReplaySessionState) -> Dict[str, Any]:
    mal_count = sum(1 for r in state.history if r["Predicted_Binary"] == "Malicious")
    mean_lat = (
        round(sum(r["Latency_Ms"] for r in state.history) / len(state.history), 2)
        if state.history
        else 0.0
    )
    cat_dist: Dict[str, int] = {}
    for r in state.history:
        cat = r["Predicted_Category"]
        cat_dist[cat] = cat_dist.get(cat, 0) + 1

    return {
        "banner": "Recorded Dataset Replay Simulation — No Live Medical Device Connection.",
        "status": state.status,
        "scenario": state.scenario,
        "cursor": state.cursor,
        "total_records": state.total_records,
        "replayed_count": state.replayed_count,
        "interval_sec": state.interval_sec,
        "batch_size": state.batch_size,
        "correct_binary": state.correct_binary,
        "incorrect_binary": state.incorrect_binary,
        "correct_category": state.correct_category,
        "incorrect_category": state.incorrect_category,
        "binary_accuracy_pct": state.binary_accuracy_pct,
        "category_accuracy_pct": state.category_accuracy_pct,
        "malicious_detected": mal_count,
        "mean_latency_ms": mean_lat,
        "category_distribution": cat_dist,
        "history": state.history,
    }


@router.get("/state")
def get_replay_state(user: dict = Depends(require_permission("run_replay"))):
    state, _, models_cfg = get_user_replay_context(user["id"])
    return {
        "scenarios": REPLAY_SCENARIOS,
        "models": models_cfg,
        "state": _serialize_replay_state(state),
    }


@router.post("/start")
def start_replay_session(
    payload: ReplayStartRequest,
    user: dict = Depends(require_permission("run_replay", "replay_start")),
):
    if payload.scenario not in REPLAY_SCENARIOS:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported replay scenario.")

    _, active_df, _ = get_active_dataset()
    if active_df is None or active_df.empty:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No active dataset loaded.")

    try:
        consume_quota(replays=1, db_path=AUTH_DB_PATH)
    except QuotaExceededError as exc:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc))

    pool = build_heldout_replay_pool(active_df)
    stream_df = filter_replay_scenario(pool, scenario=payload.scenario, max_records=payload.max_records)
    if stream_df.empty:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"No held-out records for scenario '{payload.scenario}'.")

    state, _, _ = get_user_replay_context(user["id"])
    reset_replay(state, total_records=len(stream_df), scenario=payload.scenario)
    state.interval_sec = payload.interval_sec
    state.batch_size = payload.batch_size
    start_replay(state, total_records=len(stream_df), scenario=payload.scenario)
    set_user_replay_stream(user["id"], stream_df, payload.binary_model, payload.multiclass_model)

    return {"state": _serialize_replay_state(state)}


@router.post("/control")
def control_replay_session(
    payload: ReplayControlRequest,
    user: dict = Depends(require_permission("run_replay", "replay_control")),
):
    state, stream_df, _ = get_user_replay_context(user["id"])
    if payload.interval_sec is not None:
        state.interval_sec = payload.interval_sec
    if payload.batch_size is not None:
        state.batch_size = payload.batch_size

    action = payload.action.strip().lower()
    if action == "pause":
        pause_replay(state)
    elif action == "resume":
        resume_replay(state)
    elif action == "stop":
        stop_replay(state)
    elif action == "reset":
        total = len(stream_df) if stream_df is not None else 0
        reset_replay(state, total_records=total)
    else:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid replay control action.")

    return {"state": _serialize_replay_state(state)}


@router.get("/stream")
async def stream_replay_events(
    request: Request,
    user: dict = Depends(require_permission("run_replay", "replay_stream")),
):
    """Server-Sent Events stream using HttpOnly cookie auth; revalidates authorization each tick."""
    token = get_session_token(request)
    user_id = user["id"]

    async def event_generator():
        while True:
            if await request.is_disconnected():
                break

            # Revalidate authorization on long-running stream
            try:
                authorize(token, "run_replay", db_path=AUTH_DB_PATH, resource="replay_stream_tick")
            except PermissionError:
                yield f"event: error\ndata: {json.dumps({'detail': 'Session expired or unauthorized.'})}\n\n"
                break

            state, stream_df, models_cfg = get_user_replay_context(user_id)
            if state.status != "running" or stream_df is None or stream_df.empty:
                yield f"event: state\ndata: {json.dumps(_serialize_replay_state(state))}\n\n"
                break

            processed = step_replay(
                state=state,
                stream_df=stream_df,
                binary_model_name=models_cfg.get("binary_model"),
                multiclass_model_name=models_cfg.get("multiclass_model"),
                models_dir=MODELS_DIR,
            )
            if processed > 0:
                # Auto-persist malicious detections as idempotent threat alerts
                for rec in state.history[-processed:]:
                    if rec["Predicted_Binary"] == "Malicious":
                        record_alert_from_prediction(
                            event_id=rec["Event_ID"],
                            source="replay",
                            predicted_category=rec["Predicted_Category"],
                            actual_category=rec["Actual_Category"],
                            confidence=rec["Confidence_Pct"],
                            anomaly_score=rec.get("Anomaly_Score", 0.0),
                            risk_score=rec["Risk_Score"],
                            severity=rec["Risk_Level"],
                            latency_ms=rec["Latency_Ms"],
                            model_version=rec.get("Model_Version", "XGBoost"),
                            flow_metadata=rec.get("Flow_Meta", {}),
                            recommendations=[rec["Top_Recommendation"]] if rec.get("Top_Recommendation") else [],
                            db_path=AUTH_DB_PATH,
                        )
                try:
                    consume_quota(flows=processed, db_path=AUTH_DB_PATH)
                except QuotaExceededError as exc:
                    stop_replay(state)
                    yield f"event: quota_exceeded\ndata: {json.dumps({'detail': str(exc), 'state': _serialize_replay_state(state)})}\n\n"
                    break

            yield f"id: {state.cursor}\nevent: state\ndata: {json.dumps(_serialize_replay_state(state))}\n\n"
            if state.status != "running":
                break
            await asyncio.sleep(max(0.2, float(state.interval_sec)))

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/shap")
def explain_replay_step(
    payload: ReplayShapRequest,
    user: dict = Depends(require_permission("view_xai", "replay_shap")),
):
    state, _, models_cfg = get_user_replay_context(user["id"])
    if payload.step > len(state.history):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Replayed step not found.")

    rec = state.history[payload.step - 1]
    bundle = get_cached_bundle(MODELS_DIR)
    eval_sum = get_cached_eval_summary(MODELS_DIR)
    bin_model_name = models_cfg.get("binary_model") or eval_sum.get("best_binary_model", "XGBoost")
    raw_model = get_cached_model("binary", bin_model_name, raw=True, models_dir=MODELS_DIR)

    inputs_df = pd.DataFrame(state.input_rows)
    aligned, _ = validate_and_align_input(inputs_df, bundle)
    X_all = transform_for_inference(aligned, bundle)
    explanation = explain_single_record(
        raw_model=raw_model,
        X_background=X_all,
        X_record=X_all[payload.step - 1],
        feature_names=bundle["selected_feature_names"],
    )
    risk_obj = compute_risk_assessment(
        is_malicious=(rec["Predicted_Binary"] == "Malicious"),
        attack_category=rec["Predicted_Category"],
        model_confidence=rec["Confidence_Pct"] / 100.0,
    )
    return {
        "record": rec,
        "binary_model": bin_model_name,
        "explanation": explanation,
        "recommendations": risk_obj.recommendations,
        "risk_explanation": risk_obj.explanation,
        "disclaimer": risk_obj.disclaimer,
    }


@router.get("/export-csv")
def export_replay_csv(user: dict = Depends(require_permission("export_reports", "replay_export_csv"))):
    state, _, _ = get_user_replay_context(user["id"])
    if not state.history:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No replay history to export.")
    try:
        consume_quota(reports=1, db_path=AUTH_DB_PATH)
    except QuotaExceededError as exc:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc))

    df = sanitize_csv_dataframe(pd.DataFrame(state.history))
    return Response(
        content=df.to_csv(index=False).encode("utf-8"),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="iomt_replay_assessment.csv"'},
    )


@router.get("/export-pdf")
def export_replay_pdf(user: dict = Depends(require_permission("export_reports", "replay_export_pdf"))):
    state, _, _ = get_user_replay_context(user["id"])
    if not state.history:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No replay history to export.")
    try:
        consume_quota(reports=1, db_path=AUTH_DB_PATH)
    except QuotaExceededError as exc:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc))

    prof_path = MODELS_DIR / DATASET_PROFILE_FILENAME
    profile = json.loads(prof_path.read_text(encoding="utf-8")) if prof_path.exists() else {"dataset_name": "CICIoMT2024 Replay"}
    eval_sum = get_cached_eval_summary(MODELS_DIR) or {}
    shap_sum = load_shap_summary(MODELS_DIR)
    pdf_path = export_pdf_report(
        dataset_profile=profile,
        eval_summary=eval_sum,
        shap_summary=shap_sum,
        output_dir=REPORTS_DIR,
    )
    return Response(
        content=pdf_path.read_bytes(),
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="iomt_replay_security_report.pdf"'},
    )
