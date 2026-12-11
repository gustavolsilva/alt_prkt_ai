"""Live Interview Copilot Routes (REST, SSE Streaming, Vision/Code Analysis & Real-Time Audio WebSocket)."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from backend.db.database import db
from backend.engines.speech import speech_engine
from backend.services.copilot_service import (
    analyze_screen_or_code,
    append_transcript_entry,
    end_and_summarize_copilot,
    stream_copilot_answer,
)

router = APIRouter(prefix="/api/copilot", tags=["live-copilot"])


class CopilotCreateRequest(BaseModel):
    title: str = ""
    role_title: str = ""
    company: str = ""
    language: str = "pt-BR"
    resume_id: str | None = None
    job_id: str | None = None


class CopilotAskRequest(BaseModel):
    question: str
    mode: str = "bullets"  # bullets | star | technical | followup
    code_context: str = ""


class CopilotTranscriptRequest(BaseModel):
    text: str
    speaker: str = "interviewer"


class CopilotVisionRequest(BaseModel):
    prompt_text: str = ""
    code_text: str = ""
    image_base64: str = ""
    language: str = "pt-BR"


@router.get("/sessions")
async def list_sessions() -> list[dict[str, Any]]:
    return await db.list_copilot_sessions()


@router.post("/sessions")
async def create_session(req: CopilotCreateRequest) -> dict[str, Any]:
    title = req.title.strip() or (
        f"Live: {req.role_title or 'Interview'}" + (f" @ {req.company}" if req.company else "")
    )
    return await db.create_copilot_session(
        title=title,
        role_title=req.role_title,
        company=req.company,
        language=req.language,
        resume_id=req.resume_id,
        job_id=req.job_id,
    )


@router.get("/sessions/{session_id}")
async def get_session(session_id: str) -> dict[str, Any]:
    session = await db.get_copilot_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Copilot session not found")
    return session


@router.post("/sessions/{session_id}/transcript")
async def add_transcript(session_id: str, req: CopilotTranscriptRequest) -> dict[str, Any]:
    entry = await append_transcript_entry(session_id, req.text, req.speaker)
    if not entry:
        raise HTTPException(status_code=404, detail="Copilot session not found")
    return entry


@router.post("/sessions/{session_id}/ask")
async def ask_copilot_sse(session_id: str, req: CopilotAskRequest) -> EventSourceResponse:
    async def event_gen():
        async for ev in stream_copilot_answer(
            session_id=session_id,
            question=req.question,
            mode=req.mode,
            code_context=req.code_context,
        ):
            yield {"event": ev.get("type", "message"), "data": json.dumps(ev, ensure_ascii=False)}

    return EventSourceResponse(event_gen())


@router.post("/sessions/{session_id}/vision")
async def analyze_vision_or_code(session_id: str, req: CopilotVisionRequest) -> dict[str, Any]:
    return await analyze_screen_or_code(
        session_id=session_id,
        prompt_text=req.prompt_text,
        code_text=req.code_text,
        image_base64=req.image_base64,
        language=req.language,
    )


@router.post("/sessions/{session_id}/end")
async def end_session(session_id: str) -> dict[str, Any]:
    updated = await end_and_summarize_copilot(session_id)
    if not updated:
        raise HTTPException(status_code=404, detail="Copilot session not found")
    return updated


@router.websocket("/ws/{session_id}")
async def copilot_realtime_ws(websocket: WebSocket, session_id: str) -> None:
    """Real-time bidirectional Live Copilot channel (audio chunks -> STT -> auto question -> answer stream)."""
    await websocket.accept()
    session = await db.get_copilot_session(session_id)
    if not session:
        await websocket.send_json({"type": "error", "error": "Copilot session not found"})
        await websocket.close()
        return

    current_mode = "bullets"
    auto_trigger = True
    speaker = "interviewer"

    await websocket.send_json(
        {
            "type": "connected",
            "session_id": session_id,
            "language": session["language"],
            "mode": current_mode,
        }
    )

    try:
        while True:
            message = await websocket.receive()
            if message["type"] == "websocket.disconnect":
                break

            # 1) Binary audio chunk from browser MediaRecorder (tab audio or mic)
            if message.get("bytes"):
                audio_bytes: bytes = message["bytes"]
                stt_res = await speech_engine.transcribe(
                    audio_bytes=audio_bytes,
                    filename="live_chunk.webm",
                    language=session["language"],
                )
                text = (stt_res.get("text") or "").strip()
                if text:
                    entry = await append_transcript_entry(session_id, text, speaker=speaker)
                    await websocket.send_json(
                        {
                            "type": "transcript",
                            "entry": entry,
                            "stt_provider": stt_res.get("provider"),
                        }
                    )
                    if auto_trigger and entry and entry.get("is_question"):
                        await websocket.send_json(
                            {"type": "answer_start", "question": text, "mode": current_mode}
                        )
                        async for ev in stream_copilot_answer(
                            session_id=session_id,
                            question=text,
                            mode=current_mode,
                        ):
                            await websocket.send_json({**ev, "type": f"answer_{ev['type']}"})
                continue

            # 2) JSON control messages (manual trigger, browser SpeechRecognition transcript, mode switch)
            raw_text = message.get("text")
            if not raw_text:
                continue
            try:
                payload = json.loads(raw_text)
            except json.JSONDecodeError:
                continue

            action = payload.get("action")
            if action == "config":
                current_mode = payload.get("mode", current_mode)
                auto_trigger = bool(payload.get("auto_trigger", auto_trigger))
                speaker = payload.get("speaker", speaker)
                await websocket.send_json(
                    {
                        "type": "config_ack",
                        "mode": current_mode,
                        "auto_trigger": auto_trigger,
                        "speaker": speaker,
                    }
                )
            elif action == "transcript":
                text = (payload.get("text") or "").strip()
                spk = payload.get("speaker", speaker)
                if text:
                    entry = await append_transcript_entry(session_id, text, speaker=spk)
                    await websocket.send_json({"type": "transcript", "entry": entry})
                    if auto_trigger and entry and entry.get("is_question"):
                        await websocket.send_json(
                            {"type": "answer_start", "question": text, "mode": current_mode}
                        )
                        async for ev in stream_copilot_answer(
                            session_id=session_id,
                            question=text,
                            mode=current_mode,
                        ):
                            await websocket.send_json({**ev, "type": f"answer_{ev['type']}"})
            elif action == "ask":
                question = (payload.get("question") or "").strip()
                mode = payload.get("mode", current_mode)
                code_ctx = payload.get("code_context", "")
                if question:
                    await websocket.send_json(
                        {"type": "answer_start", "question": question, "mode": mode}
                    )
                    async for ev in stream_copilot_answer(
                        session_id=session_id,
                        question=question,
                        mode=mode,
                        code_context=code_ctx,
                    ):
                        await websocket.send_json({**ev, "type": f"answer_{ev['type']}"})
            elif action == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        return
