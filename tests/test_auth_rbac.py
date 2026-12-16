"""Tests for src/auth_db.py and src/auth_service.py (Phase 3 — P2 Auth & RBAC)."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone

import pytest

from src.auth_service import (
    MAX_FAILED_ATTEMPTS,
    admin_reset_password,
    authenticate_user,
    authorize,
    bootstrap_initial_admin,
    create_user,
    get_audit_logs,
    list_users,
    logout_session,
    needs_initial_admin,
    update_user_account,
    validate_session,
)


def test_initial_admin_bootstrap_and_argon2_hash(tmp_path):
    db = tmp_path / "auth_test.db"
    assert needs_initial_admin(db) is True

    admin = bootstrap_initial_admin("sysadmin", "System Admin", "StrongPass!123", db_path=db)
    assert admin["role"] == "admin"
    assert needs_initial_admin(db) is False

    with pytest.raises(PermissionError):
        bootstrap_initial_admin("other", "Other", "StrongPass!123", db_path=db)

    # Verify password is Argon2id hashed and not stored in plaintext
    with sqlite3.connect(db) as conn:
        row = conn.execute("SELECT password_hash FROM users WHERE username = 'sysadmin'").fetchone()
        assert row[0].startswith("$argon2id$")
        assert "StrongPass!123" not in row[0]


def test_login_lockout_and_sql_injection_protection(tmp_path):
    db = tmp_path / "auth_lockout.db"
    bootstrap_initial_admin("admin1", "Admin One", "ValidPass!99", db_path=db)

    # SQL injection attempt must fail cleanly
    with pytest.raises(PermissionError):
        authenticate_user("admin1' OR '1'='1", "anything", db_path=db)

    for _ in range(MAX_FAILED_ATTEMPTS - 1):
        with pytest.raises(PermissionError):
            authenticate_user("admin1", "wrong_pass", db_path=db)

    with pytest.raises(PermissionError, match="locked"):
        authenticate_user("admin1", "wrong_pass", db_path=db)

    # Even valid password is blocked while locked
    with pytest.raises(PermissionError, match="locked"):
        authenticate_user("admin1", "ValidPass!99", db_path=db)


def test_rbac_permissions_user_lifecycle_and_last_admin_guard(tmp_path):
    db = tmp_path / "auth_rbac.db"
    bootstrap_initial_admin("rootadmin", "Root Admin", "AdminPass!123", db_path=db)
    admin_token, _ = authenticate_user("rootadmin", "AdminPass!123", db_path=db)

    # Create Security Analyst
    analyst = create_user(admin_token, "analyst1", "SOC Analyst", "analyst", "AnalystPass!1", db_path=db)
    analyst_token, _ = authenticate_user("analyst1", "AnalystPass!1", db_path=db)

    # Analyst allowed operational views
    for perm in ["view_dashboard", "view_model_eval", "run_prediction", "run_replay", "view_xai", "export_reports"]:
        user = authorize(analyst_token, perm, db_path=db)
        assert user["username"] == "analyst1"

    # Analyst denied privileged operations server-side
    for perm in ["manage_datasets", "run_preprocessing", "train_models", "manage_users", "view_audit_logs"]:
        with pytest.raises(PermissionError):
            authorize(analyst_token, perm, db_path=db, resource=f"test_{perm}")

    # Last active admin cannot be deactivated or demoted
    users = list_users(admin_token, db_path=db)
    root_id = next(u["id"] for u in users if u["username"] == "rootadmin")
    with pytest.raises(ValueError, match="last active Admin"):
        update_user_account(admin_token, root_id, is_active=False, db_path=db)
    with pytest.raises(ValueError, match="last active Admin"):
        update_user_account(admin_token, root_id, role="analyst", db_path=db)

    # Deactivating analyst revokes their active session
    update_user_account(admin_token, analyst["id"], is_active=False, db_path=db)
    assert validate_session(analyst_token, db_path=db) is None

    # Reactivate + reset password revokes prior sessions
    update_user_account(admin_token, analyst["id"], is_active=True, db_path=db)
    t_old, _ = authenticate_user("analyst1", "AnalystPass!1", db_path=db)
    admin_reset_password(admin_token, analyst["id"], "NewAnalyst!99", db_path=db)
    assert validate_session(t_old, db_path=db) is None
    t_new, _ = authenticate_user("analyst1", "NewAnalyst!99", db_path=db)
    assert validate_session(t_new, db_path=db) is not None

    # Audit logs recorded DENIED and SUCCESS events
    logs = get_audit_logs(admin_token, db_path=db)
    statuses = {entry["status"] for entry in logs}
    assert {"SUCCESS", "DENIED"}.issubset(statuses)


def test_session_expiration_and_logout(tmp_path):
    db = tmp_path / "auth_exp.db"
    bootstrap_initial_admin("admin_exp", "Admin Exp", "AdminExp!123", db_path=db)
    token, _ = authenticate_user("admin_exp", "AdminExp!123", db_path=db)
    assert validate_session(token, db_path=db) is not None

    # Force session expiration in DB
    past = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    with sqlite3.connect(db) as conn:
        conn.execute("UPDATE sessions SET expires_at = ?", (past,))
        conn.commit()
    assert validate_session(token, db_path=db) is None

    # Fresh login & logout
    token2, _ = authenticate_user("admin_exp", "AdminExp!123", db_path=db)
    assert validate_session(token2, db_path=db) is not None
    logout_session(token2, db_path=db)
    assert validate_session(token2, db_path=db) is None
