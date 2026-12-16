"""Tests for persistent Alerts, Incident Lifecycle, and Idempotent Event Persistence."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

import api.main as api_main
import api.routers.auth as r_auth
import api.routers.incidents as r_inc
import api.routers.replay as r_replay
from src.incident_service import record_alert_from_prediction


@pytest.fixture
def inc_client(tmp_path, monkeypatch):
    test_db = tmp_path / "inc_test.db"
    for mod in [api_main, r_auth, r_inc, r_replay]:
        monkeypatch.setattr(mod, "AUTH_DB_PATH", test_db)
    import api.deps as deps_mod

    monkeypatch.setattr(deps_mod, "AUTH_DB_PATH", test_db)
    return TestClient(api_main.app), test_db


def _csrf(client: TestClient) -> dict:
    return {"X-CSRF-Token": client.cookies.get("iomt_csrf", "")}


def test_alert_persistence_idempotency_and_incident_lifecycle(inc_client):
    client, db_path = inc_client
    client.post(
        "/api/auth/setup-admin",
        json={"username": "socadmin", "full_name": "SOC Admin", "password": "AdminPassword!2026"},
    )

    # Idempotent alert recording (duplicate event_id must not create duplicate rows)
    id1 = record_alert_from_prediction(
        event_id="replay-abc-step-1",
        source="replay",
        predicted_category="DDoS",
        actual_category="DDoS",
        confidence=99.5,
        anomaly_score=0.92,
        risk_score=89.1,
        severity="Critical",
        latency_ms=14.2,
        model_version="XGBoost+XGBoost",
        flow_metadata={"dst_port": 80, "protocol": 6},
        recommendations=["Enable rate limiting"],
        db_path=db_path,
    )
    id2 = record_alert_from_prediction(
        event_id="replay-abc-step-1",
        source="replay",
        predicted_category="DDoS",
        actual_category="DDoS",
        confidence=99.5,
        anomaly_score=0.92,
        risk_score=89.1,
        severity="Critical",
        latency_ms=14.2,
        model_version="XGBoost+XGBoost",
        flow_metadata={"dst_port": 80, "protocol": 6},
        recommendations=["Enable rate limiting"],
        db_path=db_path,
    )
    assert id1 == id2

    alerts_res = client.get("/api/alerts?severity=Critical")
    assert alerts_res.status_code == 200
    assert alerts_res.json()["total"] == 1

    # Create incident from alert
    inc_res = client.post(
        "/api/incidents",
        headers=_csrf(client),
        json={"alert_id": id1, "title": "DDoS Flood Investigation", "note": "Initial triage"},
    )
    assert inc_res.status_code == 200
    inc = inc_res.json()["incident"]
    assert inc["status"] == "Detected"

    # Transition: Detected -> Acknowledged -> Investigating -> Resolved
    for st in ["Acknowledged", "Investigating", "Resolved"]:
        up = client.patch(
            f"/api/incidents/{inc['id']}",
            headers=_csrf(client),
            json={"status": st, "note": f"Moved to {st}"},
        )
        assert up.status_code == 200
        assert up.json()["incident"]["status"] == st

    detail = client.get(f"/api/incidents/{inc['id']}").json()["incident"]
    assert len(detail["history"]) == 4
    assert "administrative investigation status" in detail["disclaimer"]
