"""FastAPI dependencies for HttpOnly session cookies, CSRF validation, and server-side RBAC."""

from __future__ import annotations

import hmac
import os
import secrets
from typing import Any, Callable, Dict, Optional

from fastapi import Depends, HTTPException, Request, Response, status

from config.settings import AUTH_DB_PATH
from src.auth_service import authorize, validate_session

SESSION_COOKIE_NAME = "iomt_session"
CSRF_COOKIE_NAME = "iomt_csrf"
CSRF_HEADER_NAME = "x-csrf-token"


def is_cookie_secure() -> bool:
    return os.environ.get("IOMT_COOKIE_SECURE", "false").strip().lower() == "true"


def set_auth_cookies(response: Response, raw_token: str, max_age_sec: int = 8 * 3600) -> str:
    """Attach HttpOnly session cookie and SameSite CSRF double-submit cookie."""
    secure = is_cookie_secure()
    csrf_token = secrets.token_urlsafe(24)
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=raw_token,
        httponly=True,
        samesite="lax",
        secure=secure,
        path="/",
        max_age=max_age_sec,
    )
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=csrf_token,
        httponly=False,
        samesite="lax",
        secure=secure,
        path="/",
        max_age=max_age_sec,
    )
    return csrf_token


def clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
    response.delete_cookie(key=CSRF_COOKIE_NAME, path="/")


def get_session_token(request: Request) -> Optional[str]:
    """Read session token strictly from HttpOnly cookie (never from URL query parameters)."""
    return request.cookies.get(SESSION_COOKIE_NAME)


def verify_csrf(request: Request) -> None:
    """Enforce double-submit CSRF token validation on state-changing requests."""
    if request.method in {"GET", "HEAD", "OPTIONS"}:
        return
    cookie_csrf = request.cookies.get(CSRF_COOKIE_NAME)
    header_csrf = request.headers.get(CSRF_HEADER_NAME)
    if not cookie_csrf or not header_csrf or not hmac.compare_digest(cookie_csrf, header_csrf):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF validation failed.",
        )


def get_current_user(request: Request) -> Dict[str, Any]:
    token = get_session_token(request)
    user = validate_session(token, db_path=AUTH_DB_PATH)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Session is missing or expired.",
        )
    return user


def require_permission(permission: str, resource: str = "") -> Callable[..., Dict[str, Any]]:
    """FastAPI dependency enforcing CSRF (for mutations) + server-side RBAC."""

    def _dep(request: Request) -> Dict[str, Any]:
        verify_csrf(request)
        token = get_session_token(request)
        try:
            return authorize(token, permission, db_path=AUTH_DB_PATH, resource=resource or request.url.path)
        except PermissionError as exc:
            msg = str(exc)
            code = (
                status.HTTP_401_UNAUTHORIZED
                if "missing or expired" in msg.lower() or "authentication required" in msg.lower()
                else status.HTTP_403_FORBIDDEN
            )
            raise HTTPException(status_code=code, detail=msg)

    return _dep


def get_authenticated_with_csrf(request: Request) -> Dict[str, Any]:
    verify_csrf(request)
    return get_current_user(request)
