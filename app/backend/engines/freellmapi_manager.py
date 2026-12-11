"""Local FreeLLMAPI Lifecycle Manager & Dynamic Model Catalog Discovery.

Handles:
1. Checking whether the local FreeLLMAPI gateway (default http://127.0.0.1:3001) is healthy.
2. Auto-detecting and starting local FreeLLMAPI via:
   - Custom FREELLMAPI_START_CMD (if configured)
   - Existing installation in FREELLMAPI_DIR (default ~/freellmapi: Docker Compose or Node/npm)
   - Existing stopped Docker container named 'freellmapi'
   - Managed project Docker Compose fallback (app/scripts/docker-compose.freellmapi.yml)
3. Authenticating with FREELLMAPI_API_KEY and fetching /v1/models to expose all active LLMs
   plus FreeLLMAPI's native smart routing modes (auto, auto:fast, auto:smart, fusion).
"""

from __future__ import annotations

import asyncio
import logging
import os
import re
import secrets
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx

from backend.config import APP_DIR, DATA_DIR, settings

logger = logging.getLogger(__name__)

MANAGED_COMPOSE_PATH = APP_DIR / "scripts" / "docker-compose.freellmapi.yml"
MANAGED_ENV_PATH = DATA_DIR / "freellmapi.env"

SMART_ROUTING_MODELS: list[dict[str, str]] = [
    {
        "id": "auto:fast",
        "owned_by": "freellmapi-router",
        "category": "router",
        "description": "Fastest healthy model (ideal for Live Copilot & Mock Interview)",
    },
    {
        "id": "auto:smart",
        "owned_by": "freellmapi-router",
        "category": "router",
        "description": "Highest-capability model (ideal for ATS Rewrite & Scorecards)",
    },
    {
        "id": "auto",
        "owned_by": "freellmapi-router",
        "category": "router",
        "description": "Balanced automatic routing with 429 failover",
    },
    {
        "id": "fusion",
        "owned_by": "freellmapi-router",
        "category": "router",
        "description": "Multi-model parallel consensus synthesis",
    },
]


def _root_url(base_url: str | None = None) -> str:
    raw = (base_url or settings.freellmapi_base_url or "http://127.0.0.1:3001/v1").rstrip("/")
    return re.sub(r"/v1/?$", "", raw)


def _v1_url(base_url: str | None = None) -> str:
    root = _root_url(base_url)
    return f"{root}/v1"


def _extract_port(base_url: str | None = None) -> int:
    parsed = urlparse(_root_url(base_url))
    return parsed.port or (443 if parsed.scheme == "https" else 3001)


def _ensure_managed_encryption_key() -> str:
    """Persist a stable local AES-256 encryption key outside git for the managed compose fallback."""
    settings.ensure_dirs()
    if MANAGED_ENV_PATH.exists():
        for line in MANAGED_ENV_PATH.read_text(encoding="utf-8").splitlines():
            if line.startswith("ENCRYPTION_KEY=") and len(line) > 20:
                return line.split("=", 1)[1].strip()
    key = secrets.token_hex(32)
    MANAGED_ENV_PATH.write_text(f"ENCRYPTION_KEY={key}\n", encoding="utf-8")
    try:
        os.chmod(MANAGED_ENV_PATH, 0o600)
    except OSError:
        pass
    return key


