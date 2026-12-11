"""Application configuration with local-first defaults and runtime persistence."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Literal

from dotenv import dotenv_values
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

APP_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = APP_DIR / "data"
UPLOADS_DIR = DATA_DIR / "uploads"
EXPORTS_DIR = DATA_DIR / "exports"
CACHE_DIR = DATA_DIR / "cache"
DB_PATH = DATA_DIR / "alt_prkt_ai.db"
RUNTIME_SETTINGS_PATH = DATA_DIR / "runtime_settings.json"
FRONTEND_DIST_DIR = APP_DIR / "frontend" / "dist"

ProviderName = Literal[
    "freellmapi",
    "ollama",
    "llama_cpp",
    "groq",
    "gemini",
    "openrouter",
    "openai",
    "custom",
]

SECRET_FIELDS = {
    "freellmapi_api_key",
    "groq_api_key",
    "gemini_api_key",
    "openrouter_api_key",
    "openai_api_key",
    "custom_openai_api_key",
}


class Settings(BaseSettings):
    """Unified settings backed by app/.env and app/data/runtime_settings.json."""

    model_config = SettingsConfigDict(
        env_file=str(APP_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Server
    app_host: str = "127.0.0.1"
    app_port: int = 8000
    app_default_language: str = "pt-BR"

    # Active Task Routing (Default: FreeLLMAPI local gateway -> Ollama fallback)
    llm_fast_provider: ProviderName = "freellmapi"
    llm_deep_provider: ProviderName = "freellmapi"
    llm_vision_provider: ProviderName = "freellmapi"

    # FreeLLMAPI Local Gateway (Primary Default - aggregates free tiers locally)
    freellmapi_base_url: str = "http://127.0.0.1:3001/v1"
    freellmapi_api_key: str = ""
    freellmapi_fast_model: str = "auto"
    freellmapi_deep_model: str = "auto"
    freellmapi_vision_model: str = "auto"
    freellmapi_auto_start: bool = True
    freellmapi_dir: str = "~/freellmapi"
    freellmapi_start_cmd: str = ""

    # Local Ollama (Automatic local fallback & offline engine)
    ollama_base_url: str = "http://127.0.0.1:11434/v1"
    ollama_fast_model: str = "qwen2.5:3b"
    ollama_deep_model: str = "qwen2.5:7b"
    ollama_vision_model: str = "qwen2.5vl:3b"

    # Optional Embedded llama-cpp-python GGUF
    llama_cpp_model_path: str = ""
    llama_cpp_n_ctx: int = 4096
    llama_cpp_n_threads: int = 6

    # Local Embeddings & Speech
    embedding_provider: str = "auto"  # auto | fastembed | tfidf
    embedding_model: str = "intfloat/multilingual-e5-small"
    stt_provider: str = "auto"  # auto | faster-whisper | groq | browser
    whisper_model: str = "small"
    whisper_compute_type: str = "int8"
    tts_provider: str = "edge-tts"  # edge-tts | browser

    # Optional BYOK Providers
    groq_api_key: str = ""
    groq_fast_model: str = "llama-3.1-8b-instant"
    groq_deep_model: str = "llama-3.3-70b-versatile"

    gemini_api_key: str = ""
    gemini_fast_model: str = "gemini-2.5-flash"
    gemini_deep_model: str = "gemini-2.5-pro"

    openrouter_api_key: str = ""
    openrouter_fast_model: str = "google/gemini-2.0-flash-001"
    openrouter_deep_model: str = "anthropic/claude-3.5-sonnet"

    openai_api_key: str = ""
    openai_fast_model: str = "gpt-4o-mini"
    openai_deep_model: str = "gpt-4o"

    custom_openai_base_url: str = ""
    custom_openai_api_key: str = ""
    custom_openai_model: str = ""

    # Safety & upload limits
    max_upload_mb: int = Field(default=15, ge=1, le=50)

    def ensure_dirs(self) -> None:
        for path in (DATA_DIR, UPLOADS_DIR, EXPORTS_DIR, CACHE_DIR):
            path.mkdir(parents=True, exist_ok=True)

    def load_runtime_overrides(self) -> None:
        self.ensure_dirs()
        env_file = APP_DIR / ".env"
        if env_file.is_file():
            for k, v in dotenv_values(env_file).items():
                if not v:
                    continue
                attr = k.lower()
                if hasattr(self, attr):
                    cur = getattr(self, attr)
                    if isinstance(cur, bool):
                        setattr(self, attr, v.lower() in ("true", "1", "yes", "on"))
                    elif isinstance(cur, int):
                        try:
                            setattr(self, attr, int(v))
                        except ValueError:
                            pass
                    else:
                        setattr(self, attr, v)

        # Accept common typo/short env var aliases for convenience
        if not self.freellmapi_api_key:
            for alias in ("FREELMAPI_API_KEY", "FREELLMAPI_KEY", "FREELMAPI_KEY"):
                val = os.getenv(alias, "").strip()
                if val:
                    self.freellmapi_api_key = val
                    break

        if not RUNTIME_SETTINGS_PATH.exists():
            return
        try:
            overrides = json.loads(RUNTIME_SETTINGS_PATH.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return
        for key, value in overrides.items():
            if hasattr(self, key) and value is not None:
                setattr(self, key, value)

    def update_runtime(self, updates: dict[str, Any]) -> dict[str, Any]:
        """Apply partial updates and persist them locally outside git."""
        self.ensure_dirs()
        existing: dict[str, Any] = {}
        if RUNTIME_SETTINGS_PATH.exists():
            try:
                existing = json.loads(RUNTIME_SETTINGS_PATH.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                existing = {}

        for key, value in updates.items():
            if not hasattr(self, key):
                continue
            # Do not overwrite stored secrets with masked placeholders
            if key in SECRET_FIELDS and isinstance(value, str) and value.startswith("••••"):
                continue
            # Normalize boolean strings coming from UI forms
            if isinstance(getattr(self, key), bool) and isinstance(value, str):
                value = value.lower() in ("true", "1", "yes", "on")
            setattr(self, key, value)
            existing[key] = value

        RUNTIME_SETTINGS_PATH.write_text(
            json.dumps(existing, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        return self.to_public_dict()

    def to_public_dict(self) -> dict[str, Any]:
        """Return settings safe for frontend display (API keys masked)."""
        data = self.model_dump()
        for key in SECRET_FIELDS:
            val = data.get(key, "")
            if val:
                suffix = val[-4:] if len(val) > 6 else ""
                data[key] = f"••••{suffix}"
                data[f"{key}_configured"] = True
            else:
                data[f"{key}_configured"] = False
        return data


settings = Settings()
settings.load_runtime_overrides()
