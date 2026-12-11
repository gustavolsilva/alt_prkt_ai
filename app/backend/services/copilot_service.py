"""Real-Time Live Interview Copilot Service (RAG Story Injection, Streaming, Coding/Vision, Debrief)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

from backend.core.ai_router import ai_router
from backend.core.prompts import copilot_summary_prompts, live_copilot_prompts
from backend.db.database import db, utc_now
from backend.engines.embeddings import embeddings_engine
from backend.engines.speech import is_interview_question


async def _session_rag_context(
    session: dict[str, Any],
    question: str,
) -> tuple[str, str, str, list[dict[str, Any]]]:
    resume_text = ""
    job_description = ""
    if session.get("resume_id"):
        res = await db.get_resume(session["resume_id"])
        if res:
            resume_text = res["raw_text"]
    if session.get("job_id"):
        job = await db.get_job(session["job_id"])
        if job:
            job_description = job["description"]

    stories = await db.list_stories()
    matched = embeddings_engine.retrieve_relevant_stories(question, stories, top_k=3)
    matched_str = "\n".join(
        f"- [{s['relevance_score']}% match] {s['title']} ({s['category']}): "
        f"S: {s['situation']} | T: {s['task']} | A: {s['action']} | R: {s['result']} ({s['metrics']})"
        for s in matched
        if s.get("relevance_score", 0) >= 15
    )
    return resume_text, job_description, matched_str, matched


def _offline_copilot_fallback(
    question: str,
    mode: str,
    language: str,
    matched_stories: list[dict[str, Any]],
) -> str:
    is_pt = language.lower().startswith("pt")
    story_block = ""
    if matched_stories:
        top = matched_stories[0]
        story_block = (
            f"\n\n**Case relevante do seu Story Bank ({top['title']}):**\n"
            f"- **Situação/Tarefa:** {top['situation']} {top['task']}\n"
            f"- **Ação:** {top['action']}\n"
            f"- **Resultado:** {top['result']} {top['metrics']}"
            if is_pt
            else f"\n\n**Matched Case from Your Story Bank ({top['title']}):**\n"
            f"- **Situation/Task:** {top['situation']} {top['task']}\n"
            f"- **Action:** {top['action']}\n"
            f"- **Result:** {top['result']} {top['metrics']}"
        )

    if is_pt:
        return (
            f"**Gancho direto:** Boa pergunta — na minha experiência prática, abordo esse ponto combinando diagnóstico objetivo e foco em impacto mensurável.\n\n"
            f"- **Contexto:** Conecte `{question[:90]}` com o projeto mais recente do seu currículo.\n"
            f"- **Sua Ação (em 1ª pessoa):** Explique a decisão técnica/estratégica que *você* tomou e os trade-offs avaliados.\n"
            f"- **Métrica:** Traga 1 número concreto (%, tempo reduzido, escala ou receita).\n"
            f"- **Fechamento:** Mostre como isso se aplica diretamente aos desafios desta vaga."
            f"{story_block}\n\n"
            f"> *Modo offline: conecte o Ollama (`qwen2.5:3b`) ou uma chave Groq/Gemini na Central de IA para respostas ao vivo sob medida em streaming.*"
        )
    return (
        f"**Direct Hook:** Great question — in my experience, I approach this by pairing clear diagnosis with measurable execution.\n\n"
        f"- **Context:** Anchor `{question[:90]}` to your most relevant recent project.\n"
        f"- **Your Action ('I' not 'we'):** Highlight the decision *you* drove and key trade-offs.\n"
        f"- **Metric:** Drop one concrete number (%, latency, revenue, or scale).\n"
        f"- **Tie-Back:** Connect the takeaway directly to this team's goals."
        f"{story_block}\n\n"
        f"> *Offline mode: connect local Ollama (`qwen2.5:3b`) or Groq/Gemini in AI Hub for tailored real-time streaming answers.*"
    )


async def append_transcript_entry(
    session_id: str,
    text: str,
    speaker: str = "interviewer",
) -> dict[str, Any] | None:
    session = await db.get_copilot_session(session_id)
    if not session:
        return None
    entry = {
        "speaker": speaker,
        "text": text.strip(),
        "is_question": speaker == "interviewer" and is_interview_question(text),
        "timestamp": utc_now(),
    }
    transcript = list(session["transcript"])
    transcript.append(entry)
    await db.update_copilot_session(session_id, transcript=transcript)
    return entry


async def stream_copilot_answer(
    session_id: str,
    question: str,
    mode: str = "bullets",
    code_context: str = "",
) -> AsyncIterator[dict[str, Any]]:
    session = await db.get_copilot_session(session_id)
    if not session:
        yield {"type": "error", "error": "Copilot session not found."}
        return

    resume_text, job_description, matched_str, matched_stories = await _session_rag_context(
        session, question
    )
    recent_transcript = "\n".join(
        f"[{t.get('speaker', 'interviewer')}]: {t.get('text', '')}"
        for t in session["transcript"][-10:]
    )

    messages = live_copilot_prompts(
        question=question,
        mode=mode,
        language=session["language"],
        role_title=session["role_title"],
        company=session["company"],
        resume_text=resume_text,
        job_description=job_description,
        recent_transcript=recent_transcript,
        matched_stories=matched_str,
        code_context=code_context,
    )

    yield {
        "type": "stories",
        "stories": [
            {"id": s["id"], "title": s["title"], "relevance_score": s["relevance_score"]}
            for s in matched_stories
            if s.get("relevance_score", 0) >= 15
        ],
    }

    collected: list[str] = []
    provider = "offline-copilot"
    model = "heuristic"
    latency_ms = 0
    had_error = False

    async for event in ai_router.stream_complete(
        messages=messages,
        profile="fast",
        temperature=0.35,
        max_tokens=1100,
    ):
        etype = event.get("type")
        if etype == "meta":
            provider = event.get("provider", provider)
            model = event.get("model", model)
            yield event
        elif etype == "token":
            collected.append(event.get("text", ""))
            yield event
        elif etype == "done":
            latency_ms = event.get("latency_ms", 0)
        elif etype == "error":
            had_error = True

    answer_text = "".join(collected).strip()
    if had_error or not answer_text:
        answer_text = _offline_copilot_fallback(
            question, mode, session["language"], matched_stories
        )
        yield {"type": "meta", "provider": "offline-copilot", "model": "fallback"}
        yield {"type": "token", "text": answer_text}

    suggestions = list(session["suggestions"])
    suggestions.append(
        {
            "question": question,
            "mode": mode,
            "answer": answer_text,
            "provider": provider,
            "model": model,
            "latency_ms": latency_ms,
            "timestamp": utc_now(),
        }
    )
    await db.update_copilot_session(session_id, suggestions=suggestions)
    yield {
        "type": "done",
        "full_text": answer_text,
        "provider": provider,
        "model": model,
        "latency_ms": latency_ms,
    }


async def analyze_screen_or_code(
    session_id: str,
    prompt_text: str = "",
    code_text: str = "",
    image_base64: str = "",
    language: str = "pt-BR",
) -> dict[str, Any]:
    """Analyze a coding challenge, architecture diagram, or pasted screenshot during live interview."""
    session = await db.get_copilot_session(session_id)
    lang = session["language"] if session else language
    is_pt = lang.lower().startswith("pt")
    lang_name = "Português do Brasil (PT-BR)" if is_pt else "English"

    system = (
        f"You are a Staff Engineer Live Technical Interview Copilot responding in {lang_name}. "
        f"Provide: 1) Quick Approach / Intuition, 2) Clean Optimal Solution (code or architecture), "
        f"3) Time & Space Complexity (or Scalability Trade-offs), 4) Key Edge Cases to mention out loud."
    )

    if image_base64:
        # OpenAI-compatible multimodal message (supported by Ollama qwen2.5vl/llava, Gemini, OpenAI, OpenRouter)
        data_url = (
            image_base64
            if image_base64.startswith("data:")
            else f"data:image/png;base64,{image_base64}"
        )
        user_content: Any = [
            {
                "type": "text",
                "text": prompt_text
                or (
                    "Analise esta captura de tela de entrevista técnica/código e forneça a melhor solução explicada passo a passo."
                    if is_pt
                    else "Analyze this technical interview / coding screenshot and provide the optimal step-by-step solution."
                ),
            },
            {"type": "image_url", "image_url": {"url": data_url}},
        ]
        ai_resp = await ai_router.complete(
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user_content},
            ],
            profile="vision",
            temperature=0.2,
            max_tokens=1800,
        )
    else:
        user_text = f"{prompt_text}\n\n```\n{code_text}\n```".strip()
        ai_resp = await ai_router.complete(
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user_text},
            ],
            profile="deep",
            temperature=0.2,
            max_tokens=1800,
        )

    answer = ai_resp.content or (
        "Não foi possível conectar a um modelo de visão/código. Configure o Ollama (ex: `qwen2.5vl:3b` / `qwen2.5:7b`) ou Gemini/Groq BYOK na Central de IA."
        if is_pt
        else "No code/vision LLM reachable. Configure local Ollama (e.g., `qwen2.5vl:3b` / `qwen2.5:7b`) or Gemini/Groq BYOK in AI Hub."
    )

    if session:
        suggestions = list(session["suggestions"])
        suggestions.append(
            {
                "question": prompt_text or ("Análise de Código / Tela" if is_pt else "Code / Screen Analysis"),
                "mode": "technical",
                "answer": answer,
                "provider": ai_resp.provider,
                "model": ai_resp.model,
                "latency_ms": ai_resp.latency_ms,
                "timestamp": utc_now(),
            }
        )
        await db.update_copilot_session(session_id, suggestions=suggestions)

    return {
        "ok": bool(ai_resp.content),
        "answer": answer,
        "provider": ai_resp.provider,
        "model": ai_resp.model,
        "latency_ms": ai_resp.latency_ms,
        "error": ai_resp.error if not ai_resp.content else None,
    }


async def end_and_summarize_copilot(session_id: str) -> dict[str, Any] | None:
    session = await db.get_copilot_session(session_id)
    if not session:
        return None
    prompts = copilot_summary_prompts(
        role_title=session["role_title"],
        company=session["company"],
        language=session["language"],
        transcript=session["transcript"],
        suggestions=session["suggestions"],
    )
    parsed, ai_resp = await ai_router.complete_json(prompts, profile="deep", max_tokens=1600)
    is_pt = session["language"].lower().startswith("pt")

    summary = parsed or {
        "key_topics": [s["question"][:90] for s in session["suggestions"][:6]],
        "questions_asked": [s["question"] for s in session["suggestions"]],
        "action_items": [
            "Revisar as perguntas técnicas discutidas e salvar novos cases no Story Bank."
            if is_pt
            else "Review the technical questions discussed and save strong stories to your Story Bank."
        ],
        "thank_you_email": (
            f"Olá,\n\nMuito obrigado pela conversa de hoje sobre a vaga de {session['role_title'] or 'atuação'} na {session['company'] or 'empresa'}. "
            "Fiquei ainda mais animado com os desafios discutidos e à disposição para os próximos passos!\n\nAbraços,"
            if is_pt
            else f"Hi,\n\nThank you so much for speaking with me today about the {session['role_title'] or 'open'} role at {session['company'] or 'your team'}. "
            "I am even more excited about the challenges ahead and look forward to the next steps!\n\nBest regards,"
        ),
    }
    summary["ai_meta"] = {
        "provider": ai_resp.provider,
        "model": ai_resp.model,
        "used_ai": parsed is not None,
    }
    return await db.update_copilot_session(session_id, summary=summary, status="completed")
