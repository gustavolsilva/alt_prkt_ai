"""Interactive Bilingual Mock Interview Service (Voice, Text, Coding, Follow-ups, Scorecard)."""

from __future__ import annotations

import re
from collections.abc import AsyncIterator
from typing import Any

from backend.core.ai_router import ai_router
from backend.core.prompts import mock_interviewer_system_prompt, mock_scorecard_prompts
from backend.db.database import db, utc_now
from backend.engines.embeddings import embeddings_engine

OFFLINE_OPENERS: dict[str, dict[str, str]] = {
    "pt-BR": {
        "hr": "Olá! Obrigado por participar desta conversa para a vaga de {role}. Para começarmos, pode me fazer um resumo da sua trajetória recente e explicar o que mais chamou sua atenção nessa oportunidade?",
        "behavioral": "Olá! Vamos iniciar nossa entrevista comportamental para {role}. Me conte sobre um projeto desafiador recente em que você teve protagonismo: qual era o contexto, que decisões você tomou e qual foi o resultado mensurável?",
        "technical": "Olá! Bem-vindo à rodada técnica para {role}. Olhando para o seu histórico, qual foi o problema técnico mais complexo que você diagnosticou e resolveu em produção, e quais trade-offs arquiteturais você precisou balancear?",
        "coding": "Olá! Nesta rodada de live coding para {role}, vamos resolver um problema prático:\n\n**Desafio:** Dado um array de inteiros `nums` e um inteiro `k`, retorne os `k` elementos mais frequentes em complexidade melhor que `O(n log n)`.\n\nAntes de codar, me explique sua abordagem, estruturas de dados escolhidas e casos de borda.",
        "system_design": "Olá! Nesta sessão de System Design para {role}, quero que você projete um **sistema escalável de notificações em tempo real** suportando milhões de usuários. Comece levantando os requisitos funcionais e não-funcionais antes de desenhar os componentes.",
        "case": "Olá! Vamos iniciar o case para {role}. Imagine que o principal indicador de retenção do produto caiu 15% nas últimas 3 semanas. Como você estruturaria o diagnóstico e um plano de ação priorizado?",
    },
    "en-US": {
        "hr": "Hi! Thanks for joining today's screening for the {role} position. To kick things off, could you walk me through your recent background and what excites you most about this role?",
        "behavioral": "Hi! Welcome to our behavioral interview for {role}. Tell me about a high-stakes project where you drove ownership end-to-end — what was the situation, what specific actions did you take, and what measurable impact did you achieve?",
        "technical": "Hi! Welcome to the technical round for {role}. Looking at your experience, what is the hardest production or architectural problem you have solved, and what key engineering trade-offs did you navigate?",
        "coding": "Hi! For this {role} live coding round, let's solve a practical problem:\n\n**Challenge:** Given an integer array `nums` and an integer `k`, return the `k` most frequent elements in better than `O(n log n)` time.\n\nBefore writing code, walk me through your approach, data structures, and edge cases.",
        "system_design": "Hi! In this System Design round for {role}, please design a **scalable real-time notification system** serving millions of users. Start by clarifying functional and non-functional requirements before diving into the architecture.",
        "case": "Hi! Let's jump into our {role} case interview. Suppose our core user retention metric dropped 15% over the past three weeks. How would you structure your root-cause diagnosis and prioritized action plan?",
    },
}

