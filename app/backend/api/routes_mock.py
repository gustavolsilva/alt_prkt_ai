"""Mock Interview API Routes (Sessions, SSE Streaming Replies, Audio STT, Neural TTS, Scorecard)."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from backend.db.database import db
from backend.engines.speech import speech_engine
from backend.services.mock_service import (
    finish_and_score_mock,
    start_mock_session,
    stream_mock_reply,
)

router = APIRouter(prefix="/api/mock", tags=["mock-interview"])


class MockStartRequest(BaseModel):
    role_title: str
    company: str = ""
    interview_type: str = "behavioral"
    seniority: str = "mid"
    interviewer_style: str = "balanced"
    language: str = "pt-BR"
    resume_id: str | None = None
    job_id: str | None = None
    resume_text: str = ""
    job_description: str = ""


class MockReplyRequest(BaseModel):
    answer: str
    code: str = ""
    code_language: str = "python"


class TTSRequest(BaseModel):
    text: str
    language: str = "pt-BR"
    style: str = "balanced"


@router.get("/sessions")
async def list_sessions() -> list[dict[str, Any]]:
    return await db.list_mock_sessions()


@router.post("/sessions")
async def create_session(req: MockStartRequest) -> dict[str, Any]:
    return await start_mock_session(**req.model_dump())


@router.get("/sessions/{session_id}")
async def get_session(session_id: str) -> dict[str, Any]:
    session = await db.get_mock_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Mock session not found")
    return session


@router.delete("/sessions/{session_id}")
async def delete_session(session_id: str) -> dict[str, bool]:
    ok = await db.delete_mock_session(session_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Mock session not found")
    return {"deleted": True}


@router.post("/sessions/{session_id}/reply")
async def reply_stream(session_id: str, req: MockReplyRequest) -> EventSourceResponse:
    async def event_gen():
        async for ev in stream_mock_reply(
            session_id=session_id,
            candidate_answer=req.answer,
            code_submission=req.code,
            code_language=req.code_language,
        ):
            yield {"event": ev.get("type", "message"), "data": json.dumps(ev, ensure_ascii=False)}

    return EventSourceResponse(event_gen())


@router.post("/sessions/{session_id}/finish")
async def finish_session(session_id: str) -> dict[str, Any]:
    updated = await finish_and_score_mock(session_id)
    if not updated:
        raise HTTPException(status_code=404, detail="Mock session not found")
    return updated


@router.post("/transcribe")
async def transcribe_audio(
    audio: UploadFile = File(...),
    language: str = Form("pt-BR"),
) -> dict[str, Any]:
    data = await audio.read()
    return await speech_engine.transcribe(
        audio_bytes=data,
        filename=audio.filename or "recording.webm",
        language=language,
    )


@router.post("/tts")
async def synthesize_speech(req: TTSRequest) -> Response:
    audio_bytes, voice = await speech_engine.synthesize_tts(
        text=req.text,
        language=req.language,
        style=req.style,
    )
    if not audio_bytes:
        raise HTTPException(
            status_code=503,
            detail="Neural TTS unavailable offline; use browser Web Speech Synthesis fallback.",
        )
    return Response(
        content=audio_bytes,
        media_type="audio/mpeg",
        headers={"X-TTS-Voice": voice},
    )
