"""CLI bootstrap invoked by app/scripts/run.sh before launching AdaptCV AI.

Starts local FreeLLMAPI (auto-detected or managed Docker Compose), verifies
connectivity on port 3001, uses FREELLMAPI_API_KEY, and lists all discovered LLMs.
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from backend.config import settings
from backend.engines.freellmapi_manager import freellmapi_manager


async def main() -> int:
    print(">>> [FreeLLMAPI] Checking local gateway at", freellmapi_manager.dashboard_url)
    if not settings.freellmapi_auto_start:
        print(">>> [FreeLLMAPI] FREELLMAPI_AUTO_START=false — checking health only.")
        res = await freellmapi_manager.fetch_models(force_refresh=True)
    else:
        res = await freellmapi_manager.ensure_running(wait_seconds=22.0)

    if res.get("online"):
        method = res.get("method", "detected")
        print(f">>> [FreeLLMAPI] ONLINE ({method}) — Dashboard: {res.get('dashboard_url')}")
        if res.get("authenticated"):
            models = res.get("models", [])
            routers = [m["id"] for m in res.get("routing_models", [])]
            print(f">>> [FreeLLMAPI] Authenticated! Routers: {', '.join(routers)}")
            print(f">>> [FreeLLMAPI] Discovered {len(models)} LLM(s) from /v1/models:")
            for m in models[:15]:
                print(f"      - {m['id']} ({m['owned_by']})")
            if len(models) > 15:
                print(f"      ... and {len(models) - 15} more available in the UI selector.")
        else:
            print(
                ">>> [FreeLLMAPI] Gateway is UP, but FREELLMAPI_API_KEY is missing or not yet accepted."
            )
            print(
                f"    1. Open {res.get('dashboard_url')} to copy your unified key (freellmapi-...)"
            )
            print(
                "    2. Paste it in app/.env (FREELLMAPI_API_KEY=...) OR in the AI Hub UI."
            )
    else:
        print(f">>> [FreeLLMAPI] Could not auto-start locally: {res.get('error') or res.get('detail')}")
        print("    App will still launch with local fallbacks (Ollama / Analytical ATS / AI Hub).")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