OFFLINE_FOLLOWUPS: dict[str, list[str]] = {
    "pt-BR": [
        "Interessante. Você consegue detalhar qual foi exatamente a sua contribuição individual versus a da equipe, e trazer uma métrica concreta de impacto?",
        "Bom ponto. Se você tivesse que enfrentar uma restrição de prazo ou escala 10x maior nesse cenário, o que mudaria na sua abordagem?",
        "Entendi. Agora pensando no próximo desafio para esta vaga: conte sobre uma situação em que você precisou lidar com conflito técnico ou desalinhamento com stakeholders.",
        "Obrigado pela explicação. Para fecharmos a rodada, qual trade-off você considera mais arriscado nessa solução e como você monitoraria isso em produção?",
    ],
    "en-US": [
        "Interesting. Could you clarify your specific individual contribution versus the broader team's, and share concrete metrics proving the outcome?",
        "Good point. If scale increased 10x or you had half the timeline in that scenario, what trade-offs would you change?",
        "Got it. Shifting gears slightly for this role: tell me about a time you navigated strong disagreement with a stakeholder or teammate.",
        "Thanks for walking through that. To wrap up this area, what is the biggest failure mode or risk in your approach, and how would you mitigate it?",
    ],
}


async def _load_session_context(session: dict[str, Any]) -> tuple[str, str, str]:
    resume_text = session.get("config", {}).get("resume_text", "")
    job_description = session.get("config", {}).get("job_description", "")
    if not resume_text and session.get("resume_id"):
        res = await db.get_resume(session["resume_id"])
        if res:
            resume_text = res["raw_text"]
    if not job_description and session.get("job_id"):
        job = await db.get_job(session["job_id"])
        if job:
            job_description = job["description"]

    stories = await db.list_stories()
    relevant = embeddings_engine.retrieve_relevant_stories(
        f"{session['role_title']} {job_description[:500]}", stories, top_k=3
    )
    stories_str = "\n".join(
        f"- {s['title']} ({s['category']}): S={s['situation']} | A={s['action']} | R={s['result']} {s['metrics']}"
        for s in relevant
    )
    return resume_text, job_description, stories_str


async def start_mock_session(
    role_title: str,
    company: str = "",
    interview_type: str = "behavioral",
    seniority: str = "mid",
    interviewer_style: str = "balanced",
    language: str = "pt-BR",
    resume_id: str | None = None,
    job_id: str | None = None,
    resume_text: str = "",
    job_description: str = "",
) -> dict[str, Any]:
    if resume_id and not resume_text:
        res = await db.get_resume(resume_id)
        if res:
            resume_text = res["raw_text"]
    if job_id and not job_description:
        job = await db.get_job(job_id)
        if job:
            job_description = job["description"]
            company = company or job.get("company", "")

    system_prompt = mock_interviewer_system_prompt(
        role_title=role_title,
        company=company,
        interview_type=interview_type,
        seniority=seniority,
        style=interviewer_style,
        language=language,
        resume_text=resume_text,
        job_description=job_description,
    )
    opener_instruction = (
        "Cumprimente brevemente o candidato pelo perfil e faça a PRIMEIRA pergunta da entrevista agora."
        if language.lower().startswith("pt")
        else "Briefly greet the candidate and ask the FIRST interview question now."
    )
    ai_resp = await ai_router.complete(
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": opener_instruction},
        ],
        profile="fast",
        temperature=0.5,
        max_tokens=450,
    )

    lang_key = "pt-BR" if language.lower().startswith("pt") else "en-US"
    first_question = ai_resp.content or OFFLINE_OPENERS[lang_key].get(
        interview_type, OFFLINE_OPENERS[lang_key]["behavioral"]
    ).format(role=role_title)

    initial_messages = [
        {
            "role": "interviewer",
            "content": first_question,
            "timestamp": utc_now(),
            "provider": ai_resp.provider,
            "model": ai_resp.model,
        }
    ]
    title = f"{role_title}" + (f" @ {company}" if company else "") + f" ({interview_type})"
    session = await db.create_mock_session(
        title=title,
        role_title=role_title,
        company=company,
        interview_type=interview_type,
        seniority=seniority,
        interviewer_style=interviewer_style,
        language=language,
        resume_id=resume_id,
        job_id=job_id,
        config={"resume_text": resume_text[:6000], "job_description": job_description[:4000]},
        messages=initial_messages,
    )
    return session


