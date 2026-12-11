#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"

echo "=== AdaptCV & Interview AI — Local Embedded AI Setup ==="
echo ""

if ! command -v ollama >/dev/null 2>&1; then
  echo "[1/3] Ollama not detected."
  echo "      Install locally with: curl -fsSL https://ollama.com/install.sh | sh"
  echo "      Or configure a BYOK key (Groq / Gemini / OpenRouter) inside AI Engine Hub."
else
  echo "[1/3] Ollama detected! Pulling recommended CPU-friendly bilingual models..."
  ollama pull qwen2.5:3b
  ollama pull qwen2.5:7b
  echo "      (Optional for screenshot vision: ollama pull qwen2.5vl:3b)"
fi

echo ""
echo "[2/3] Warming up local multilingual ONNX embeddings (intfloat/multilingual-e5-small)..."
cd "$APP_DIR"
uv run python -c "from backend.engines.embeddings import embeddings_engine; print(embeddings_engine.warmup_fastembed())"

echo ""
echo "[3/3] Checking Faster-Whisper STT availability..."
uv run python -c "import faster_whisper; print('faster-whisper ready:', faster_whisper.__version__)"
echo ""
echo "Done! Launch with: ./app/scripts/run.sh"
