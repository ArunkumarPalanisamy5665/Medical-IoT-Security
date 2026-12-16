"""FastAPI Integration, Security, RBAC, Quota & ML Parity Tests (Phase 1)."""

from __future__ import annotations

import pandas as pd
import pytest
from fastapi.testclient import TestClient

import api.main as api_main
import api.routers.auth as r_auth
import api.routers.dashboard as r_dash
import api.routers.datasets as r_ds
import api.routers.models as r_models
import api.routers.predict as r_pred
import api.routers.replay as r_replay
import api.routers.xai_reports_users as r_xru
from src.report_generator import sanitize_csv_dataframe


@pytest.fixture
def api_client(tmp_path, monkeypatch):
    test_db = tmp_path / "api_test.db"
    for mod in [api_main, r_auth, r_dash, r_ds, r_models, r_pred, r_replay, r_xru]:
        monkeypatch.setattr(mod, "AUTH_DB_PATH", test_db)
    import api.deps as deps_mod

    monkeypatch.setattr(deps_mod, "AUTH_DB_PATH", test_db)
    return TestClient(api_main.app)


def _csrf_headers(client: TestClient) -> dict:
    csrf = client.cookies.get("iomt_csrf", "")
    return {"X-CSRF-Token": csrf}


def test_health_and_public_billing_plans(api_client):
    r = api_client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

    p = api_client.get("/api/billing/plans")
    assert p.status_code == 200
    assert "Simulated SaaS Billing" in p.json()["disclaimer"]
    assert len(p.json()["plans"]) == 3


def test_auth_csrf_rbac_and_quota_enforcement(api_client):
    # Unauthenticated access blocked
    assert api_client.get("/api/dashboard/overview").status_code == 401

    # Setup initial Admin
    st_res = api_client.get("/api/auth/status")
    assert st_res.json()["needs_initial_admin"] is True

    setup = api_client.post(
        "/api/auth/setup-admin",
        json={"username": "socadmin", "full_name": "SOC Admin", "password": "AdminPassword!2026"},
    )
    assert setup.status_code == 200
    assert "iomt_session" in api_client.cookies
    assert "iomt_csrf" in api_client.cookies

    # CSRF check: POST without X-CSRF-Token must fail with 403
    no_csrf = api_client.post(
        "/api/users",
        json={"username": "analyst1", "full_name": "Analyst 1", "role": "analyst", "password": "AnalystPassword!1"},
    )
    assert no_csrf.status_code == 403

    # Create Analyst with valid CSRF header
    ok_create = api_client.post(
        "/api/users",
        headers=_csrf_headers(api_client),
        json={"username": "analyst1", "full_name": "Analyst 1", "role": "analyst", "password": "AnalystPassword!1"},
    )
    assert ok_create.status_code == 200

    # Switch Admin to Starter plan (10,000 flow limit)
    plan_res = api_client.post(
        "/api/billing/plan",
        headers=_csrf_headers(api_client),
        json={"plan_tier": "starter"},
    )
    assert plan_res.status_code == 200
    assert plan_res.json()["plan_tier"] == "starter"

    # Logout Admin and sign in as Analyst
    assert api_client.post("/api/auth/logout", headers=_csrf_headers(api_client)).status_code == 200
    assert api_client.get("/api/auth/me").status_code == 401

    login_analyst = api_client.post(
        "/api/auth/login",
        json={"username": "analyst1", "password": "AnalystPassword!1"},
    )
    assert login_analyst.status_code == 200
    assert login_analyst.json()["user"]["role"] == "analyst"

    # Analyst allowed operational endpoints
    assert api_client.get("/api/dashboard/overview").status_code == 200
    assert api_client.get("/api/models/evaluation").status_code == 200

    # Analyst blocked from Admin endpoints (server-side RBAC)
    assert api_client.get("/api/users").status_code == 403
    assert api_client.get("/api/audit-logs").status_code == 403
    assert api_client.get("/api/datasets").status_code == 403
    assert api_client.post("/api/preprocessing/run", headers=_csrf_headers(api_client), json={}).status_code == 403
    assert api_client.post("/api/models/train", headers=_csrf_headers(api_client), json={}).status_code == 403
    assert api_client.post("/api/billing/plan", headers=_csrf_headers(api_client), json={"plan_tier": "pro"}).status_code == 403

    # Demo prediction + idempotency key deduplication
    demo_1 = api_client.post(
        "/api/predict/demo",
        headers=_csrf_headers(api_client),
        json={"sample_size": 50, "idempotency_key": "idem-demo-1"},
    )
    assert demo_1.status_code == 200
    used_1 = demo_1.json()["billing"]["usage"]["flows_analyzed"]
    assert used_1 == 50

    demo_2 = api_client.post(
        "/api/predict/demo",
        headers=_csrf_headers(api_client),
        json={"sample_size": 50, "idempotency_key": "idem-demo-1"},
    )
    assert demo_2.status_code == 200
    assert demo_2.json()["billing"]["usage"]["flows_analyzed"] == 50  # Not double-counted!

    # Replay start + control
    r_start = api_client.post(
        "/api/replay/start",
        headers=_csrf_headers(api_client),
        json={"scenario": "Mixed Held-Out Stream", "max_records": 10, "interval_sec": 0.2, "batch_size": 2},
    )
    assert r_start.status_code == 200
    assert r_start.json()["state"]["status"] == "running"

    r_pause = api_client.post(
        "/api/replay/control",
        headers=_csrf_headers(api_client),
        json={"action": "pause"},
    )
    assert r_pause.status_code == 200
    assert r_pause.json()["state"]["status"] == "paused"


def test_csv_formula_injection_sanitization():
    df = pd.DataFrame([{"col": "=CMD|'/C calc'!A0", "safe": "Normal"}, {"col": "+1+1", "safe": "@SUM(1,1)"}])
    safe = sanitize_csv_dataframe(df)
    assert safe.iloc[0]["col"].startswith("'")
    assert safe.iloc[1]["col"].startswith("'")
    assert safe.iloc[1]["safe"].startswith("'")
    assert safe.iloc[0]["safe"] == "Normal"
