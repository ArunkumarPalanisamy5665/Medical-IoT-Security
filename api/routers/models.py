"""Model Evaluation & Background Training Job Router."""

from __future__ import annotations

import threading
import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from api.deps import require_permission
from api.state import _TRAIN_LOCK, create_job, get_active_dataset, get_job, update_job
from config.settings import AUTH_DB_PATH, MODELS_DIR
from src.auth_service import log_audit_event
from src.explainable_ai import compute_global_shap_summary, save_shap_summary
from src.model_training import SUPPORTED_MODELS, load_trained_model, train_and_evaluate_all
from src.prediction import get_cached_eval_summary
from src.preprocessing import prepare_ml_datasets, save_preprocessing_bundle

router = APIRouter(prefix="/api/models", tags=["Models"])


class TrainModelsRequest(BaseModel):
    model_names: List[str] = Field(default_factory=lambda: list(SUPPORTED_MODELS))
    calibrate_probabilities: bool = True
    max_features: int = Field(default=40, ge=5, le=79)
    remove_duplicates: bool = True
    rf_estimators: int = Field(default=120, ge=20, le=300)
    dt_max_depth: int = Field(default=14, ge=3, le=30)
    xgb_estimators: int = Field(default=150, ge=20, le=300)
    xgb_learning_rate: float = Field(default=0.1, ge=0.01, le=0.5)


@router.get("/evaluation")
def get_model_evaluation(user: dict = Depends(require_permission("view_model_eval"))):
    eval_summary = get_cached_eval_summary(MODELS_DIR)
    if not eval_summary:
        return {"available": False, "summary": None, "supported_models": SUPPORTED_MODELS}
    return {"available": True, "summary": eval_summary, "supported_models": SUPPORTED_MODELS}


def _run_training_worker(job_id: str, payload: TrainModelsRequest, actor: Dict[str, Any]) -> None:
    if not _TRAIN_LOCK.acquire(blocking=False):
        update_job(job_id, status="failed", error="Another model training job is already running.")
        return
    try:
        _, active_df, active_profile = get_active_dataset()
        if active_df is None or active_profile is None:
            update_job(job_id, status="failed", error="No active dataset loaded.")
            return

        update_job(job_id, progress=0.1, message="Running leakage-free preprocessing & feature selection...")
        prepared = prepare_ml_datasets(
            active_df,
            remove_duplicates=payload.remove_duplicates,
            max_features=payload.max_features,
        )
        save_preprocessing_bundle(
            prepared,
            raw_feature_columns=active_profile["feature_columns"],
            numeric_columns=active_profile["numeric_columns"],
            categorical_columns=active_profile["categorical_columns"],
            output_dir=MODELS_DIR,
        )

        params = {
            "Random Forest": {"n_estimators": payload.rf_estimators},
            "Decision Tree": {"max_depth": payload.dt_max_depth},
            "XGBoost": {"n_estimators": payload.xgb_estimators, "learning_rate": payload.xgb_learning_rate},
        }
        summary = train_and_evaluate_all(
            prepared=prepared,
            model_names=payload.model_names,
            model_params=params,
            calibrate_probabilities=payload.calibrate_probabilities,
            models_dir=MODELS_DIR,
            progress_callback=lambda msg, pct: update_job(
                job_id, progress=round(0.15 + 0.75 * min(max(pct, 0.0), 1.0), 3), message=msg
            ),
        )

        update_job(job_id, progress=0.92, message="Computing global SHAP feature importance...")
        best_raw = load_trained_model("binary", summary["best_binary_model"], raw=True, models_dir=MODELS_DIR)
        shap_sum = compute_global_shap_summary(
            raw_model=best_raw,
            X_sample=prepared.X_test,
            feature_names=prepared.selected_feature_names,
        )
        save_shap_summary(shap_sum, MODELS_DIR)

        log_audit_event(
            action="TRAIN_MODELS",
            resource=",".join(payload.model_names),
            status="SUCCESS",
            user_id=actor["id"],
            username=actor["username"],
            role=actor["role"],
            details=f"Best Binary={summary['best_binary_model']}, Best Multiclass={summary['best_multiclass_model']}",
            db_path=AUTH_DB_PATH,
        )
        update_job(job_id, status="completed", progress=1.0, message="Training & evaluation complete.", result=summary)
    except Exception as exc:
        update_job(job_id, status="failed", error=str(exc))
    finally:
        _TRAIN_LOCK.release()


@router.post("/train")
def start_training_job(
    payload: TrainModelsRequest,
    user: dict = Depends(require_permission("train_models", "train_models")),
):
    invalid = [m for m in payload.model_names if m not in SUPPORTED_MODELS]
    if not payload.model_names or invalid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid model selection: {invalid}. Supported: {SUPPORTED_MODELS}",
        )
    if _TRAIN_LOCK.locked():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A model training job is already in progress.",
        )

    job_id = str(uuid.uuid4())
    job = create_job(job_id, "train_models", user["username"])
    t = threading.Thread(target=_run_training_worker, args=(job_id, payload, user), daemon=True)
    t.start()
    return job


@router.get("/jobs/{job_id}")
def poll_training_job(job_id: str, user: dict = Depends(require_permission("view_model_eval"))):
    job = get_job(job_id)
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Training job not found.")
    return job
