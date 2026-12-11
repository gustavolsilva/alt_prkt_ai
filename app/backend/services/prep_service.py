"""Career Preparation Service: Question Bank Generator, Story Bank RAG, and Bilingual Coach."""

from __future__ import annotations

from typing import Any

from backend.core.ai_router import ai_router
from backend.core.prompts import bilingual_coach_prompts, prep_question_bank_prompts
from backend.db.database import db
from backend.engines.embeddings import embeddings_engine


def _curated_offline_questions(
    role_title: str,
    seniority: str,
    language: str,
) -> list[dict[str, Any]]:
    is_pt = language.lower().startswith("pt")
    if is_pt:
        return [
            {
                "category": "behavioral",
                "difficulty": "medium",
                "question": f"Conte sobre o projeto de maior impacto que você conduziu relacionado a {role_title} ({seniority}). O que teria dado errado sem a sua intervenção?",
                "what_they_evaluate": "Senso de dono (ownership), clareza de impacto mensurável e maturidade na tomada de decisão.",
                "pitfalls": "Falar apenas no plural ('nós fizemos') sem deixar clara sua contribuição individual e métricas.",
                "tailored_answer_framework": "Use STAR: Contexto em 2 frases -> Seu objetivo claro -> 2-3 decisões críticas que você liderou -> Resultado numérico (%, custo, tempo, receita).",
            },
            {
                "category": "technical",
                "difficulty": "hard",
                "question": f"Qual foi o trade-off técnico ou estratégico mais difícil que você precisou defender atuando como {role_title}?",
                "what_they_evaluate": "Pensamento sistêmico, capacidade de avaliar prós/contras sob restrições de prazo e negócio.",
                "pitfalls": "Descrever a solução escolhida como perfeita sem reconhecer riscos ou alternativas descartadas.",
                "tailored_answer_framework": "Apresente as 2-3 opções consideradas, os critérios objetivos usados para escolher, como mitigou riscos e o que faria diferente hoje.",
            },
            {
                "category": "leadership",
                "difficulty": "medium",
                "question": "Descreva uma situação em que houve forte discordância técnica ou de prioridade com um stakeholder ou colega. Como você conduziu?",
                "what_they_evaluate": "Comunicação não-defensiva, influência baseada em dados e foco no objetivo da empresa.",
                "pitfalls": "Culpar o outro lado ou parecer passivo demais sem defender seu ponto com evidências.",
                "tailored_answer_framework": "Mostre escuta ativa -> alinhamento no objetivo comum -> dados/experimento usado -> resolução colaborativa e aprendizado.",
            },
            {
                "category": "culture",
                "difficulty": "easy",
                "question": f"Por que esta posição de {role_title} faz sentido para o seu próximo passo de carreira agora?",
                "what_they_evaluate": "Motivação genuína, pesquisa sobre o negócio e retenção de médio/longo prazo.",
                "pitfalls": "Respostas genéricas que serviriam para qualquer empresa.",
                "tailored_answer_framework": "Conecte 1 ponto forte do seu currículo + 1 desafio específico da vaga + onde você quer gerar valor nos primeiros 90 dias.",
            },
            {
                "category": "technical",
                "difficulty": "hard",
                "question": "Conte sobre uma falha crítica, incidente ou meta não batida sob sua responsabilidade. Como você reagiu e evitou recorrência?",
                "what_they_evaluate": "Humildade intelectual, velocidade de resposta e criação de processos/salvaguardas duradouras.",
                "pitfalls": "Escolher um 'falso defeito' ou terceirizar a culpa.",
                "tailored_answer_framework": "Assuma responsabilidade -> contenção imediata -> análise de causa raiz (post-mortem) -> mudança estrutural implementada.",
            },
        ]
    return [
        {
            "category": "behavioral",
            "difficulty": "medium",
            "question": f"Tell me about the highest-impact project you owned as a {role_title} ({seniority}). What would have failed without your involvement?",
            "what_they_evaluate": "End-to-end ownership, measurable business impact, and senior judgment.",
            "pitfalls": "Using 'we' everywhere without isolating your specific decisions and quantified outcome.",
            "tailored_answer_framework": "Use STAR: 2-sentence context -> your explicit mandate -> 2-3 decisive actions -> quantified result (%, $, latency, growth).",
        },
        {
            "category": "technical",
            "difficulty": "hard",
            "question": f"Walk me through the hardest technical or strategic trade-off you had to defend for a {role_title} initiative.",
            "what_they_evaluate": "Systems thinking, ability to navigate ambiguity and constraints pragmatically.",
            "pitfalls": "Presenting only the winning choice without articulating rejected alternatives and risks.",
            "tailored_answer_framework": "Outline options A/B/C -> decision criteria -> risk mitigation -> outcome & hindsight learnings.",
        },
        {
            "category": "leadership",
            "difficulty": "medium",
            "question": "Describe a time you had a significant disagreement with a stakeholder or peer. How did you resolve it?",
            "what_they_evaluate": "Data-driven influence, empathy, and low-ego collaboration.",
            "pitfalls": "Sounding combative or blaming the other party.",
            "tailored_answer_framework": "Validate their goal -> anchor on shared customer/business metrics -> propose a fast experiment or clear rubric -> share the result.",
        },
        {
            "category": "culture",
            "difficulty": "easy",
            "question": f"Why is this {role_title} role the right next step in your career right now?",
            "what_they_evaluate": "Authentic motivation, preparation, and long-term trajectory fit.",
            "pitfalls": "Generic flattery that could apply to any employer.",
            "tailored_answer_framework": "Link your proven spike + the company's specific mission/stage + value you'll deliver in the first 90 days.",
        },
        {
            "category": "technical",
            "difficulty": "hard",
            "question": "Tell me about a major mistake, outage, or missed goal you were responsible for. What changed afterward?",
            "what_they_evaluate": "Accountability, crisis composure, and systemic prevention.",
            "pitfalls": "Humble-brags or shifting blame onto teammates.",
            "tailored_answer_framework": "Own it cleanly -> immediate containment -> root-cause post-mortem -> systemic guardrail that prevented recurrence.",
        },
    ]


