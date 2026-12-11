"""Main FastAPI Application Entrypoint (API + Real-Time WebSockets + Built React SPA)."""

from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.api import (
    routes_copilot,
    routes_mock,
    routes_prep,
    routes_resumes,
    routes_system,
)
from backend.config import FRONTEND_DIST_DIR, settings
from backend.db.database import db
from backend.engines.freellmapi_manager import freellmapi_manager

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.ensure_dirs()
    await db.init()

    # Auto-bootstrap local FreeLLMAPI & discover available LLMs on server startup
    if settings.freellmapi_auto_start and not os.getenv("PYTEST_CURRENT_TEST"):
        try:
            boot = await freellmapi_manager.ensure_running(wait_seconds=12.0)
            logger.info(
                "FreeLLMAPI startup check: online=%s authenticated=%s models=%d method=%s",
                boot.get("online"),
                boot.get("authenticated"),
                len(boot.get("models", [])),
                boot.get("method"),
            )
        except Exception as exc:
            logger.warning("FreeLLMAPI auto-start skipped: %s", exc)
    yield


app = FastAPI(
    title="AdaptCV & Interview AI",
    description="Open-source unlimited bilingual (PT-BR & EN) ATS optimizer, mock interview simulator, and real-time interview copilot.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(routes_system.router)
app.include_router(routes_resumes.router)
app.include_router(routes_mock.router)
app.include_router(routes_copilot.router)
app.include_router(routes_prep.router)

# Serve compiled React SPA if present
if FRONTEND_DIST_DIR.exists() and (FRONTEND_DIST_DIR / "index.html").exists():
    assets_dir = FRONTEND_DIST_DIR / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            return JSONResponse({"detail": "Not Found"}, status_code=404)
        if full_path == "favicon.ico" and (FRONTEND_DIST_DIR / "favicon.svg").is_file():
            return FileResponse(FRONTEND_DIST_DIR / "favicon.svg", media_type="image/svg+xml")
        candidate = FRONTEND_DIST_DIR / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(
            FRONTEND_DIST_DIR / "index.html",
            headers={
                "Cache-Control": "no-cache, no-store, must-revalidate",
                "Pragma": "no-cache",
                "Expires": "0",
            },
        )
else:

    @app.get("/")
    async def root_status():
        return {
            "app": "AdaptCV & Interview AI",
            "status": "backend-ready",
            "docs": "/docs",
            "hint": "Build frontend via `npm run build` in app/frontend or run Vite dev server.",
        }
