"""Hybrid AI Router supporting Local FreeLLMAPI Gateway, Ollama, llama.cpp + BYOK APIs."""

from __future__ import annotations

import asyncio
import json
import re
import time
from collections.abc import AsyncIterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import httpx

from backend.config import ProviderName, settings
from backend.engines.freellmapi_manager import freellmapi_manager

TaskProfile = Literal["fast", "deep", "vision"]


@dataclass
class ProviderSpec:
    name: ProviderName
    base_url: str
    api_key: str
    model: str
    is_local: bool
    extra_headers: dict[str, str]


@dataclass
class AIResponse:
    content: str
    provider: str
    model: str
    latency_ms: int
    used_fallback: bool = False
    error: str | None = None


class AIRouter:
    """Routes chat, streaming, structured JSON, and vision calls across FreeLLMAPI, Local & BYOK."""

    def __init__(self) -> None:
        self._llama_cpp_instance: Any = None
        self._llama_cpp_loaded_path: str = ""

    def resolve_provider(
        self,
        profile: TaskProfile = "deep",
        provider_override: ProviderName | None = None,
        model_override: str | None = None,
    ) -> ProviderSpec:
        if provider_override:
            provider = provider_override
        elif profile == "fast":
            provider = settings.llm_fast_provider
        elif profile == "vision":
            provider = settings.llm_vision_provider
        else:
            provider = settings.llm_deep_provider

        if provider == "freellmapi":
            model = model_override or (
                settings.freellmapi_fast_model
                if profile == "fast"
                else settings.freellmapi_vision_model
                if profile == "vision"
                else settings.freellmapi_deep_model
            )
            return ProviderSpec(
                name="freellmapi",
                base_url=freellmapi_manager.api_base_url,
                api_key=settings.freellmapi_api_key,
                model=model,
                is_local=True,
                extra_headers={},
            )

        if provider == "ollama":
            model = model_override or (
                settings.ollama_fast_model
                if profile == "fast"
                else settings.ollama_vision_model
                if profile == "vision"
                else settings.ollama_deep_model
            )
            return ProviderSpec(
                name="ollama",
                base_url=settings.ollama_base_url.rstrip("/"),
                api_key="ollama",
                model=model,
                is_local=True,
                extra_headers={},
            )

        if provider == "llama_cpp":
            return ProviderSpec(
                name="llama_cpp",
                base_url="local://llama_cpp",
                api_key="",
                model=model_override or settings.llama_cpp_model_path or "embedded-gguf",
                is_local=True,
                extra_headers={},
            )

        if provider == "groq":
            model = model_override or (
                settings.groq_fast_model if profile == "fast" else settings.groq_deep_model
            )
            return ProviderSpec(
                name="groq",
                base_url="https://api.groq.com/openai/v1",
                api_key=settings.groq_api_key,
                model=model,
                is_local=False,
                extra_headers={},
            )

        if provider == "gemini":
            model = model_override or (
                settings.gemini_fast_model
                if profile in ("fast", "vision")
                else settings.gemini_deep_model
            )
            return ProviderSpec(
                name="gemini",
                base_url="https://generativelanguage.googleapis.com/v1beta/openai",
                api_key=settings.gemini_api_key,
                model=model,
                is_local=False,
                extra_headers={},
            )

        if provider == "openrouter":
            model = model_override or (
                settings.openrouter_fast_model
                if profile == "fast"
                else settings.openrouter_deep_model
            )
            return ProviderSpec(
                name="openrouter",
                base_url="https://openrouter.ai/api/v1",
                api_key=settings.openrouter_api_key,
                model=model,
                is_local=False,
                extra_headers={
                    "HTTP-Referer": "http://localhost:8000",
                    "X-Title": "AdaptCV & Interview AI",
                },
            )

        if provider == "openai":
            model = model_override or (
                settings.openai_fast_model if profile == "fast" else settings.openai_deep_model
            )
            return ProviderSpec(
                name="openai",
                base_url="https://api.openai.com/v1",
                api_key=settings.openai_api_key,
                model=model,
                is_local=False,
                extra_headers={},
            )

        return ProviderSpec(
            name="custom",
            base_url=(settings.custom_openai_base_url or "http://127.0.0.1:1234/v1").rstrip("/"),
            api_key=settings.custom_openai_api_key or "not-needed",
            model=model_override or settings.custom_openai_model or "local-model",
            is_local="127.0.0.1" in settings.custom_openai_base_url
            or "localhost" in settings.custom_openai_base_url,
            extra_headers={},
        )

    def _build_candidate_chain(
        self,
        profile: TaskProfile,
        provider_override: ProviderName | None = None,
        model_override: str | None = None,
    ) -> list[ProviderSpec]:
        primary = self.resolve_provider(profile, provider_override, model_override)
        chain = [primary]
        if provider_override:
            return chain

        fallbacks: list[ProviderName] = []
        if settings.freellmapi_api_key and primary.name != "freellmapi":
            fallbacks.append("freellmapi")
        if primary.name != "ollama":
            fallbacks.append("ollama")
        if settings.llama_cpp_model_path and primary.name != "llama_cpp":
            fallbacks.append("llama_cpp")
        if settings.groq_api_key and primary.name != "groq":
            fallbacks.append("groq")
        if settings.gemini_api_key and primary.name != "gemini":
            fallbacks.append("gemini")
        if settings.openrouter_api_key and primary.name != "openrouter":
            fallbacks.append("openrouter")
        if settings.openai_api_key and primary.name != "openai":
            fallbacks.append("openai")
        if settings.custom_openai_base_url and primary.name != "custom":
            fallbacks.append("custom")

        for fb in fallbacks:
            chain.append(self.resolve_provider(profile, provider_override=fb))
        return chain

    def _get_llama_cpp(self, model_path: str) -> Any:
        if not model_path or not Path(model_path).exists():
            raise RuntimeError(
                f"Embedded GGUF model not found at '{model_path}'. Configure LLAMA_CPP_MODEL_PATH."
            )
        if self._llama_cpp_instance is not None and self._llama_cpp_loaded_path == model_path:
            return self._llama_cpp_instance
        try:
            from llama_cpp import Llama  # type: ignore[import-not-found]
        except ImportError as exc:
            raise RuntimeError(
                "llama-cpp-python is not installed. Run: uv sync --extra embedded-llm"
            ) from exc
        self._llama_cpp_instance = Llama(
            model_path=model_path,
            n_ctx=settings.llama_cpp_n_ctx,
            n_threads=settings.llama_cpp_n_threads,
            verbose=False,
        )
        self._llama_cpp_loaded_path = model_path
        return self._llama_cpp_instance

    async def _call_llama_cpp(
        self,
        spec: ProviderSpec,
        messages: list[dict[str, Any]],
        temperature: float,
        max_tokens: int,
    ) -> str:
        def _run() -> str:
            llm = self._get_llama_cpp(spec.model)
            result = llm.create_chat_completion(
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
            )
            return result["choices"][0]["message"]["content"]

        return await asyncio.to_thread(_run)

    async def _call_openai_compat(
        self,
        spec: ProviderSpec,
        messages: list[dict[str, Any]],
        temperature: float = 0.4,
        max_tokens: int = 2048,
        json_mode: bool = False,
        timeout: float = 90.0,
    ) -> str:
        if spec.name == "freellmapi" and not spec.api_key:
            raise RuntimeError(
                "FreeLLMAPI key not configured. Set FREELLMAPI_API_KEY in app/.env or AI Hub."
            )
        if not spec.is_local and not spec.api_key:
            raise RuntimeError(f"API key not configured for provider '{spec.name}'.")

        headers = {
            "Content-Type": "application/json",
            **spec.extra_headers,
        }
        if spec.api_key:
            headers["Authorization"] = f"Bearer {spec.api_key}"

        payload: dict[str, Any] = {
            "model": spec.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        # FreeLLMAPI routes across many heterogeneous free providers; keep prompts JSON-strict
        # without forcing response_format unless provider explicitly supports it.
        if json_mode and spec.name in ("openai", "groq", "ollama", "openrouter", "gemini"):
            payload["response_format"] = {"type": "json_object"}
        if spec.name == "freellmapi":
            payload["reasoning_effort"] = "none"

        if spec.name == "freellmapi":
            req_timeout = 45.0 if spec.model in ("auto:smart", "auto:fast") else 75.0
        else:
            req_timeout = timeout
        async with httpx.AsyncClient(timeout=httpx.Timeout(req_timeout, connect=6.0)) as client:
            resp = await client.post(
                f"{spec.base_url}/chat/completions",
                headers=headers,
                json=payload,
            )
            # Graceful retry if an upstream model rejects response_format or reasoning_effort
            if resp.status_code == 400 and (
                "response_format" in payload or "reasoning_effort" in payload
            ):
                payload.pop("response_format", None)
                payload.pop("reasoning_effort", None)
                resp = await client.post(
                    f"{spec.base_url}/chat/completions",
                    headers=headers,
                    json=payload,
                )
            if resp.status_code >= 400:
                detail = resp.text[:350]
                raise RuntimeError(f"{spec.name} HTTP {resp.status_code}: {detail}")
            data = resp.json()
            return data["choices"][0]["message"]["content"]

    async def _stream_openai_compat(
        self,
        spec: ProviderSpec,
        messages: list[dict[str, Any]],
        temperature: float = 0.4,
        max_tokens: int = 2048,
        timeout: float = 120.0,
    ) -> AsyncIterator[str]:
        if spec.name == "freellmapi" and not spec.api_key:
            raise RuntimeError(
                "FreeLLMAPI key not configured. Set FREELLMAPI_API_KEY in app/.env or AI Hub."
            )
        if not spec.is_local and not spec.api_key:
            raise RuntimeError(f"API key not configured for provider '{spec.name}'.")

        headers = {
            "Content-Type": "application/json",
            **spec.extra_headers,
        }
        if spec.api_key:
            headers["Authorization"] = f"Bearer {spec.api_key}"

        payload: dict[str, Any] = {
            "model": spec.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": True,
        }

        async with (
            httpx.AsyncClient(timeout=httpx.Timeout(timeout, connect=6.0)) as client,
            client.stream(
                "POST",
                f"{spec.base_url}/chat/completions",
                headers=headers,
                json=payload,
            ) as resp,
        ):
            if resp.status_code >= 400:
                body = await resp.aread()
                raise RuntimeError(
                    f"{spec.name} HTTP {resp.status_code}: {body.decode(errors='ignore')[:300]}"
                )
            async for line in resp.aiter_lines():
                if not line or not line.startswith("data:"):
                    continue
                data_str = line[5:].strip()
                if data_str == "[DONE]":
                    break
                try:
                    chunk = json.loads(data_str)
                    delta = chunk["choices"][0].get("delta", {})
                    token = delta.get("content")
                    if token:
                        yield token
                except (json.JSONDecodeError, KeyError, IndexError):
                    continue

    async def complete(
        self,
        messages: list[dict[str, Any]],
        profile: TaskProfile = "deep",
        temperature: float = 0.35,
        max_tokens: int = 2048,
        json_mode: bool = False,
        provider_override: ProviderName | None = None,
        model_override: str | None = None,
    ) -> AIResponse:
        chain = self._build_candidate_chain(profile, provider_override, model_override)
        last_error = ""
        for idx, spec in enumerate(chain):
            start = time.perf_counter()
            try:
                if spec.name == "llama_cpp":
                    content = await self._call_llama_cpp(spec, messages, temperature, max_tokens)
                else:
                    content = await self._call_openai_compat(
                        spec,
                        messages,
                        temperature=temperature,
                        max_tokens=max_tokens,
                        json_mode=json_mode,
                    )
                elapsed_ms = int((time.perf_counter() - start) * 1000)
                return AIResponse(
                    content=content.strip(),
                    provider=spec.name,
                    model=spec.model,
                    latency_ms=elapsed_ms,
                    used_fallback=idx > 0,
                )
            except Exception as exc:
                err_msg = str(exc) or type(exc).__name__
                last_error = f"{spec.name}({spec.model}): {err_msg}"
                continue

        return AIResponse(
            content="",
            provider="offline-heuristic",
            model="deterministic",
            latency_ms=0,
            used_fallback=True,
            error=last_error or "No LLM provider available.",
        )

    async def stream_complete(
        self,
        messages: list[dict[str, Any]],
        profile: TaskProfile = "fast",
        temperature: float = 0.4,
        max_tokens: int = 1600,
        provider_override: ProviderName | None = None,
        model_override: str | None = None,
    ) -> AsyncIterator[dict[str, Any]]:
        chain = self._build_candidate_chain(profile, provider_override, model_override)
        last_error = ""
        for idx, spec in enumerate(chain):
            start = time.perf_counter()
            emitted = False
            try:
                if spec.name == "llama_cpp":
                    content = await self._call_llama_cpp(spec, messages, temperature, max_tokens)
                    yield {
                        "type": "meta",
                        "provider": spec.name,
                        "model": spec.model,
                        "used_fallback": idx > 0,
                    }
                    yield {"type": "token", "text": content}
                    yield {
                        "type": "done",
                        "latency_ms": int((time.perf_counter() - start) * 1000),
                        "provider": spec.name,
                        "model": spec.model,
                    }
                    return

                yield {
                    "type": "meta",
                    "provider": spec.name,
                    "model": spec.model,
                    "used_fallback": idx > 0,
                }
                async for token in self._stream_openai_compat(
                    spec, messages, temperature=temperature, max_tokens=max_tokens
                ):
                    emitted = True
                    yield {"type": "token", "text": token}
                if not emitted:
                    last_error = f"{spec.name}({spec.model}): stream returned 0 tokens"
                    continue
                yield {
                    "type": "done",
                    "latency_ms": int((time.perf_counter() - start) * 1000),
                    "provider": spec.name,
                    "model": spec.model,
                }
                return
            except Exception as exc:
                last_error = f"{spec.name}({spec.model}): {exc}"
                if emitted:
                    yield {"type": "error", "error": last_error}
                    return
                continue

        yield {"type": "error", "error": last_error or "No LLM provider reachable."}

    async def complete_json(
        self,
        messages: list[dict[str, Any]],
        profile: TaskProfile = "deep",
        temperature: float = 0.25,
        max_tokens: int = 3600,
        provider_override: ProviderName | None = None,
    ) -> tuple[dict[str, Any] | None, AIResponse]:
        resp = await self.complete(
            messages=messages,
            profile=profile,
            temperature=temperature,
            max_tokens=max_tokens,
            json_mode=True,
            provider_override=provider_override,
        )
        parsed = extract_json_object(resp.content) if resp.content else None

        # If deep/smart model timed out or returned malformed/truncated JSON, retry with FreeLLMAPI 'auto' / 'fast'
        if parsed is None and provider_override is None:
            if (
                (resp.provider == "freellmapi" or settings.llm_deep_provider == "freellmapi")
                and self.resolve_provider(profile).model != "auto"
            ):
                auto_resp = await self.complete(
                    messages=messages,
                    profile=profile,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    json_mode=True,
                    provider_override="freellmapi",
                    model_override="auto",
                )
                auto_parsed = extract_json_object(auto_resp.content) if auto_resp.content else None
                if auto_parsed is not None:
                    return auto_parsed, auto_resp

            if profile == "deep":
                fast_resp = await self.complete(
                    messages=messages,
                    profile="fast",
                    temperature=temperature,
                    max_tokens=max_tokens,
                    json_mode=True,
                )
                fast_parsed = extract_json_object(fast_resp.content) if fast_resp.content else None
                if fast_parsed is not None:
                    return fast_parsed, fast_resp

        return parsed, resp

    # -------------------------------------------------------------- Diagnostics
    async def list_ollama_models(self) -> tuple[bool, list[str], str]:
        """Inspect local Ollama daemon and return available models."""
        root_url = re.sub(r"/v1/?$", "", settings.ollama_base_url.rstrip("/"))
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(3.0, connect=1.5)) as client:
                resp = await client.get(f"{root_url}/api/tags")
                if resp.status_code != 200:
                    return False, [], f"HTTP {resp.status_code}"
                data = resp.json()
                models = [m["name"] for m in data.get("models", []) if "name" in m]
                return True, models, "ok"
        except Exception as exc:
            return False, [], str(exc)

    async def get_diagnostics(self) -> dict[str, Any]:
        freellm_catalog, (ollama_ok, ollama_models, ollama_msg) = await asyncio.gather(
            freellmapi_manager.fetch_models(force_refresh=False),
            self.list_ollama_models(),
        )

        llama_cpp_available = False
        try:
            import llama_cpp  # noqa: F401  # type: ignore[import-not-found]

            llama_cpp_available = True
        except ImportError:
            llama_cpp_available = False

        fastembed_available = False
        try:
            import fastembed  # noqa: F401

            fastembed_available = True
        except ImportError:
            fastembed_available = False

        whisper_available = False
        try:
            import faster_whisper  # noqa: F401

            whisper_available = True
        except ImportError:
            whisper_available = False

        edge_tts_available = False
        try:
            import edge_tts  # noqa: F401

            edge_tts_available = True
        except ImportError:
            edge_tts_available = False

        byok_configured = {
            "freellmapi": bool(settings.freellmapi_api_key),
            "groq": bool(settings.groq_api_key),
            "gemini": bool(settings.gemini_api_key),
            "openrouter": bool(settings.openrouter_api_key),
            "openai": bool(settings.openai_api_key),
            "custom": bool(settings.custom_openai_base_url),
        }

        freellm_ready = bool(freellm_catalog["online"] and settings.freellmapi_api_key)
        any_llm_ready = (
            freellm_ready
            or ollama_ok
            or (llama_cpp_available and bool(settings.llama_cpp_model_path))
            or any(v for k, v in byok_configured.items() if k != "freellmapi")
        )

        return {
            "any_llm_ready": any_llm_ready,
            "routing": {
                "fast": {
                    "provider": settings.llm_fast_provider,
                    "model": self.resolve_provider("fast").model,
                },
                "deep": {
                    "provider": settings.llm_deep_provider,
                    "model": self.resolve_provider("deep").model,
                },
                "vision": {
                    "provider": settings.llm_vision_provider,
                    "model": self.resolve_provider("vision").model,
                },
            },
            "local_engines": {
                "freellmapi": freellm_catalog,
                "ollama": {
                    "online": ollama_ok,
                    "base_url": settings.ollama_base_url,
                    "models": ollama_models,
                    "status": ollama_msg,
                    "recommended_models": ["qwen2.5:3b", "qwen2.5:7b", "llama3.2:3b"],
                },
                "llama_cpp": {
                    "installed": llama_cpp_available,
                    "model_path": settings.llama_cpp_model_path,
                    "model_exists": bool(
                        settings.llama_cpp_model_path
                        and Path(settings.llama_cpp_model_path).exists()
                    ),
                },
                "embeddings": {
                    "fastembed_installed": fastembed_available,
                    "model": settings.embedding_model,
                    "fallback": "scikit-learn TF-IDF (always ready)",
                },
                "stt": {
                    "faster_whisper_installed": whisper_available,
                    "model": settings.whisper_model,
                    "compute_type": settings.whisper_compute_type,
                    "browser_speech_fallback": True,
                },
                "tts": {
                    "edge_tts_installed": edge_tts_available,
                    "provider": settings.tts_provider,
                    "browser_tts_fallback": True,
                },
            },
            "byok": byok_configured,
        }

    async def benchmark(
        self,
        profile: TaskProfile = "fast",
        provider_override: ProviderName | None = None,
        model_override: str | None = None,
    ) -> dict[str, Any]:
        messages = [
            {
                "role": "system",
                "content": "Respond in one concise sentence confirming you are ready.",
            },
            {
                "role": "user",
                "content": "Ping. Reply briefly in PT-BR and EN.",
            },
        ]
        start = time.perf_counter()
        first_token_ms: int | None = None
        chunks: list[str] = []
        provider = ""
        model = ""
        error = None

        async for event in self.stream_complete(
            messages=messages,
            profile=profile,
            max_tokens=80,
            provider_override=provider_override,
            model_override=model_override,
        ):
            etype = event.get("type")
            if etype == "meta":
                provider = event.get("provider", "")
                model = event.get("model", "")
            elif etype == "token":
                if first_token_ms is None:
                    first_token_ms = int((time.perf_counter() - start) * 1000)
                chunks.append(event.get("text", ""))
            elif etype == "error":
                error = event.get("error")

        total_ms = int((time.perf_counter() - start) * 1000)
        text = "".join(chunks).strip()
        approx_tokens = max(1, len(text.split()) * 4 // 3) if text else 0
        tok_per_sec = round(approx_tokens / (total_ms / 1000.0), 1) if total_ms > 0 and text else 0.0

        return {
            "ok": error is None and bool(text),
            "provider": provider,
            "model": model,
            "ttft_ms": first_token_ms or total_ms,
            "total_ms": total_ms,
            "approx_tokens_per_sec": tok_per_sec,
            "sample": text,
            "error": error,
        }


def extract_json_object(raw: str) -> dict[str, Any] | None:
    """Robustly parse JSON objects even with <think> blocks, markdown fences, or raw newlines."""
    # Strip reasoning blocks emitted by thinking models (e.g. DeepSeek-R1 / QwQ)
    cleaned = re.sub(r"<think>.*?</think>", "", raw, flags=re.DOTALL).strip()

    for candidate in _json_candidates(cleaned):
        try:
            obj = json.loads(candidate, strict=False)
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            continue
    return None


def _json_candidates(cleaned: str) -> list[str]:
    candidates: list[str] = [cleaned]
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, re.DOTALL)
    if fence_match:
        candidates.append(fence_match.group(1))
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end > start:
        candidates.append(cleaned[start : end + 1])
    return candidates


ai_router = AIRouter()
