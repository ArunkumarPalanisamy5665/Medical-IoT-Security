"""Simulated SaaS Subscription Management & Atomic SQLite Usage Metering."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

from config.settings import AUTH_DB_PATH
from src.auth_db import get_db_connection, init_auth_db
from src.auth_service import authorize, log_audit_event

PLAN_CATALOG: Dict[str, Dict[str, Any]] = {
    "starter": {
        "name": "Starter",
        "price_label": "$0 / Academic",
        "monthly_flow_limit": 10_000,
        "monthly_replay_limit": 20,
        "monthly_report_limit": 25,
        "description": "Single-analyst academic evaluation & baseline CICIoMT2024 assessment.",
    },
    "pro": {
        "name": "Pro SOC",
        "price_label": "$299 / mo (Simulated)",
        "monthly_flow_limit": 100_000,
        "monthly_replay_limit": 200,
        "monthly_report_limit": 250,
        "description": "Full hospital SOC evaluation with high-volume replay, SHAP XAI, and audit logs.",
    },
    "enterprise": {
        "name": "Enterprise",
        "price_label": "Custom (Simulated)",
        "monthly_flow_limit": -1,  # Unlimited
        "monthly_replay_limit": -1,
        "monthly_report_limit": -1,
        "description": "Unlimited flow analysis, replay streams, and executive PDF compliance reporting.",
    },
}


class QuotaExceededError(Exception):
    """Raised when an operation would exceed the active subscription's monthly quota."""


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _current_period_ym() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m")


def _ensure_defaults(conn: sqlite3.Connection) -> None:
    now = _utcnow_iso()
    sub = conn.execute("SELECT id FROM subscriptions WHERE id = 1").fetchone()
    if sub is None:
        pro = PLAN_CATALOG["pro"]
        conn.execute(
            """
            INSERT INTO subscriptions (
                id, plan_tier, monthly_flow_limit, monthly_replay_limit, monthly_report_limit,
                status, updated_by, updated_at
            ) VALUES (1, 'pro', ?, ?, ?, 'active', 'system', ?)
            """,
            (pro["monthly_flow_limit"], pro["monthly_replay_limit"], pro["monthly_report_limit"], now),
        )
    ym = _current_period_ym()
    usage = conn.execute("SELECT id FROM usage_metrics WHERE period_ym = ?", (ym,)).fetchone()
    if usage is None:
        conn.execute(
            """
            INSERT INTO usage_metrics (period_ym, flows_analyzed, replay_runs, reports_exported, updated_at)
            VALUES (?, 0, 0, 0, ?)
            """,
            (ym, now),
        )


def get_subscription_and_usage(db_path: Path = AUTH_DB_PATH) -> Dict[str, Any]:
    """Return the active simulated subscription plan and current-month actual usage."""
    with get_db_connection(db_path) as conn:
        _ensure_defaults(conn)
        sub = dict(conn.execute("SELECT * FROM subscriptions WHERE id = 1").fetchone())
        ym = _current_period_ym()
        usage = dict(conn.execute("SELECT * FROM usage_metrics WHERE period_ym = ?", (ym,)).fetchone())

    meta = PLAN_CATALOG[sub["plan_tier"]]
    return {
        "disclaimer": "Simulated SaaS Billing — Demonstration Mode",
        "plan_tier": sub["plan_tier"],
        "plan_name": meta["name"],
        "price_label": meta["price_label"],
        "status": sub["status"],
        "updated_by": sub["updated_by"],
        "updated_at": sub["updated_at"],
        "limits": {
            "monthly_flow_limit": sub["monthly_flow_limit"],
            "monthly_replay_limit": sub["monthly_replay_limit"],
            "monthly_report_limit": sub["monthly_report_limit"],
        },
        "usage": {
            "period_ym": usage["period_ym"],
            "flows_analyzed": usage["flows_analyzed"],
            "replay_runs": usage["replay_runs"],
            "reports_exported": usage["reports_exported"],
            "updated_at": usage["updated_at"],
        },
    }


