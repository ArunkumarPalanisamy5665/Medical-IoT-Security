"""Persistent Threat Alerts & Incident Lifecycle FastAPI Router."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field

from api.deps import get_session_token, require_permission
from config.settings import AUTH_DB_PATH
from src.incident_service import (
    INCIDENT_STATUSES,
    create_incident_from_alert,
    get_alert_detail,
    get_incident_detail,
    list_alerts,
    list_incidents,
    update_incident,
)

router = APIRouter(prefix="/api", tags=["Alerts & Incidents"])


class CreateIncidentRequest(BaseModel):
    alert_id: Optional[int] = None
    title: str = Field(..., min_length=3, max_length=160)
    assigned_to: Optional[str] = None
    note: str = ""
    shap_evidence: Optional[List[Dict[str, Any]]] = None


class UpdateIncidentRequest(BaseModel):
    status: Optional[str] = None
    assigned_to: Optional[str] = None
    note: Optional[str] = None


@router.get("/alerts")
def api_list_alerts(
    severity: str = "All",
    search: str = "",
    limit: int = 50,
    offset: int = 0,
    user: dict = Depends(require_permission("view_dashboard")),
):
    return list_alerts(
        severity=severity,
        search=search,
        limit=min(max(1, limit), 200),
        offset=max(0, offset),
        db_path=AUTH_DB_PATH,
    )


@router.get("/alerts/{alert_id}")
def api_get_alert(alert_id: int, user: dict = Depends(require_permission("view_dashboard"))):
    alert = get_alert_detail(alert_id, db_path=AUTH_DB_PATH)
    if alert is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found.")
    return {"alert": alert}


@router.get("/incidents")
def api_list_incidents(
    status_filter: str = "All",
    severity: str = "All",
    user: dict = Depends(require_permission("view_dashboard")),
):
    return {
        "statuses": INCIDENT_STATUSES,
        "incidents": list_incidents(status_filter=status_filter, severity=severity, db_path=AUTH_DB_PATH),
    }


@router.post("/incidents")
def api_create_incident(
    payload: CreateIncidentRequest,
    request: Request,
    user: dict = Depends(require_permission("run_prediction", "create_incident")),
):
    token = get_session_token(request)
    try:
        inc = create_incident_from_alert(
            token,
            alert_id=payload.alert_id,
            title=payload.title,
            assigned_to=payload.assigned_to,
            note=payload.note,
            shap_evidence=payload.shap_evidence,
            db_path=AUTH_DB_PATH,
        )
        return {"incident": inc}
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.get("/incidents/{incident_id}")
def api_get_incident(incident_id: int, user: dict = Depends(require_permission("view_dashboard"))):
    inc = get_incident_detail(incident_id, db_path=AUTH_DB_PATH)
    if inc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")
    return {"incident": inc}


@router.patch("/incidents/{incident_id}")
def api_update_incident(
    incident_id: int,
    payload: UpdateIncidentRequest,
    request: Request,
    user: dict = Depends(require_permission("run_prediction", "update_incident")),
):
    token = get_session_token(request)
    try:
        inc = update_incident(
            token,
            incident_id=incident_id,
            new_status=payload.status,
            assigned_to=payload.assigned_to,
            note=payload.note,
            db_path=AUTH_DB_PATH,
        )
        return {"incident": inc}
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
