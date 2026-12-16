"""Authentication, Argon2id password hashing, session management, RBAC, and audit logging."""

from __future__ import annotations

import hashlib
import os
import re
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from config.settings import AUTH_DB_PATH
from src.auth_db import get_db_connection, init_auth_db

_PH = PasswordHasher()
_USERNAME_RE = re.compile(r"^[a-zA-Z0-9_.-]{3,32}$")

MAX_FAILED_ATTEMPTS = 5
LOCKOUT_MINUTES = 15
DEFAULT_SESSION_TTL_HOURS = 8
MIN_PASSWORD_LENGTH = 8

ROLE_PERMISSIONS: Dict[str, set[str]] = {
    "admin": {
        "view_dashboard",
        "view_model_eval",
        "run_prediction",
        "run_replay",
        "view_xai",
        "export_reports",
        "manage_datasets",
        "run_preprocessing",
        "train_models",
        "manage_users",
        "view_audit_logs",
    },
    "analyst": {
        "view_dashboard",
        "view_model_eval",
        "run_prediction",
        "run_replay",
        "view_xai",
        "export_reports",
    },
}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime) -> str:
    return dt.isoformat()


def _parse_iso(val: Optional[str]) -> Optional[datetime]:
    if not val:
        return None
    dt = datetime.fromisoformat(val)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def _hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def _validate_username(username: str) -> str:
    clean = username.strip()
    if not _USERNAME_RE.match(clean):
        raise ValueError(
            "Username must be 3-32 characters using letters, numbers, '.', '_', or '-'."
        )
    return clean


def _validate_password(password: str) -> None:
    if not password or len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters long.")


def _validate_role(role: str) -> str:
    clean = role.strip().lower()
    if clean not in ROLE_PERMISSIONS:
        raise ValueError("Role must be 'admin' or 'analyst'.")
    return clean


def log_audit_event(
    action: str,
    resource: str,
    status: str,
    user_id: Optional[int] = None,
    username: Optional[str] = None,
    role: Optional[str] = None,
    details: str = "",
    db_path: Path = AUTH_DB_PATH,
) -> None:
    """Append a security/activity event to the audit_logs table."""
    with get_db_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO audit_logs (timestamp, user_id, username, role, action, resource, status, details)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (_iso(_utcnow()), user_id, username, role, action, resource, status, details),
        )


def needs_initial_admin(db_path: Path = AUTH_DB_PATH) -> bool:
    """Return True when no user accounts exist yet (first-run setup required)."""
    init_auth_db(db_path)
    with get_db_connection(db_path) as conn:
        row = conn.execute("SELECT COUNT(*) AS cnt FROM users").fetchone()
        return int(row["cnt"]) == 0


