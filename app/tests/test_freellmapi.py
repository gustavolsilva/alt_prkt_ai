"""Tests for FreeLLMAPI native provider integration, /v1/models discovery, and model switching."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Self

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.config import settings
from backend.core.ai_router import ai_router
from backend.db.database import db
from backend.engines.freellmapi_manager import freellmapi_manager
from backend.main import app


@pytest.fixture(autouse=True)
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    original_db = db.db_path
    db.db_path = tmp_path / "test_freellm.db"

    # Preserve runtime settings in memory
    snapshot = settings.model_dump()
    monkeypatch.setattr("backend.config.RUNTIME_SETTINGS_PATH", tmp_path / "runtime_settings.json")
    freellmapi_manager._cached_models = []
    freellmapi_manager._last_sync_ts = 0.0

    yield

    for k, v in snapshot.items():
        if hasattr(settings, k):
            setattr(settings, k, v)
    db.db_path = original_db


def test_freellmapi_default_provider_and_key_masking() -> None:
    spec_fast = ai_router.resolve_provider("fast", provider_override="freellmapi")
    spec_deep = ai_router.resolve_provider("deep", provider_override="freellmapi")
    assert spec_fast.name == "freellmapi"
    assert spec_fast.base_url.endswith("/v1")
    assert spec_deep.name == "freellmapi"

    settings.update_runtime({"freellmapi_api_key": "freellmapi-secret-test-9876"})
    pub = settings.to_public_dict()
    assert pub["freellmapi_api_key"] == "••••9876"
    assert pub["freellmapi_api_key_configured"] is True


@pytest.mark.asyncio
async def test_freellmapi_model_discovery_and_completion(monkeypatch: pytest.MonkeyPatch) -> None:
    settings.update_runtime(
        {
            "freellmapi_api_key": "freellmapi-demo-key-1234",
            "freellmapi_base_url": "http://127.0.0.1:3001/v1",
            "llm_fast_provider": "freellmapi",
            "llm_deep_provider": "freellmapi",
        }
    )

    class MockResponse:
        def __init__(self, status_code: int, payload: dict[str, Any]):
            self.status_code = status_code
            self._payload = payload
            self.text = str(payload)

        def json(self) -> dict[str, Any]:
            return self._payload

    class MockAsyncClient:
        def __init__(self, *args: Any, **kwargs: Any):
            pass

        async def __aenter__(self) -> Self:
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

        async def get(self, url: str, headers: dict[str, str] | None = None) -> MockResponse:
            assert headers and headers.get("Authorization") == "Bearer freellmapi-demo-key-1234"
            return MockResponse(
                200,
                {
                    "object": "list",
                    "data": [
                        {"id": "llama-3.3-70b-versatile", "owned_by": "groq"},
                        {"id": "gemini-2.5-flash", "owned_by": "google"},
                        {"id": "qwen-2.5-32b", "owned_by": "cerebras"},
                    ],
                },
            )

        async def post(
            self,
            url: str,
            headers: dict[str, str] | None = None,
            json: dict[str, Any] | None = None,
        ) -> MockResponse:
            assert url == "http://127.0.0.1:3001/v1/chat/completions"
            assert headers and headers.get("Authorization") == "Bearer freellmapi-demo-key-1234"
            assert json and json["model"] == "gemini-2.5-flash"
            return MockResponse(
                200,
                {
                    "choices": [
                        {"message": {"content": "Ready via FreeLLMAPI gemini-2.5-flash!"}}
                    ]
                },
            )

    monkeypatch.setattr(httpx, "AsyncClient", MockAsyncClient)

    catalog = await freellmapi_manager.fetch_models(force_refresh=True)
    assert catalog["online"] is True
    assert catalog["authenticated"] is True
    ids = [m["id"] for m in catalog["models"]]
    assert "llama-3.3-70b-versatile" in ids
    assert "gemini-2.5-flash" in ids
    assert "auto:fast" in catalog["all_model_ids"]
    assert "fusion" in catalog["all_model_ids"]

    resp = await ai_router.complete(
        messages=[{"role": "user", "content": "Hello"}],
        profile="deep",
        model_override="gemini-2.5-flash",
    )
    assert resp.provider == "freellmapi"
    assert resp.model == "gemini-2.5-flash"
    assert "FreeLLMAPI" in resp.content


def test_freellmapi_select_model_api_endpoint() -> None:
    with TestClient(app) as client:
        res = client.post(
            "/api/system/freellmapi/select-model",
            json={"model": "llama-3.3-70b-versatile", "target": "all"},
        )
        assert res.status_code == 200
        body = res.json()
        assert body["ok"] is True
        assert body["selected_model"] == "llama-3.3-70b-versatile"

        st = client.get("/api/system/settings").json()
        assert st["llm_fast_provider"] == "freellmapi"
        assert st["freellmapi_fast_model"] == "llama-3.3-70b-versatile"
        assert st["freellmapi_deep_model"] == "llama-3.3-70b-versatile"