def consume_quota(
    flows: int = 0,
    replays: int = 0,
    reports: int = 0,
    idempotency_key: Optional[str] = None,
    db_path: Path = AUTH_DB_PATH,
) -> Dict[str, Any]:
    """
    Atomically verify and increment monthly usage quotas inside a SQLite IMMEDIATE transaction.
    Prevents duplicate counting when an idempotency_key is supplied.
    """
    init_auth_db(db_path)
    conn = sqlite3.connect(db_path, timeout=10.0, isolation_level=None)
    conn.row_factory = sqlite3.Row
    now = _utcnow_iso()
    ym = _current_period_ym()
    try:
        conn.execute("BEGIN IMMEDIATE")
        _ensure_defaults(conn)

        if idempotency_key:
            seen = conn.execute(
                "SELECT idempotency_key FROM quota_idempotency WHERE idempotency_key = ?",
                (idempotency_key,),
            ).fetchone()
            if seen is not None:
                conn.execute("COMMIT")
                return get_subscription_and_usage(db_path)

        sub = conn.execute("SELECT * FROM subscriptions WHERE id = 1").fetchone()
        usage = conn.execute("SELECT * FROM usage_metrics WHERE period_ym = ?", (ym,)).fetchone()

        new_flows = int(usage["flows_analyzed"]) + max(0, int(flows))
        new_replays = int(usage["replay_runs"]) + max(0, int(replays))
        new_reports = int(usage["reports_exported"]) + max(0, int(reports))

        flow_lim = int(sub["monthly_flow_limit"])
        replay_lim = int(sub["monthly_replay_limit"])
        report_lim = int(sub["monthly_report_limit"])

        if flow_lim >= 0 and flows > 0 and new_flows > flow_lim:
            raise QuotaExceededError(
                f"Monthly flow quota exceeded ({usage['flows_analyzed']:,} / {flow_lim:,}). Upgrade plan in Settings."
            )
        if replay_lim >= 0 and replays > 0 and new_replays > replay_lim:
            raise QuotaExceededError(
                f"Monthly replay quota exceeded ({usage['replay_runs']} / {replay_lim}). Upgrade plan in Settings."
            )
        if report_lim >= 0 and reports > 0 and new_reports > report_lim:
            raise QuotaExceededError(
                f"Monthly report export quota exceeded ({usage['reports_exported']} / {report_lim}). Upgrade plan in Settings."
            )

        conn.execute(
            """
            UPDATE usage_metrics
            SET flows_analyzed = ?, replay_runs = ?, reports_exported = ?, updated_at = ?
            WHERE period_ym = ?
            """,
            (new_flows, new_replays, new_reports, now, ym),
        )
        if idempotency_key:
            conn.execute(
                "INSERT INTO quota_idempotency (idempotency_key, created_at) VALUES (?, ?)",
                (idempotency_key, now),
            )
        conn.execute("COMMIT")
    except Exception:
        try:
            conn.execute("ROLLBACK")
        except sqlite3.Error:
            pass
        raise
    finally:
        conn.close()

    return get_subscription_and_usage(db_path)


def update_subscription_plan(
    actor_token: Optional[str],
    plan_tier: str,
    db_path: Path = AUTH_DB_PATH,
) -> Dict[str, Any]:
    """Admin-only simulated subscription plan switch with audit logging."""
    actor = authorize(actor_token, "manage_users", db_path=db_path, resource="billing_subscription")
    tier = plan_tier.strip().lower()
    if tier not in PLAN_CATALOG:
        raise ValueError("Invalid plan tier. Must be 'starter', 'pro', or 'enterprise'.")

    meta = PLAN_CATALOG[tier]
    now = _utcnow_iso()
    with get_db_connection(db_path) as conn:
        _ensure_defaults(conn)
        conn.execute(
            """
            UPDATE subscriptions
            SET plan_tier = ?, monthly_flow_limit = ?, monthly_replay_limit = ?, monthly_report_limit = ?,
                updated_by = ?, updated_at = ?
            WHERE id = 1
            """,
            (
                tier,
                meta["monthly_flow_limit"],
                meta["monthly_replay_limit"],
                meta["monthly_report_limit"],
                actor["username"],
                now,
            ),
        )

    log_audit_event(
        action="UPDATE_SUBSCRIPTION",
        resource=f"plan:{tier}",
        status="SUCCESS",
        user_id=actor["id"],
        username=actor["username"],
        role=actor["role"],
        details=f"Switched simulated subscription plan to {meta['name']}",
        db_path=db_path,
    )
    return get_subscription_and_usage(db_path)
