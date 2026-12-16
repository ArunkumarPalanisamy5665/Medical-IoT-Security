"""SQLite persistence layer for users, sessions, and security audit logs."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from config.settings import AUTH_DB_PATH

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    full_name TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('admin', 'analyst')),
    password_hash TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1,
    failed_attempts INTEGER NOT NULL DEFAULT 0,
    locked_until TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    session_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    token_hash TEXT UNIQUE NOT NULL,
    expires_at TEXT NOT NULL,
    revoked INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    user_id INTEGER,
    username TEXT,
    role TEXT,
    action TEXT NOT NULL,
    resource TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('SUCCESS', 'DENIED', 'FAILED')),
    details TEXT
);

CREATE INDEX IF NOT EXISTS idx_sessions_token_hash ON sessions(token_hash);
CREATE INDEX IF NOT EXISTS idx_audit_timestamp ON audit_logs(timestamp DESC);

CREATE TABLE IF NOT EXISTS subscriptions (
    id INTEGER PRIMARY KEY CHECK(id = 1),
    plan_tier TEXT NOT NULL CHECK(plan_tier IN ('starter', 'pro', 'enterprise')),
    monthly_flow_limit INTEGER NOT NULL,
    monthly_replay_limit INTEGER NOT NULL,
    monthly_report_limit INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'active',
    updated_by TEXT NOT NULL DEFAULT 'system',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS usage_metrics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    period_ym TEXT UNIQUE NOT NULL,
    flows_analyzed INTEGER NOT NULL DEFAULT 0,
    replay_runs INTEGER NOT NULL DEFAULT 0,
    reports_exported INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS quota_idempotency (
    idempotency_key TEXT PRIMARY KEY,
    created_at TEXT NOT NULL
);
"""


def init_auth_db(db_path: Path = AUTH_DB_PATH) -> Path:
    """Create parent directory and initialize SQLite tables if missing."""
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path, timeout=10.0) as conn:
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.executescript(SCHEMA_SQL)
        conn.commit()
    return db_path


@contextmanager
def get_db_connection(db_path: Path = AUTH_DB_PATH) -> Iterator[sqlite3.Connection]:
    """Yield a parameterized-query-ready SQLite connection with Row factory."""
    init_auth_db(db_path)
    conn = sqlite3.connect(db_path, timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
