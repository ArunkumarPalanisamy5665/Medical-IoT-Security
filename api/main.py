"""FastAPI Application Entrypoint — Medical IoT Security Assessment SaaS."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from api.routers import auth, dashboard, datasets, incidents, models, predict, replay, xai_reports_users
from config.settings import AUTH_DB_PATH
from src.auth_service import try_env_admin_bootstrap

app = FastAPI(
    title="Medical IoT Security Assessment API",
    description="Enterprise Healthcare Cybersecurity SaaS REST & SSE Backend",
    version="2.0.0",
)

# Restrict CORS to explicitly permitted local/configured origins
_default_origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:8000",
    "http://127.0.0.1:8000",
]
_extra = [o.strip() for o in os.environ.get("IOMT_ALLOWED_ORIGINS", "").split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_default_origins + _extra,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-CSRF-Token"],
)


@app.on_event("startup")
def _startup() -> None:
    try_env_admin_bootstrap(AUTH_DB_PATH)


@app.exception_handler(Exception)
async def _safe_exception_handler(request: Request, exc: Exception):
    # Never expose internal stack traces or secrets to clients
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "An internal server error occurred."},
    )


@app.get("/api/health")
def health_check():
    return {"status": "ok", "service": "iomt-security-assessment-api"}


app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(datasets.router)
app.include_router(models.router)
app.include_router(predict.router)
app.include_router(replay.router)
app.include_router(incidents.router)
app.include_router(xai_reports_users.router)

# Serve built React SPA if frontend/dist exists
FRONTEND_DIST = BASE_DIR / "frontend" / "dist"
if FRONTEND_DIST.exists():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        candidate = (FRONTEND_DIST / full_path).resolve()
        if full_path and candidate.is_file() and str(candidate).startswith(str(FRONTEND_DIST.resolve())):
            return FileResponse(str(candidate))
        return FileResponse(str(FRONTEND_DIST / "index.html"))