async def stream_mock_reply(
    session_id: str,
    candidate_answer: str,
    code_submission: str = "",
    code_language: str = "python",
) -> AsyncIterator[dict[str, Any]]:
    session = await db.get_mock_session(session_id)
    if not session:
        yield {"type": "error", "error": "Mock interview session not found."}
        return

    messages = list(session["messages"])
    user_turn: dict[str, Any] = {
        "role": "candidate",
        "content": candidate_answer.strip(),
        "timestamp": utc_now(),
    }
    if code_submission.strip():
        user_turn["code"] = code_submission
        user_turn["code_language"] = code_language
    messages.append(user_turn)
    await db.update_mock_session(session_id, messages=messages)

    resume_text, job_description, stories_str = await _load_session_context(session)
    system_prompt = mock_interviewer_system_prompt(
        role_title=session["role_title"],
        company=session["company"],
        interview_type=session["interview_type"],
        seniority=session["seniority"],
        style=session["interviewer_style"],
        language=session["language"],
        resume_text=resume_text,
        job_description=job_description,
        relevant_stories=stories_str,
    )

    llm_messages: list[dict[str, str]] = [{"role": "system", "content": system_prompt}]
    for msg in messages[-14:]:
        role = "assistant" if msg["role"] == "interviewer" else "user"
        content = msg["content"]
        if msg.get("code"):
            content += f"\n\n[Submitted {msg.get('code_language', 'code')}]:\n```{msg.get('code_language', '')}\n{msg['code']}\n```"
        llm_messages.append({"role": role, "content": content})

    collected: list[str] = []
    provider = "offline-heuristic"
    model = "deterministic"
    had_error = False

    async for event in ai_router.stream_complete(
        messages=llm_messages,
        profile="fast",
        temperature=0.5,
        max_tokens=550,
    ):
        etype = event.get("type")
        if etype == "meta":
            provider = event.get("provider", provider)
            model = event.get("model", model)
            yield event
        elif etype == "token":
            collected.append(event.get("text", ""))
            yield event
        elif etype == "error":
            had_error = True
        elif etype == "done":
            pass

    reply_text = "".join(collected).strip()
    if had_error or not reply_text:
        lang_key = "pt-BR" if session["language"].lower().startswith("pt") else "en-US"
        turn_idx = sum(1 for m in messages if m["role"] == "candidate") - 1
        bank = OFFLINE_FOLLOWUPS[lang_key]
        reply_text = bank[turn_idx % len(bank)]
        yield {"type": "meta", "provider": "offline-coach", "model": "fallback"}
        yield {"type": "token", "text": reply_text}

    messages.append(
        {
            "role": "interviewer",
            "content": reply_text,
            "timestamp": utc_now(),
            "provider": provider,
            "model": model,
        }
    )
    await db.update_mock_session(session_id, messages=messages)
    yield {"type": "done", "full_text": reply_text, "provider": provider, "model": model}