async def generate_question_bank(
    role_title: str,
    company: str = "",
    seniority: str = "mid",
    language: str = "pt-BR",
    count: int = 8,
    resume_id: str | None = None,
    job_id: str | None = None,
    resume_text: str = "",
    job_description: str = "",
    focus_areas: list[str] | None = None,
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

    messages = prep_question_bank_prompts(
        role_title=role_title,
        company=company,
        seniority=seniority,
        language=language,
        count=max(3, min(count, 15)),
        resume_text=resume_text,
        job_description=job_description,
        focus_areas=focus_areas,
    )
    parsed, ai_resp = await ai_router.complete_json(messages, profile="deep", max_tokens=3200)
    questions = (
        parsed.get("questions")
        if parsed and isinstance(parsed.get("questions"), list) and parsed["questions"]
        else _curated_offline_questions(role_title, seniority, language)
    )
    used_ai = bool(parsed and isinstance(parsed.get("questions"), list) and parsed["questions"])

    saved = await db.save_prep_bank(
        role_title=role_title,
        company=company,
        seniority=seniority,
        language=language,
        items=questions,
    )
    return {
        **saved,
        "used_ai": used_ai,
        "ai_meta": {
            "provider": ai_resp.provider,
            "model": ai_resp.model,
            "latency_ms": ai_resp.latency_ms,
            "error": ai_resp.error if not used_ai else None,
        },
    }


async def match_stories_for_question(question: str, top_k: int = 3) -> list[dict[str, Any]]:
    stories = await db.list_stories()
    return embeddings_engine.retrieve_relevant_stories(question, stories, top_k=top_k)


async def coach_bilingual_answer(
    text: str,
    role_title: str = "",
    direction: str = "pt_to_en",
) -> dict[str, Any]:
    messages = bilingual_coach_prompts(text=text, role_title=role_title, direction=direction)
    parsed, ai_resp = await ai_router.complete_json(messages, profile="deep", max_tokens=1800)
    if parsed and parsed.get("polished_answer"):
        return {
            "ok": True,
            **parsed,
            "ai_meta": {
                "provider": ai_resp.provider,
                "model": ai_resp.model,
                "latency_ms": ai_resp.latency_ms,
            },
        }
    return {
        "ok": False,
        "polished_answer": text,
        "concise_spoken_version": text,
        "false_friends_and_fixes": [],
        "power_vocabulary": [
            "spearheaded", "drove measurable impact", "navigated trade-offs", "cross-functional alignment"
        ]
        if direction == "pt_to_en"
        else ["liderei ponta a ponta", "impacto mensurável", "alinhei stakeholders", "trade-offs arquiteturais"],
        "pronunciation_or_delivery_tips": [
            "Conecte o Ollama local ou chave BYOK na Central de IA para tradução idiomática e coaching detalhado."
        ],
        "ai_meta": {"provider": ai_resp.provider, "error": ai_resp.error},
    }