def bootstrap_initial_admin(
    username: str,
    full_name: str,
    password: str,
    db_path: Path = AUTH_DB_PATH,
) -> Dict[str, Any]:
    """Create the very first Admin account when the users table is empty."""
    if not needs_initial_admin(db_path):
        raise PermissionError("Initial Admin already exists. Use an Admin session to create users.")
    clean_user = _validate_username(username)
    _validate_password(password)
    clean_name = full_name.strip() or clean_user
    pw_hash = _PH.hash(password)
    now = _iso(_utcnow())

    with get_db_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO users (username, full_name, role, password_hash, is_active, created_at, updated_at)
            VALUES (?, ?, 'admin', ?, 1, ?, ?)
            """,
            (clean_user, clean_name, pw_hash, now, now),
        )
        uid = cur.lastrowid

    log_audit_event(
        action="INITIAL_ADMIN_SETUP",
        resource="users",
        status="SUCCESS",
        user_id=uid,
        username=clean_user,
        role="admin",
        details="Initial administrator account created.",
        db_path=db_path,
    )
    return {"id": uid, "username": clean_user, "full_name": clean_name, "role": "admin", "is_active": True}


def try_env_admin_bootstrap(db_path: Path = AUTH_DB_PATH) -> bool:
    """Optionally bootstrap initial Admin from IOMT_ADMIN_USER / IOMT_ADMIN_PASSWORD env vars."""
    if not needs_initial_admin(db_path):
        return False
    env_user = os.environ.get("IOMT_ADMIN_USER", "").strip()
    env_pass = os.environ.get("IOMT_ADMIN_PASSWORD", "")
    if env_user and len(env_pass) >= MIN_PASSWORD_LENGTH:
        bootstrap_initial_admin(env_user, "System Administrator", env_pass, db_path=db_path)
        return True
    return False


def authenticate_user(
    username: str,
    password: str,
    db_path: Path = AUTH_DB_PATH,
    session_ttl_hours: int = DEFAULT_SESSION_TTL_HOURS,
) -> Tuple[str, Dict[str, Any]]:
    """
    Verify credentials with Argon2id, enforce lockout & active status,
    issue a cryptographic session token, and write an audit log entry.
    """
    clean_user = username.strip()
    now = _utcnow()

    with get_db_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM users WHERE username = ?", (clean_user,)).fetchone()
        if row is None:
            conn.execute(
                """
                INSERT INTO audit_logs (timestamp, user_id, username, role, action, resource, status, details)
                VALUES (?, NULL, ?, NULL, 'LOGIN', 'auth', 'FAILED', 'Unknown username')
                """,
                (_iso(now), clean_user),
            )
            conn.commit()
            raise PermissionError("Invalid username or password.")

        if int(row["is_active"]) != 1:
            conn.execute(
                """
                INSERT INTO audit_logs (timestamp, user_id, username, role, action, resource, status, details)
                VALUES (?, ?, ?, ?, 'LOGIN', 'auth', 'DENIED', 'Account deactivated')
                """,
                (_iso(now), row["id"], row["username"], row["role"]),
            )
            conn.commit()
            raise PermissionError("Account is deactivated. Contact an administrator.")

        locked_until = _parse_iso(row["locked_until"])
        if locked_until and locked_until > now:
            conn.execute(
                """
                INSERT INTO audit_logs (timestamp, user_id, username, role, action, resource, status, details)
                VALUES (?, ?, ?, ?, 'LOGIN', 'auth', 'DENIED', 'Account temporarily locked')
                """,
                (_iso(now), row["id"], row["username"], row["role"]),
            )
            conn.commit()
            raise PermissionError("Account temporarily locked due to repeated failed attempts. Try again later.")

        try:
            _PH.verify(row["password_hash"], password)
        except VerifyMismatchError:
            attempts = int(row["failed_attempts"]) + 1
            lock_str = _iso(now + timedelta(minutes=LOCKOUT_MINUTES)) if attempts >= MAX_FAILED_ATTEMPTS else None
            conn.execute(
                "UPDATE users SET failed_attempts = ?, locked_until = ?, updated_at = ? WHERE id = ?",
                (attempts, lock_str, _iso(now), row["id"]),
            )
            conn.execute(
                """
                INSERT INTO audit_logs (timestamp, user_id, username, role, action, resource, status, details)
                VALUES (?, ?, ?, ?, 'LOGIN', 'auth', 'FAILED', ?)
                """,
                (_iso(now), row["id"], row["username"], row["role"], f"Invalid password (attempt {attempts})"),
            )
            conn.commit()
            if lock_str:
                raise PermissionError(
                    f"Account locked for {LOCKOUT_MINUTES} minutes after {MAX_FAILED_ATTEMPTS} failed attempts."
                )
            raise PermissionError("Invalid username or password.")

        # Successful login
        raw_token = secrets.token_urlsafe(32)
        token_hash = _hash_token(raw_token)
        expires_at = _iso(now + timedelta(hours=session_ttl_hours))

        conn.execute(
            "UPDATE users SET failed_attempts = 0, locked_until = NULL, updated_at = ? WHERE id = ?",
            (_iso(now), row["id"]),
        )
        conn.execute(
            """
            INSERT INTO sessions (user_id, token_hash, expires_at, revoked, created_at)
            VALUES (?, ?, ?, 0, ?)
            """,
            (row["id"], token_hash, expires_at, _iso(now)),
        )
        conn.execute(
            """
            INSERT INTO audit_logs (timestamp, user_id, username, role, action, resource, status, details)
            VALUES (?, ?, ?, ?, 'LOGIN', 'auth', 'SUCCESS', 'Session issued')
            """,
            (_iso(now), row["id"], row["username"], row["role"]),
        )

        user_info = {
            "id": int(row["id"]),
            "username": row["username"],
            "full_name": row["full_name"],
            "role": row["role"],
            "is_active": True,
        }
        return raw_token, user_info


def validate_session(raw_token: Optional[str], db_path: Path = AUTH_DB_PATH) -> Optional[Dict[str, Any]]:
    """Validate a raw session token against expiration, revocation, and user active status."""
    if not raw_token:
        return None
    token_hash = _hash_token(raw_token)
    now = _utcnow()
    with get_db_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT s.session_id, s.expires_at, s.revoked, u.id AS user_id, u.username, u.full_name, u.role, u.is_active
            FROM sessions s
            JOIN users u ON s.user_id = u.id
            WHERE s.token_hash = ?
            """,
            (token_hash,),
        ).fetchone()
        if row is None:
            return None
        if int(row["revoked"]) != 0 or int(row["is_active"]) != 1:
            return None
        expires_at = _parse_iso(row["expires_at"])
        if expires_at is None or expires_at <= now:
            return None
        return {
            "id": int(row["user_id"]),
            "username": row["username"],
            "full_name": row["full_name"],
            "role": row["role"],
            "is_active": True,
            "expires_at": row["expires_at"],
        }