def _offline_scorecard(session: dict[str, Any]) -> dict[str, Any]:
    is_pt = session["language"].lower().startswith("pt")
    candidate_turns = [m for m in session["messages"] if m["role"] == "candidate"]
    word_counts = [len(m["content"].split()) for m in candidate_turns]
    avg_words = sum(word_counts) / max(1, len(word_counts))
    has_numbers = sum(
        1 for m in candidate_turns if re.search(r"\d+\s*(?:%|x|ms|s|k|m|r\$|\$)", m["content"], re.IGNORECASE)
    )
    has_code = any(bool(m.get("code")) for m in candidate_turns)

    clarity = min(90, max(45, int(55 + min(30, avg_words * 0.35))))
    star = min(88, 50 + has_numbers * 14)
    depth = min(88, 55 + (15 if has_code else 0) + min(18, len(candidate_turns) * 5))
    overall = round((clarity + star + depth + 68 + 70) / 5)

    return {
        "overall_score": overall,
        "hiring_signal": "Leaning Hire" if overall >= 68 else "Needs Preparation",
        "summary": (
            f"Avaliação heurística concluída com base em {len(candidate_turns)} resposta(s) (média de {int(avg_words)} palavras). "
            "Conecte o Ollama local ou chave BYOK na Central de IA para avaliação profunda de conteúdo e reescrita personalizada das respostas."
            if is_pt
            else f"Heuristic evaluation completed across {len(candidate_turns)} turn(s) (avg {int(avg_words)} words). "
            "Connect local Ollama or a BYOK key in AI Hub for deep rubric evaluation and upgraded answer rewrites."
        ),
        "dimensions": [
            {
                "name": "Clareza & Comunicação" if is_pt else "Clarity & Communication",
                "score": clarity,
                "feedback": (
                    f"Média de {int(avg_words)} palavras por resposta; busque equilíbrio entre objetividade e contexto."
                    if is_pt
                    else f"Averaged {int(avg_words)} words per answer; aim for crisp structure with enough depth."
                ),
            },
            {
                "name": "Estrutura STAR & Métricas" if is_pt else "STAR Structure & Metrics",
                "score": star,
                "feedback": (
                    f"{has_numbers} resposta(s) incluíram métricas quantitativas."
                    if is_pt
                    else f"{has_numbers} response(s) included quantitative metrics."
                ),
            },
            {
                "name": "Profundidade Técnica / Cargo" if is_pt else "Technical / Role Depth",
                "score": depth,
                "feedback": (
                    "Aprofunde trade-offs, decisões arquiteturais e impacto no negócio."
                    if is_pt
                    else "Highlight trade-offs, architectural decisions, and business outcomes."
                ),
            },
            {
                "name": "Aderência à Vaga" if is_pt else "Job Alignment",
                "score": 68,
                "feedback": "Conecte suas histórias diretamente aos requisitos da descrição da vaga."
                if is_pt
                else "Tie each example explicitly back to the target job requirements.",
            },
            {
                "name": "Fluência & Confiança" if is_pt else "Language & Confidence",
                "score": 70,
                "feedback": "Mantenha postura assertiva em primeira pessoa ('eu liderei', 'eu implementei')."
                if is_pt
                else "Use strong first-person ownership ('I led', 'I designed', 'I delivered').",
            },
        ],
        "strengths": [
            "Participação completa na simulação." if is_pt else "Completed interactive practice turns.",
            "Respostas com boa extensão." if avg_words >= 45 else "Comunicação objetiva.",
        ],
        "gaps": [
            "Incluir mais resultados numéricos (%, tempo, custo, escala)."
            if is_pt
            else "Include more quantified impact metrics (%, latency, cost, scale)."
        ],
        "answer_upgrades": [],
        "next_study_plan": [
            "Cadastre 4–6 cases no Story Bank (STAR) com métricas reais."
            if is_pt
            else "Add 4–6 concrete cases to your STAR Story Bank with real metrics.",
            "Pratique novamente no modo Rigoroso para treinar follow-ups sob pressão."
            if is_pt
            else "Run another session in Rigorous mode to practice pressure follow-ups.",
        ],
    }


async def finish_and_score_mock(session_id: str) -> dict[str, Any] | None:
    session = await db.get_mock_session(session_id)
    if not session:
        return None
    resume_text, job_description, _ = await _load_session_context(session)
    prompts = mock_scorecard_prompts(
        session_meta=session,
        transcript=session["messages"],
        resume_text=resume_text,
        job_description=job_description,
    )
    parsed, ai_resp = await ai_router.complete_json(prompts, profile="deep", max_tokens=2800)
    scorecard = parsed if parsed and "overall_score" in parsed else _offline_scorecard(session)
    scorecard["ai_meta"] = {
        "provider": ai_resp.provider,
        "model": ai_resp.model,
        "latency_ms": ai_resp.latency_ms,
        "used_ai": bool(parsed and "overall_score" in parsed),
    }
    updated = await db.update_mock_session(session_id, status="completed", scorecard=scorecard)
    return updated
