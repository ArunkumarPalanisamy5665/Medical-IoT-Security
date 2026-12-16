"""Authentication & First-Run Admin Setup Router (HttpOnly Cookies + CSRF)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field

from api.deps import (
    clear_auth_cookies,
    get_authenticated_with_csrf,
    get_current_user,
    get_session_token,
    set_auth_cookies,
)
from config.settings import AUTH_DB_PATH
from src.auth_service import (
    ROLE_PERMISSIONS,
    authenticate_user,
    bootstrap_initial_admin,
    logout_session,
    needs_initial_admin,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=64)
    password: str = Field(..., min_length=1, max_length=256)


class SetupAdminRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=32)
    full_name: str = Field(..., min_length=1, max_length=80)
    password: str = Field(..., min_length=8, max_length=256)


@router.get("/status")
def auth_status(request: Request):
    setup_needed = needs_initial_admin(AUTH_DB_PATH)
    token = get_session_token(request)
    user = None
    if token and not setup_needed:
        from src.auth_service import validate_session

        user = validate_session(token, db_path=AUTH_DB_PATH)
        if user:
            user = {**user, "permissions": sorted(ROLE_PERMISSIONS.get(user["role"], set()))}
    return {"needs_initial_admin": setup_needed, "authenticated": user is not None, "user": user}


@router.post("/setup-admin")
def setup_initial_admin(payload: SetupAdminRequest, response: Response):
    try:
        bootstrap_initial_admin(
            username=payload.username,
            full_name=payload.full_name,
            password=payload.password,
            db_path=AUTH_DB_PATH,
        )
        raw_token, user_info = authenticate_user(payload.username, payload.password, db_path=AUTH_DB_PATH)
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    set_auth_cookies(response, raw_token)
    return {
        "user": {**user_info, "permissions": sorted(ROLE_PERMISSIONS.get(user_info["role"], set()))},
    }


@router.post("/login")
def login(payload: LoginRequest, response: Response):
    try:
        raw_token, user_info = authenticate_user(payload.username, payload.password, db_path=AUTH_DB_PATH)
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc))

    set_auth_cookies(response, raw_token)
    return {
        "user": {**user_info, "permissions": sorted(ROLE_PERMISSIONS.get(user_info["role"], set()))},
    }


@router.post("/logout")
def logout(request: Request, response: Response, user: dict = Depends(get_authenticated_with_csrf)):
    token = get_session_token(request)
    logout_session(token, db_path=AUTH_DB_PATH)
    clear_auth_cookies(response)
    return {"status": "logged_out"}


@router.get("/me")
def me(user: dict = Depends(get_current_user)):
    return {
        "user": {**user, "permissions": sorted(ROLE_PERMISSIONS.get(user["role"], set()))},
    }