def logout_session(raw_token: Optional[str], db_path: Path = AUTH_DB_PATH) -> None:
    """Revoke an active session token and record logout in audit_logs."""
    if not raw_token:
        return
    user = validate_session(raw_token, db_path=db_path)
    token_hash = _hash_token(raw_token)
    with get_db_connection(db_path) as conn:
        conn.execute("UPDATE sessions SET revoked = 1 WHERE token_hash = ?", (token_hash,))
    if user:
        log_audit_event(
            action="LOGOUT",
            resource="auth",
            status="SUCCESS",
            user_id=user["id"],
            username=user["username"],
            role=user["role"],
            details="User logged out",
            db_path=db_path,
        )


def has_permission(role: str, permission: str) -> bool:
    return permission in ROLE_PERMISSIONS.get(role, set())


def authorize(
    raw_token: Optional[str],
    permission: str,
    db_path: Path = AUTH_DB_PATH,
    resource: str = "",
) -> Dict[str, Any]:
    """
    Server-side RBAC enforcement. Validates session and checks role permissions.
    Logs DENIED and raises PermissionError on failure.
    """
    user = validate_session(raw_token, db_path=db_path)
    if user is None:
        log_audit_event(
            action=f"ACCESS_{permission.upper()}",
            resource=resource or permission,
            status="DENIED",
            details="Missing or expired session",
            db_path=db_path,
        )
        raise PermissionError("Authentication required. Your session is missing or expired.")

    if not has_permission(user["role"], permission):
        log_audit_event(
            action=f"ACCESS_{permission.upper()}",
            resource=resource or permission,
            status="DENIED",
            user_id=user["id"],
            username=user["username"],
            role=user["role"],
            details=f"Role '{user['role']}' lacks permission '{permission}'",
            db_path=db_path,
        )
        raise PermissionError(f"Unauthorized: role '{user['role']}' does not have '{permission}' permission.")

    return user