class FreeLLMAPIManager:
    """Manages local FreeLLMAPI health, auto-start bootstrap, and live model discovery."""

    def __init__(self) -> None:
        self._cached_models: list[dict[str, Any]] = []
        self._last_sync_ts: float = 0.0
        self._last_start_method: str = ""
        self._spawned_proc: subprocess.Popen[bytes] | None = None

    @property
    def dashboard_url(self) -> str:
        return _root_url()

    @property
    def api_base_url(self) -> str:
        return _v1_url()

    async def check_health(self, timeout: float = 2.5) -> tuple[bool, str]:
        """Return (online, status_detail) by probing the local FreeLLMAPI endpoint."""
        root = _root_url()
        v1 = _v1_url()
        headers: dict[str, str] = {}
        if settings.freellmapi_api_key:
            headers["Authorization"] = f"Bearer {settings.freellmapi_api_key}"

        async with httpx.AsyncClient(timeout=httpx.Timeout(timeout, connect=1.5)) as client:
            for url in (f"{v1}/models", f"{root}/health", f"{root}/api/health", root):
                try:
                    resp = await client.get(url, headers=headers)
                    # Any HTTP response below 500 (including 401 on /v1/models without key) proves server is up!
                    if resp.status_code < 500:
                        if url.endswith("/v1/models") and resp.status_code == 401:
                            return True, "online (auth key required for /v1/models)"
                        return True, f"online (HTTP {resp.status_code})"
                except Exception as exc:
                    logger.debug("FreeLLMAPI probe %s failed: %s", url, exc)
                    continue
        return False, "offline"

    async def fetch_models(self, force_refresh: bool = False) -> dict[str, Any]:
        """Query GET /v1/models using FREELLMAPI_API_KEY and return routers + real pool LLMs."""
        online, status_msg = await self.check_health()
        has_key = bool(settings.freellmapi_api_key)

        if not online:
            return {
                "online": False,
                "authenticated": False,
                "has_key": has_key,
                "base_url": self.api_base_url,
                "dashboard_url": self.dashboard_url,
                "status": status_msg,
                "routing_models": SMART_ROUTING_MODELS,
                "models": self._cached_models,
                "all_model_ids": [m["id"] for m in SMART_ROUTING_MODELS]
                + [m["id"] for m in self._cached_models],
                "error": "FreeLLMAPI is not reachable on the configured local port.",
            }

        if not force_refresh and self._cached_models and (time.time() - self._last_sync_ts) < 20:
            return {
                "online": True,
                "authenticated": True,
                "has_key": has_key,
                "base_url": self.api_base_url,
                "dashboard_url": self.dashboard_url,
                "status": "ok (cached)",
                "routing_models": SMART_ROUTING_MODELS,
                "models": self._cached_models,
                "all_model_ids": [m["id"] for m in SMART_ROUTING_MODELS]
                + [m["id"] for m in self._cached_models],
                "error": None,
            }

        headers: dict[str, str] = {"Accept": "application/json"}
        if settings.freellmapi_api_key:
            headers["Authorization"] = f"Bearer {settings.freellmapi_api_key}"

        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(6.0, connect=2.5)) as client:
                resp = await client.get(f"{self.api_base_url}/models", headers=headers)

            if resp.status_code in (401, 403):
                return {
                    "online": True,
                    "authenticated": False,
                    "has_key": has_key,
                    "base_url": self.api_base_url,
                    "dashboard_url": self.dashboard_url,
                    "status": f"HTTP {resp.status_code} — invalid or missing FreeLLMAPI key",
                    "routing_models": SMART_ROUTING_MODELS,
                    "models": [],
                    "all_model_ids": [m["id"] for m in SMART_ROUTING_MODELS],
                    "error": "Configure your FreeLLMAPI unified key (freellmapi-...) in AI Hub or app/.env.",
                }

            if resp.status_code >= 400:
                return {
                    "online": True,
                    "authenticated": False,
                    "has_key": has_key,
                    "base_url": self.api_base_url,
                    "dashboard_url": self.dashboard_url,
                    "status": f"HTTP {resp.status_code}",
                    "routing_models": SMART_ROUTING_MODELS,
                    "models": [],
                    "all_model_ids": [m["id"] for m in SMART_ROUTING_MODELS],
                    "error": resp.text[:240],
                }

            payload = resp.json()
            raw_list = payload.get("data", []) if isinstance(payload, dict) else payload
            router_ids = {m["id"] for m in SMART_ROUTING_MODELS}
            parsed_models: list[dict[str, Any]] = []

            if isinstance(raw_list, list):
                for item in raw_list:
                    if isinstance(item, str):
                        mid = item.strip()
                        owner = "freellmapi"
                    elif isinstance(item, dict) and item.get("id"):
                        mid = str(item["id"]).strip()
                        owner = str(item.get("owned_by") or item.get("provider") or "freellmapi")
                    else:
                        continue
                    if not mid or mid in router_ids:
                        continue
                    parsed_models.append(
                        {
                            "id": mid,
                            "owned_by": owner,
                            "category": "provider-model",
                            "description": f"{owner} • via FreeLLMAPI",
                        }
                    )

            parsed_models.sort(key=lambda m: (m["owned_by"].lower(), m["id"].lower()))
            self._cached_models = parsed_models
            self._last_sync_ts = time.time()

            return {
                "online": True,
                "authenticated": True,
                "has_key": has_key,
                "base_url": self.api_base_url,
                "dashboard_url": self.dashboard_url,
                "status": f"ok ({len(parsed_models)} models synced)",
                "routing_models": SMART_ROUTING_MODELS,
                "models": parsed_models,
                "all_model_ids": [m["id"] for m in SMART_ROUTING_MODELS]
                + [m["id"] for m in parsed_models],
                "error": None,
            }
        except Exception as exc:
            return {
                "online": online,
                "authenticated": False,
                "has_key": has_key,
                "base_url": self.api_base_url,
                "dashboard_url": self.dashboard_url,
                "status": "error",
                "routing_models": SMART_ROUTING_MODELS,
                "models": self._cached_models,
                "all_model_ids": [m["id"] for m in SMART_ROUTING_MODELS]
                + [m["id"] for m in self._cached_models],
                "error": str(exc),
            }

    def _detect_docker_compose_cmd(self) -> list[str] | None:
        docker_bin = shutil.which("docker")
        if docker_bin:
            probe = subprocess.run(
                [docker_bin, "compose", "version"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
            if probe.returncode == 0:
                return [docker_bin, "compose"]
        dc_bin = shutil.which("docker-compose")
        if dc_bin:
            return [dc_bin]
        return None

    def _start_sync_strategy(self) -> tuple[bool, str, str]:
        """Attempt auto-detected local startup methods in priority order.

        Returns (attempted_ok, method_name, detail).
        """
        port = str(_extract_port())

        # 1) Explicit user startup command in .env / settings
        if settings.freellmapi_start_cmd.strip():
            cmd = settings.freellmapi_start_cmd.strip()
            env = {**os.environ, "PORT": port}
            self._spawned_proc = subprocess.Popen(
                cmd,
                shell=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                env=env,
            )
            return True, "custom_cmd", f"Launched custom command: {cmd}"

        # 2) Existing local FreeLLMAPI directory (default ~/freellmapi)
        candidate_dirs = [
            Path(os.path.expanduser(settings.freellmapi_dir or "~/freellmapi")),
            Path.home() / "freellmapi",
            Path.home() / "Projects" / "freellmapi",
        ]
        compose_cmd = self._detect_docker_compose_cmd()

        for cdir in candidate_dirs:
            if not cdir.is_dir():
                continue
            for compose_file in ("docker-compose.yml", "docker-compose.yaml", "compose.yml"):
                cf = cdir / compose_file
                if cf.is_file() and compose_cmd:
                    res = subprocess.run(
                        [*compose_cmd, "-f", str(cf), "up", "-d"],
                        cwd=str(cdir),
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    if res.returncode == 0:
                        return True, "local_dir_docker_compose", f"Started via {cf}"
            if (cdir / "package.json").is_file() and shutil.which("npm"):
                env = {**os.environ, "PORT": port}
                self._spawned_proc = subprocess.Popen(
                    ["npm", "start"],
                    cwd=str(cdir),
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    env=env,
                )
                return True, "local_dir_npm", f"Started Node server in {cdir}"

        # 3) Existing Docker container named 'freellmapi' (or using freellmapi image)
        docker_bin = shutil.which("docker")
        if docker_bin:
            ps = subprocess.run(
                [docker_bin, "ps", "-a", "--format", "{{.Names}} {{.Image}}"],
                capture_output=True,
                text=True,
                check=False,
            )
            if ps.returncode == 0:
                for line in ps.stdout.splitlines():
                    parts = line.strip().split(maxsplit=1)
                    if not parts:
                        continue
                    cname = parts[0]
                    cimage = parts[1] if len(parts) > 1 else ""
                    if "freellmapi" in cname.lower() or "freellmapi" in cimage.lower():
                        res = subprocess.run(
                            [docker_bin, "start", cname],
                            capture_output=True,
                            text=True,
                            check=False,
                        )
                        if res.returncode == 0:
                            return True, "docker_existing_container", f"Started container '{cname}'"

        # 4) Managed project fallback Docker Compose
        if compose_cmd and MANAGED_COMPOSE_PATH.is_file():
            enc_key = _ensure_managed_encryption_key()
            env = {
                **os.environ,
                "ENCRYPTION_KEY": enc_key,
                "FREELLMAPI_PORT": port,
            }
            res = subprocess.run(
                [*compose_cmd, "-f", str(MANAGED_COMPOSE_PATH), "up", "-d"],
                cwd=str(MANAGED_COMPOSE_PATH.parent),
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            if res.returncode == 0:
                return True, "managed_docker_compose", f"Started managed container on port {port}"
            return (
                False,
                "managed_docker_compose",
                (res.stderr or res.stdout or "Docker compose failed").strip()[:300],
            )

        return (
            False,
            "not_found",
            "Could not find Docker or a local FreeLLMAPI installation. Configure FREELLMAPI_DIR or FREELLMAPI_START_CMD.",
        )

    async def ensure_running(self, wait_seconds: float = 18.0) -> dict[str, Any]:
        """Ensure local FreeLLMAPI is running, wait for readiness, and discover available LLMs."""
        online, _ = await self.check_health()
        if online:
            catalog = await self.fetch_models(force_refresh=True)
            return {
                "started": True,
                "already_running": True,
                "method": "already_running",
                "detail": "FreeLLMAPI already active locally.",
                **catalog,
            }

        ok, method, detail = await asyncio.to_thread(self._start_sync_strategy)
        self._last_start_method = method
        if not ok:
            return {
                "started": False,
                "already_running": False,
                "online": False,
                "method": method,
                "detail": detail,
                "routing_models": SMART_ROUTING_MODELS,
                "models": [],
                "all_model_ids": [m["id"] for m in SMART_ROUTING_MODELS],
                "error": detail,
            }

        deadline = time.monotonic() + wait_seconds
        while time.monotonic() < deadline:
            is_up, _ = await self.check_health(timeout=1.5)
            if is_up:
                catalog = await self.fetch_models(force_refresh=True)
                return {
                    "started": True,
                    "already_running": False,
                    "method": method,
                    "detail": detail,
                    **catalog,
                }
            await asyncio.sleep(0.8)

        return {
            "started": False,
            "already_running": False,
            "online": False,
            "method": method,
            "detail": f"{detail} (timed out waiting for {self.dashboard_url})",
            "routing_models": SMART_ROUTING_MODELS,
            "models": [],
            "all_model_ids": [m["id"] for m in SMART_ROUTING_MODELS],
            "error": f"FreeLLMAPI launched via {method} but did not respond within {int(wait_seconds)}s.",
        }


freellmapi_manager = FreeLLMAPIManager()
