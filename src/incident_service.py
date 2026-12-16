"""Persistent Threat Alerts & Incident Lifecycle Service (SQLite + Server-Side RBAC)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from config.settings import AUTH_DB_PATH
from src.auth_db import get_db_connection
from src.auth_service import authorize, log_audit_event

INCIDENT_STATUSES = ["Detected", "Acknowledged", "Investigating", "Resolved"]
INCIDENT_DISCLAIMER = (
    "Incident resolution represents an administrative investigation status, "
    "not confirmation that a physical network attack has been blocked."
)


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def record_alert_from_prediction(
    event_id: str,
    source: str,
    predicted_category: str,
    confidence: float,
    anomaly_score: float,
    risk_score: float,
    severity: str,
    latency_ms: float,
    model_version: str,
    flow_metadata: Dict[str, Any],
    recommendations: List[str],
    actual_category: Optional[str] = None,
    db_path: Path = AUTH_DB_PATH,
) -> Optional[int]:
    """Persist a malicious detection alert idempotently by event_id."""
    now = _utcnow_iso()
    with get_db_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT OR IGNORE INTO alerts (
                event_id, created_at, source, predicted_category, actual_category,
                confidence, anomaly_score, risk_score, severity, latency_ms,
                model_version, flow_metadata_json, recommendations_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                event_id,
                now,
                source,
                predicted_category,
                actual_category,
                float(confidence),
                float(anomaly_score),
                float(risk_score),
                severity,
                float(latency_ms),
                model_version,
                json.dumps(flow_metadata),
                json.dumps(recommendations),
            ),
        )
        if cur.rowcount == 0:
            row = conn.execute("SELECT id FROM alerts WHERE event_id = ?", (event_id,)).fetchone()
            return int(row["id"]) if row else None
        return int(cur.lastrowid)


def _hydrate_alert(row: Any) -> Dict[str, Any]:
    d = dict(row)
    d["flow_metadata"] = json.loads(d.pop("flow_metadata_json", "{}") or "{}")
    d["recommendations"] = json.loads(d.pop("recommendations_json", "[]") or "[]")
    return d


def list_alerts(
    severity: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    db_path: Path = AUTH_DB_PATH,
) -> Dict[str, Any]:
    clauses = []
    params: List[Any] = []
    if severity and severity.lower() != "all":
        clauses.append("LOWER(severity) = LOWER(?)")
        params.append(severity)
    if search and search.strip():
        q = f"%{search.strip()}%"
        clauses.append("(event_id LIKE ? OR predicted_category LIKE ? OR source LIKE ?)")
        params.extend([q, q, q])

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with get_db_connection(db_path) as conn:
        total = int(
            conn.execute(f"SELECT COUNT(*) AS cnt FROM alerts {where_sql}", params).fetchone()["cnt"]
        )
        rows = conn.execute(
            f"SELECT * FROM alerts {where_sql} ORDER BY id DESC LIMIT ? OFFSET ?",
            params + [int(limit), int(offset)],
        ).fetchall()
    return {"total": total, "alerts": [_hydrate_alert(r) for r in rows]}


def get_alert_detail(alert_id: int, db_path: Path = AUTH_DB_PATH) -> Optional[Dict[str, Any]]:
    with get_db_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM alerts WHERE id = ?", (int(alert_id),)).fetchone()
        return _hydrate_alert(row) if row else None


def create_incident_from_alert(
    actor_token: Optional[str],
    alert_id: Optional[int],
    title: str,
    assigned_to: Optional[str] = None,
    note: str = "",
    shap_evidence: Optional[List[Dict[str, Any]]] = None,
    db_path: Path = AUTH_DB_PATH,
) -> Dict[str, Any]:
    actor = authorize(actor_token, "run_prediction", db_path=db_path, resource="create_incident")
    now = _utcnow_iso()

    severity = "High"
    recs: List[str] = []
    if alert_id is not None:
        alert = get_alert_detail(alert_id, db_path=db_path)
        if alert is None:
            raise ValueError("Referenced alert not found.")
        severity = alert["severity"]
        recs = alert["recommendations"]

    clean_title = title.strip() or f"IoMT Security Incident #{alert_id or 'Manual'}"
    with get_db_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO incidents (
                alert_id, title, severity, status, assigned_to, notes,
                shap_evidence_json, recommendations_json, created_by, created_at, updated_at
            ) VALUES (?, ?, ?, 'Detected', ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                alert_id,
                clean_title,
                severity,
                (assigned_to or "").strip() or actor["username"],
                note.strip(),
                json.dumps(shap_evidence or []),
                json.dumps(recs),
                actor["username"],
                now,
                now,
            ),
        )
        inc_id = int(cur.lastrowid)
        conn.execute(
            """
            INSERT INTO incident_history (incident_id, changed_by, from_status, to_status, note, changed_at)
            VALUES (?, ?, NULL, 'Detected', ?, ?)
            """,
            (inc_id, actor["username"], note.strip() or "Incident created from threat alert.", now),
        )

    log_audit_event(
        action="CREATE_INCIDENT",
        resource=f"incident:{inc_id}",
        status="SUCCESS",
        user_id=actor["id"],
        username=actor["username"],
        role=actor["role"],
        details=f"Title='{clean_title}', alert_id={alert_id}",
        db_path=db_path,
    )
    return get_incident_detail(inc_id, db_path=db_path) or {}


def _hydrate_incident(row: Any) -> Dict[str, Any]:
    d = dict(row)
    d["shap_evidence"] = json.loads(d.pop("shap_evidence_json", "[]") or "[]")
    d["recommendations"] = json.loads(d.pop("recommendations_json", "[]") or "[]")
    d["disclaimer"] = INCIDENT_DISCLAIMER
    return d


def list_incidents(
    status_filter: Optional[str] = None,
    severity: Optional[str] = None,
    db_path: Path = AUTH_DB_PATH,
) -> List[Dict[str, Any]]:
    clauses = []
    params: List[Any] = []
    if status_filter and status_filter.lower() != "all":
        clauses.append("status = ?")
        params.append(status_filter)
    if severity and severity.lower() != "all":
        clauses.append("LOWER(severity) = LOWER(?)")
        params.append(severity)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with get_db_connection(db_path) as conn:
        rows = conn.execute(
            f"SELECT * FROM incidents {where_sql} ORDER BY id DESC",
            params,
        ).fetchall()
        return [_hydrate_incident(r) for r in rows]


def get_incident_detail(incident_id: int, db_path: Path = AUTH_DB_PATH) -> Optional[Dict[str, Any]]:
    with get_db_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM incidents WHERE id = ?", (int(incident_id),)).fetchone()
        if row is None:
            return None
        inc = _hydrate_incident(row)
        hist_rows = conn.execute(
            "SELECT * FROM incident_history WHERE incident_id = ? ORDER BY id ASC",
            (int(incident_id),),
        ).fetchall()
        inc["history"] = [dict(h) for h in hist_rows]
        if inc.get("alert_id"):
            inc["alert"] = get_alert_detail(int(inc["alert_id"]), db_path=db_path)
        return inc


def update_incident(
    actor_token: Optional[str],
    incident_id: int,
    new_status: Optional[str] = None,
    assigned_to: Optional[str] = None,
    note: Optional[str] = None,
    db_path: Path = AUTH_DB_PATH,
) -> Dict[str, Any]:
    actor = authorize(actor_token, "run_prediction", db_path=db_path, resource=f"incident:{incident_id}")
    now = _utcnow_iso()

    with get_db_connection(db_path) as conn:
        cur_row = conn.execute("SELECT * FROM incidents WHERE id = ?", (int(incident_id),)).fetchone()
        if cur_row is None:
            raise ValueError("Incident not found.")

        old_status = cur_row["status"]
        target_status = new_status if new_status is not None else old_status
        if target_status not in INCIDENT_STATUSES:
            raise ValueError(f"Status must be one of {INCIDENT_STATUSES}.")

        target_assignee = (
            assigned_to.strip() if assigned_to is not None and assigned_to.strip() else cur_row["assigned_to"]
        )
        target_notes = note.strip() if note is not None else cur_row["notes"]

        conn.execute(
            """
            UPDATE incidents
            SET status = ?, assigned_to = ?, notes = ?, updated_at = ?
            WHERE id = ?
            """,
            (target_status, target_assignee, target_notes, now, int(incident_id)),
        )
        conn.execute(
            """
            INSERT INTO incident_history (incident_id, changed_by, from_status, to_status, note, changed_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                int(incident_id),
                actor["username"],
                old_status,
                target_status,
                (note or "").strip() or f"Updated status to {target_status}",
                now,
            ),
        )

    log_audit_event(
        action="UPDATE_INCIDENT",
        resource=f"incident:{incident_id}",
        status="SUCCESS",
        user_id=actor["id"],
        username=actor["username"],
        role=actor["role"],
        details=f"{old_status} -> {target_status}, assigned_to={target_assignee}",
        db_path=db_path,
    )
    return get_incident_detail(incident_id, db_path=db_path) or {}
