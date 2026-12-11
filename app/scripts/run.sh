#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"

cd "$APP_DIR"

if [ ! -d ".venv" ]; then
  echo ">>> [1/4] Creating Python 3.12 virtual environment via uv..."
  uv sync --python 3.12 --extra local-ml --extra frontend --extra dev
fi

if [ ! -f ".venv/bin/node" ]; then
  echo ">>> [2/4] Installing virtualized Node.js 22 LTS into .venv via nodeenv..."
  uv run nodeenv -p --node=22.14.0
fi

if [ ! -d "frontend/dist" ] || [ -n "$(find frontend/src -newer frontend/dist/index.html -print -quit 2>/dev/null)" ]; then
  echo ">>> [3/4] Installing frontend dependencies and building React UI..."
  if [ ! -d "frontend/node_modules" ]; then
    uv run npm --prefix frontend install
  fi
  uv run npm --prefix frontend run build
fi

echo ">>> [4/4] Bootstrapping local FreeLLMAPI & discovering available LLMs..."
uv run python scripts/bootstrap_freellmapi.py

echo ""
echo ">>> Starting AdaptCV & Interview AI on http://${APP_HOST:-127.0.0.1}:${APP_PORT:-8000}"
exec uv run uvicorn backend.main:app --host "${APP_HOST:-127.0.0.1}" --port "${APP_PORT:-8000}" --reload
