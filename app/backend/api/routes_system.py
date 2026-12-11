"""System, Dashboard Overview, FreeLLMAPI Lifecycle/Models, AI Hub Settings & Benchmark Routes."""

from __future__ import annotations

import asyncio
from typing import Any, Literal

from fastapi import APIRouter
from pydantic import BaseModel

from backend.config import ProviderName, settings
from backend.core.ai_router import TaskProfile, ai_router
from backend.db.database import db
from backend.engines.embeddings import embeddings_engine
from backend.engines.freellmapi_manager import freellmapi_manager

router = APIRouter(prefix="/api/system", tags=["system"])


class BenchmarkRequest(BaseModel):
    profile: TaskProfile = "fast"
    provider: ProviderName | None = None
    model: str | None = None


class FreeLLMAPISelectModelRequest(BaseModel):
    model: str
    target: Literal["fast", "deep", "vision", "all"] = "all"


@router.get("/health")
async def health() -> dict[str, Any]:
    return {"status": "ok", "app": "AdaptCV & Interview AI", "version": "1.0.0"}


@router.get("/diagnostics")
async def diagnostics() -> dict[str, Any]:
    settings.load_runtime_overrides()
    return await ai_router.get_diagnostics()


@router.get("/settings")
async def get_settings() -> dict[str, Any]:
    settings.load_runtime_overrides()
    return settings.to_public_dict()


@router.patch("/settings")
async def update_settings(payload: dict[str, Any]) -> dict[str, Any]:
    updated = settings.update_runtime(payload)
    # Refresh FreeLLMAPI model catalog right away if key or URL changed
    if "freellmapi_api_key" in payload or "freellmapi_base_url" in payload:
        await freellmapi_manager.fetch_models(force_refresh=True)
    diag = await ai_router.get_diagnostics()
    return {"settings": updated, "diagnostics": diag}


@router.get("/freellmapi/models")
async def freellmapi_models(refresh: bool = False) -> dict[str, Any]:
    """List all routing strategies and active LLMs exposed by the local FreeLLMAPI instance."""
    settings.load_runtime_overrides()
    return await freellmapi_manager.fetch_models(force_refresh=refresh)


@router.post("/freellmapi/start")
async def freellmapi_start() -> dict[str, Any]:
    """Auto-detect and start the local FreeLLMAPI process, wait for health, and sync LLMs."""
    result = await freellmapi_manager.ensure_running(wait_seconds=20.0)
    diag = await ai_router.get_diagnostics()
    return {**result, "diagnostics": diag}


@router.post("/freellmapi/select-model")
async def freellmapi_select_model(req: FreeLLMAPISelectModelRequest) -> dict[str, Any]:
    """Quickly switch the active FreeLLMAPI LLM from the Sidebar or any module."""
    updates: dict[str, Any] = {}
    if req.target in ("fast", "all"):
        updates["llm_fast_provider"] = "freellmapi"
        updates["freellmapi_fast_model"] = req.model
    if req.target in ("deep", "all"):
        updates["llm_deep_provider"] = "freellmapi"
        updates["freellmapi_deep_model"] = req.model
    if req.target in ("vision", "all"):
        updates["llm_vision_provider"] = "freellmapi"
        updates["freellmapi_vision_model"] = req.model

    updated = settings.update_runtime(updates)
    return {
        "ok": True,
        "selected_model": req.model,
        "target": req.target,
        "settings": updated,
    }


@router.post("/benchmark")
async def run_benchmark(req: BenchmarkRequest) -> dict[str, Any]:
    return await ai_router.benchmark(
        profile=req.profile,
        provider_override=req.provider,
        model_override=req.model,
    )


@router.post("/warmup-embeddings")
async def warmup_embeddings() -> dict[str, Any]:
    return await asyncio.to_thread(embeddings_engine.warmup_fastembed)


@router.get("/overview")
async def dashboard_overview() -> dict[str, Any]:
    resumes = await db.list_resumes()
    jobs = await db.list_jobs()
    reports = await db.list_ats_reports(limit=10)
    mocks = await db.list_mock_sessions()
    copilots = await db.list_copilot_sessions()
    stories = await db.list_stories()
    diag = await ai_router.get_diagnostics()

    avg_ats = (
        round(sum(r["overall_score"] for r in reports) / len(reports), 1)
        if reports
        else 0.0
    )
    scored_mocks = [
        m["scorecard"]["overall_score"]
        for m in mocks
        if isinstance(m.get("scorecard"), dict) and "overall_score" in m["scorecard"]
    ]
    avg_mock = round(sum(scored_mocks) / len(scored_mocks), 1) if scored_mocks else 0.0

    freellm = diag["local_engines"]["freellmapi"]

    return {
        "counts": {
            "resumes": len(resumes),
            "jobs": len(jobs),
            "ats_reports": len(reports),
            "mock_sessions": len(mocks),
            "copilot_sessions": len(copilots),
            "stories": len(stories),
        },
        "metrics": {
            "avg_ats_score": avg_ats,
            "avg_mock_score": avg_mock,
            "best_ats_score": max((r["overall_score"] for r in reports), default=0.0),
        },
        "recent_reports": [
            {
                "id": r["id"],
                "overall_score": r["overall_score"],
                "language": r["language"],
                "tier": r["report"].get("tier", ""),
                "created_at": r["created_at"],
            }
            for r in reports[:5]
        ],
        "recent_mocks": [
            {
                "id": m["id"],
                "title": m["title"],
                "interview_type": m["interview_type"],
                "language": m["language"],
                "status": m["status"],
                "score": m.get("scorecard", {}).get("overall_score"),
                "updated_at": m["updated_at"],
            }
            for m in mocks[:5]
        ],
        "ai_ready": diag["any_llm_ready"],
        "routing": diag["routing"],
        "ollama_online": diag["local_engines"]["ollama"]["online"],
        "freellmapi": {
            "online": freellm["online"],
            "authenticated": freellm["authenticated"],
            "has_key": freellm["has_key"],
            "dashboard_url": freellm["dashboard_url"],
            "models_count": len(freellm.get("models", [])),
            "routing_models": freellm.get("routing_models", []),
            "models": freellm.get("models", []),
        },
    }
