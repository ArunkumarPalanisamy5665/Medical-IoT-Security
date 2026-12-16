"""Admin-Only Dataset Management & Leakage-Free Preprocessing Router."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from pydantic import BaseModel, Field

from api.deps import get_session_token, require_permission
from api.state import get_active_dataset, set_active_dataset
from config.settings import AUTH_DB_PATH, DATASETS_RAW_DIR, MAX_IN_MEMORY_ROWS, MODELS_DIR
from src.auth_service import log_audit_event
from src.data_loader import (
    discover_available_datasets,
    load_csv_dataset,
    save_dataset_profile,
)
from src.preprocessing import prepare_ml_datasets, save_preprocessing_bundle

router = APIRouter(prefix="/api", tags=["Datasets & Preprocessing"])

MAX_UPLOAD_BYTES = 50 * 1024 * 1024  # 50 MB


class SelectDatasetRequest(BaseModel):
    filename: str = Field(..., min_length=1, max_length=128)


class PreprocessRequest(BaseModel):
    remove_duplicates: bool = True
    max_features: int = Field(default=40, ge=5, le=79)


@router.get("/datasets")
def list_datasets(user: dict = Depends(require_permission("manage_datasets"))):
    DATASETS_RAW_DIR.mkdir(parents=True, exist_ok=True)
    files = discover_available_datasets(DATASETS_RAW_DIR)
    active_path, active_df, active_profile = get_active_dataset()

    preview_rows = []
    if active_df is not None and not active_df.empty:
        preview_rows = active_df.head(20).fillna("").to_dict(orient="records")

    return {
        "available_datasets": [
            {"name": p.name, "size_mb": round(p.stat().st_size / (1024 * 1024), 2)}
            for p in files
        ],
        "active_dataset": active_path.name if active_path else None,
        "profile": active_profile,
        "preview": preview_rows,
    }


@router.post("/datasets/select")
def select_dataset(
    payload: SelectDatasetRequest,
    user: dict = Depends(require_permission("manage_datasets", "dataset_select")),
):
    safe_name = Path(payload.filename).name
    if safe_name != payload.filename or not safe_name.lower().endswith(".csv"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid CSV filename.")
    target = (DATASETS_RAW_DIR / safe_name).resolve()
    if target.parent != DATASETS_RAW_DIR.resolve() or not target.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset file not found.")

    try:
        df, val = load_csv_dataset(target, max_rows=MAX_IN_MEMORY_ROWS)
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    profile = val.to_dict()
    save_dataset_profile(profile, MODELS_DIR)
    set_active_dataset(target, df, profile)

    log_audit_event(
        action="SELECT_DATASET",
        resource=safe_name,
        status="SUCCESS",
        user_id=user["id"],
        username=user["username"],
        role=user["role"],
        details=f"Loaded {len(df)} rows",
        db_path=AUTH_DB_PATH,
    )
    return {"active_dataset": safe_name, "profile": profile}


@router.post("/datasets/upload")
async def upload_dataset(
    file: UploadFile = File(...),
    user: dict = Depends(require_permission("manage_datasets", "dataset_upload")),
):
    safe_name = Path(file.filename or "").name
    if not safe_name.lower().endswith(".csv"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only .csv files are permitted.")

    content = await file.read()
    if len(content) == 0 or len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV file must be non-empty and under 50 MB.",
        )

    DATASETS_RAW_DIR.mkdir(parents=True, exist_ok=True)
    target = (DATASETS_RAW_DIR / safe_name).resolve()
    if target.parent != DATASETS_RAW_DIR.resolve():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid target path.")

    target.write_bytes(content)
    try:
        df, val = load_csv_dataset(target, max_rows=MAX_IN_MEMORY_ROWS)
    except Exception as exc:
        target.unlink(missing_ok=True)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid dataset schema: {exc}")

    profile = val.to_dict()
    save_dataset_profile(profile, MODELS_DIR)
    set_active_dataset(target, df, profile)

    log_audit_event(
        action="UPLOAD_DATASET",
        resource=safe_name,
        status="SUCCESS",
        user_id=user["id"],
        username=user["username"],
        role=user["role"],
        details=f"Uploaded and validated {len(df)} rows",
        db_path=AUTH_DB_PATH,
    )
    return {"active_dataset": safe_name, "profile": profile}


@router.post("/preprocessing/run")
def run_preprocessing(
    payload: PreprocessRequest,
    user: dict = Depends(require_permission("run_preprocessing", "preprocessing")),
):
    _, active_df, active_profile = get_active_dataset()
    if active_df is None or active_profile is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No active dataset loaded.")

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

    log_audit_event(
        action="RUN_PREPROCESSING",
        resource=active_profile.get("dataset_name", "dataset"),
        status="SUCCESS",
        user_id=user["id"],
        username=user["username"],
        role=user["role"],
        details=f"Selected {len(prepared.selected_feature_names)} features",
        db_path=AUTH_DB_PATH,
    )
    return {
        "summary": prepared.summary.to_dict(),
        "feature_selection": prepared.feature_selection_report.to_dict(),
    }
