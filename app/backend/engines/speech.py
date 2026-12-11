"""Local & Hybrid Speech Engine (Faster-Whisper STT, Groq Whisper BYOK, Edge-TTS, Question Detector)."""

from __future__ import annotations

import asyncio
import io
import logging
import re
import tempfile
from pathlib import Path
from typing import Any

import httpx

from backend.config import CACHE_DIR, settings

logger = logging.getLogger(__name__)

# Bilingual interview question/prompt patterns for Live Copilot auto-triggering
QUESTION_PATTERNS = [
    r"\?\s*$",
    # Portuguese interview triggers
    r"\b(?:me\s+conte|conte-me|fale\s+(?:um\s+pouco\s+)?sobre|como\s+voc[êe]|qual\s+(?:foi|é|seria)|quais\s+(?:foram|s[ãa]o)|por\s+que|explique|descreva|o\s+que\s+voc[êe]|voc[êe]\s+j[áa]\s+(?:trabalhou|teve|lidou|usou)|como\s+funciona|qual\s+a\s+diferen[çc]a|d[êe]\s+um\s+exemplo|imagine\s+que)\b",
    # English interview triggers
    r"\b(?:tell\s+me\s+about|walk\s+me\s+through|can\s+you\s+(?:explain|describe|share|tell)|how\s+(?:would|did|do)\s+you|what\s+(?:is|are|was|were|would)|why\s+(?:did|do|are|would)|describe\s+a\s+time|give\s+me\s+an\s+example|have\s+you\s+ever|how\s+does|what(?:'s|\s+is)\s+the\s+difference|design\s+a)\b",
]
QUESTION_RE = re.compile("|".join(QUESTION_PATTERNS), re.IGNORECASE)

VOICE_MAP = {
    "pt-BR": {
        "balanced": "pt-BR-AntonioNeural",
        "friendly": "pt-BR-FranciscaNeural",
        "rigorous": "pt-BR-AntonioNeural",
    },
    "en-US": {
        "balanced": "en-US-AndrewNeural",
        "friendly": "en-US-AvaNeural",
        "rigorous": "en-US-BrianNeural",
    },
}


def is_interview_question(text: str) -> bool:
    """Detect whether a spoken transcript segment contains an interview question/prompt."""
    cleaned = (text or "").strip()
    if len(cleaned) < 12:
        return False
    return bool(QUESTION_RE.search(cleaned))


class SpeechEngine:
    """Handles STT (Faster-Whisper local int8 / Groq Whisper) and TTS (Edge-TTS)."""

    def __init__(self) -> None:
        self._whisper_model: Any = None
        self._whisper_loaded_name: str = ""

    def _load_whisper(self) -> Any:
        if self._whisper_model is not None and self._whisper_loaded_name == settings.whisper_model:
            return self._whisper_model
        from faster_whisper import WhisperModel

        cache_dir = CACHE_DIR / "whisper"
        cache_dir.mkdir(parents=True, exist_ok=True)
        self._whisper_model = WhisperModel(
            settings.whisper_model,
            device="cpu",
            compute_type=settings.whisper_compute_type,
            download_root=str(cache_dir),
            cpu_threads=4,
        )
        self._whisper_loaded_name = settings.whisper_model
        return self._whisper_model

    async def _transcribe_groq(self, audio_bytes: bytes, filename: str, language: str) -> str:
        lang_code = "pt" if language.lower().startswith("pt") else "en"
        async with httpx.AsyncClient(timeout=httpx.Timeout(30.0, connect=6.0)) as client:
            resp = await client.post(
                "https://api.groq.com/openai/v1/audio/transcriptions",
                headers={"Authorization": f"Bearer {settings.groq_api_key}"},
                data={"model": "whisper-large-v3-turbo", "language": lang_code},
                files={"file": (filename, audio_bytes, "audio/webm")},
            )
            if resp.status_code >= 400:
                raise RuntimeError(f"Groq Whisper HTTP {resp.status_code}: {resp.text[:200]}")
            return (resp.json().get("text") or "").strip()

    async def _transcribe_local_whisper(
        self,
        audio_bytes: bytes,
        filename: str,
        language: str,
    ) -> str:
        lang_code = "pt" if language.lower().startswith("pt") else "en"
        suffix = Path(filename).suffix or ".webm"

        def _run() -> str:
            model = self._load_whisper()
            with tempfile.NamedTemporaryFile(suffix=suffix, delete=True) as tmp:
                tmp.write(audio_bytes)
                tmp.flush()
                segments, _info = model.transcribe(
                    tmp.name,
                    language=lang_code,
                    beam_size=2,
                    vad_filter=True,
                    vad_parameters={"min_silence_duration_ms": 350},
                )
                return " ".join(seg.text.strip() for seg in segments if seg.text.strip()).strip()

        return await asyncio.to_thread(_run)

    async def transcribe(
        self,
        audio_bytes: bytes,
        filename: str = "chunk.webm",
        language: str = "pt-BR",
    ) -> dict[str, Any]:
        """Transcribe audio using configured STT provider with seamless fallback."""
        if not audio_bytes or len(audio_bytes) < 500:
            return {"text": "", "provider": "none", "is_question": False}

        # Prefer Groq Whisper if explicitly chosen or in auto mode with Groq key configured
        if settings.groq_api_key and settings.stt_provider in ("groq", "auto"):
            try:
                text = await self._transcribe_groq(audio_bytes, filename, language)
                return {
                    "text": text,
                    "provider": "groq:whisper-large-v3-turbo",
                    "is_question": is_interview_question(text),
                }
            except Exception as exc:
                logger.warning("Groq Whisper failed, trying local faster-whisper: %s", exc)

        if settings.stt_provider != "browser":
            try:
                text = await self._transcribe_local_whisper(audio_bytes, filename, language)
                return {
                    "text": text,
                    "provider": f"faster-whisper:{settings.whisper_model}",
                    "is_question": is_interview_question(text),
                }
            except Exception as exc:
                logger.warning("Local faster-whisper error: %s", exc)
                return {
                    "text": "",
                    "provider": "browser-fallback",
                    "is_question": False,
                    "error": str(exc),
                }

        return {"text": "", "provider": "browser", "is_question": False}

    async def synthesize_tts(
        self,
        text: str,
        language: str = "pt-BR",
        style: str = "balanced",
    ) -> tuple[bytes | None, str]:
        """Synthesize natural neural voice MP3 bytes using edge-tts."""
        cleaned = re.sub(r"[#*`>_~]", "", text or "").strip()
        if not cleaned or settings.tts_provider == "browser":
            return None, "browser"

        lang_key = "pt-BR" if language.lower().startswith("pt") else "en-US"
        voice = VOICE_MAP[lang_key].get(style, VOICE_MAP[lang_key]["balanced"])
        try:
            import edge_tts

            communicate = edge_tts.Communicate(cleaned[:1400], voice=voice)
            buf = io.BytesIO()
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    buf.write(chunk["data"])
            audio = buf.getvalue()
            return (audio, voice) if audio else (None, "browser")
        except Exception as exc:
            logger.warning("edge-tts unavailable (offline or blocked), using browser TTS: %s", exc)
            return None, "browser"


speech_engine = SpeechEngine()