def list_users(actor_token: Optional[str], db_path: Path = AUTH_DB_PATH) -> List[Dict[str, Any]]:
    authorize(actor_token, "manage_users", db_path=db_path, resource="users")
    with get_db_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT id, username, full_name, role, is_active, failed_attempts, locked_until, created_at, updated_at
            FROM users ORDER BY id ASC
            """
        ).fetchall()
        return [dict(r) for r in rows]


def create_user(
    actor_token: Optional[str],
    username: str,
    full_name: str,
    role: str,
    password: str,
    db_path: Path = AUTH_DB_PATH,
) -> Dict[str, Any]:
    actor = authorize(actor_token, "manage_users", db_path=db_path, resource="users")
    clean_user = _validate_username(username)
    clean_role = _validate_role(role)
    _validate_password(password)
    clean_name = full_name.strip() or clean_user
    pw_hash = _PH.hash(password)
    now = _iso(_utcnow())

    with get_db_connection(db_path) as conn:
        existing = conn.execute("SELECT id FROM users WHERE username = ?", (clean_user,)).fetchone()
        if existing:
            raise ValueError(f"Username '{clean_user}' already exists.")
        cur = conn.execute(
            """
            INSERT INTO users (username, full_name, role, password_hash, is_active, created_at, updated_at)
            VALUES (?, ?, ?, ?, 1, ?, ?)
            """,
            (clean_user, clean_name, clean_role, pw_hash, now, now),
        )
        new_id = cur.lastrowid

    log_audit_event(
        action="CREATE_USER",
        resource=f"user:{clean_user}",
        status="SUCCESS",
        user_id=actor["id"],
        username=actor["username"],
        role=actor["role"],
        details=f"Created user '{clean_user}' with role '{clean_role}'",
        db_path=db_path,
    )
    return {"id": new_id, "username": clean_user, "full_name": clean_name, "role": clean_role, "is_active": True}


def update_user_account(
    actor_token: Optional[str],
    target_user_id: int,
    role: Optional[str] = None,
    is_active: Optional[bool] = None,
    full_name: Optional[str] = None,
    db_path: Path = AUTH_DB_PATH,
) -> Dict[str, Any]:
    """Update user role, active status, or full name while protecting the last active Admin."""
    actor = authorize(actor_token, "manage_users", db_path=db_path, resource=f"user_id:{target_user_id}")
    now = _iso(_utcnow())

    with get_db_connection(db_path) as conn:
        target = conn.execute("SELECT * FROM users WHERE id = ?", (target_user_id,)).fetchone()
        if target is None:
            raise ValueError("Target user not found.")

        new_role = _validate_role(role) if role is not None else target["role"]
        new_active = int(bool(is_active)) if is_active is not None else int(target["is_active"])
        new_name = full_name.strip() if full_name is not None and full_name.strip() else target["full_name"]

        # Protect the last active Admin from being deactivated or demoted
        if target["role"] == "admin" and int(target["is_active"]) == 1:
            if new_role != "admin" or new_active != 1:
                row = conn.execute(
                    "SELECT COUNT(*) AS cnt FROM users WHERE role = 'admin' AND is_active = 1 AND id != ?",
                    (target_user_id,),
                ).fetchone()
                if int(row["cnt"]) < 1:
                    raise ValueError("Cannot deactivate or demote the last active Admin account.")

        conn.execute(
            """
            UPDATE users
            SET role = ?, is_active = ?, full_name = ?, updated_at = ?
            WHERE id = ?
            """,
            (new_role, new_active, new_name, now, target_user_id),
        )
        if new_active == 0:
            conn.execute("UPDATE sessions SET revoked = 1 WHERE user_id = ?", (target_user_id,))

    log_audit_event(
        action="UPDATE_USER",
        resource=f"user:{target['username']}",
        status="SUCCESS",
        user_id=actor["id"],
        username=actor["username"],
        role=actor["role"],
        details=f"role={new_role}, is_active={bool(new_active)}",
        db_path=db_path,
    )
    return {
        "id": int(target_user_id),
        "username": target["username"],
        "full_name": new_name,
        "role": new_role,
        "is_active": bool(new_active),
    }


def admin_reset_password(
    actor_token: Optional[str],
    target_user_id: int,
    new_password: str,
    db_path: Path = AUTH_DB_PATH,
) -> None:
    """Reset a user's password and revoke all of their existing sessions."""
    actor = authorize(actor_token, "manage_users", db_path=db_path, resource=f"user_id:{target_user_id}")
    _validate_password(new_password)
    pw_hash = _PH.hash(new_password)
    now = _iso(_utcnow())

    with get_db_connection(db_path) as conn:
        target = conn.execute("SELECT username FROM users WHERE id = ?", (target_user_id,)).fetchone()
        if target is None:
            raise ValueError("Target user not found.")
        conn.execute(
            """
            UPDATE users
            SET password_hash = ?, failed_attempts = 0, locked_until = NULL, updated_at = ?
            WHERE id = ?
            """,
            (pw_hash, now, target_user_id),
        )
        conn.execute("UPDATE sessions SET revoked = 1 WHERE user_id = ?", (target_user_id,))

    log_audit_event(
        action="RESET_PASSWORD",
        resource=f"user:{target['username']}",
        status="SUCCESS",
        user_id=actor["id"],
        username=actor["username"],
        role=actor["role"],
        details="Admin reset user password and revoked active sessions",
        db_path=db_path,
    )


def get_audit_logs(
    actor_token: Optional[str],
    limit: int = 200,
    db_path: Path = AUTH_DB_PATH,
) -> List[Dict[str, Any]]:
    authorize(actor_token, "view_audit_logs", db_path=db_path, resource="audit_logs")
    with get_db_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM audit_logs ORDER BY id DESC LIMIT ?",
            (int(limit),),
        ).fetchall()
        return [dict(r) for r in rows]
