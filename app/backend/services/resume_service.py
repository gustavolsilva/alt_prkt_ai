"""Resume & ATS Optimization Service (Analysis, Truth-Preserving Rewrite, Localization, Cover Letter)."""

from __future__ import annotations

import re
from typing import Any

from backend.core.ai_router import ai_router
from backend.core.prompts import (
    ats_apply_suggestions_prompts,
    ats_rewrite_prompts,
    cover_letter_prompts,
    resume_translate_prompts,
)
from backend.db.database import db
from backend.engines.ats_scorer import analyze_ats
from backend.engines.cv_parser import detect_language, parse_structured_resume

PLACEHOLDER_MARKERS = (
    "email@example.com",
    "(555) 123-4567",
    "linkedin.com/in/yourname",
    "san francisco, ca",
    "john doe",
    "jane doe",
)


def _is_hallucinated_mock_cv(original_text: str, rewritten_md: str) -> bool:
    """Detect if an LLM ignored the user's real CV and generated a generic placeholder template."""
    if not rewritten_md or len(rewritten_md.strip()) < 60:
        return True
    orig_low = original_text.lower()
    rew_low = rewritten_md.lower()

    # Reject if placeholder markers appear in rewritten CV when they weren't in original CV
    for marker in PLACEHOLDER_MARKERS:
        if marker in rew_low and marker not in orig_low:
            return True

    # Reject if candidate's real email was present in original CV and vanished completely
    orig_struct = parse_structured_resume(original_text)
    orig_email = (orig_struct.get("email") or "").strip().lower()
    if orig_email and orig_email not in rew_low:
        return True

    # Reject if candidate's real name (first token >= 3 chars) vanished completely
    orig_name = (orig_struct.get("name") or "").strip()
    name_tokens = [t.lower() for t in orig_name.split() if len(t) >= 3]
    return bool(name_tokens and not any(tok in rew_low for tok in name_tokens[:2]))


def _deterministic_optimize_fallback(
    resume_text: str,
    ats_report: dict[str, Any],
    language: str,
    target_role: str,
) -> dict[str, Any]:
    """Structured offline optimization blueprint when no LLM daemon/API is active yet."""
    is_pt = language.lower().startswith("pt")
    missing = ats_report.get("keywords", {}).get("missing_skills", [])
    matched = ats_report.get("keywords", {}).get("matched_skills", [])
    structured = parse_structured_resume(resume_text)
    name = structured.get("name") or ("SEU NOME" if is_pt else "YOUR NAME")
    contact = " | ".join(
        part
        for part in [structured.get("email"), structured.get("phone"), *(structured.get("links") or [])[:2]]
        if part
    )

    skills_list = list(dict.fromkeys(matched + ats_report.get("keywords", {}).get("extra_resume_skills", [])))
    summary = (
        f"Profissional com experiência comprovada em {', '.join(matched[:6]) or 'projetos de alto impacto'}, "
        f"com foco em resultados mensuráveis e alinhamento para a posição de {target_role or 'referência na área'}."
        if is_pt
        else f"Results-driven professional with proven expertise in {', '.join(matched[:6]) or 'high-impact delivery'}, "
        f"aligned with {target_role or 'the target role'} and focused on measurable business outcomes."
    )

    sections = structured.get("sections", {})
    exp_body = sections.get("experience") or resume_text
    edu_body = sections.get("education") or (
        "- Graduação / Formação relevante" if is_pt else "- Relevant Degree / Education"
    )

    md = (
        f"# {name}\n"
        f"{contact}\n\n"
        f"## {'Resumo Profissional' if is_pt else 'Professional Summary'}\n"
        f"{summary}\n\n"
        f"## {'Competências Técnicas' if is_pt else 'Core Skills'}\n"
        f"{', '.join(skills_list) or ('Adicione suas principais skills técnicas' if is_pt else 'Add core technical skills')}\n\n"
        f"## {'Experiência Profissional' if is_pt else 'Professional Experience'}\n"
        f"{exp_body}\n\n"
        f"## {'Formação Acadêmica' if is_pt else 'Education'}\n"
        f"{edu_body}\n"
    )

    return {
        "headline": target_role or ("Profissional Especialista" if is_pt else "Senior Specialist"),
        "optimized_summary": summary,
        "optimized_skills": skills_list,
        "bullet_improvements": [],
        "optimized_resume_markdown": md,
        "keywords_integrated": matched[:10],
        "confirmation_needed": [
            {
                "skill": sk,
                "suggestion": (
                    f"Se você já utilizou {sk}, adicione um bullet com métrica concreta demonstrando esse uso."
                    if is_pt
                    else f"If you have hands-on experience with {sk}, add a quantified bullet demonstrating impact."
                ),
            }
            for sk in missing[:8]
        ],
        "strategic_notes": [
            (
                "Modo analítico offline ativo: conecte o Ollama local (ex: qwen2.5:7b) ou uma chave BYOK em 'Central de IA' para reescrita completa linha a linha."
                if is_pt
                else "Offline analytical mode active: connect local Ollama (e.g., qwen2.5:7b) or a BYOK key in 'AI Hub' for full line-by-line AI rewriting."
            ),
            *[r["detail"] for r in ats_report.get("recommendations", [])[:3]],
        ],
    }


async def run_ats_analysis(
    resume_text: str,
    job_description: str,
    target_role: str = "",
    resume_id: str | None = None,
    job_id: str | None = None,
    language: str | None = None,
    layout_diagnostics: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if resume_id and not resume_text:
        res = await db.get_resume(resume_id)
        if res:
            resume_text = res["raw_text"]
            layout_diagnostics = layout_diagnostics or res.get("layout_diagnostics")
    if job_id and not job_description:
        job = await db.get_job(job_id)
        if job:
            job_description = job["description"]
            target_role = target_role or job["title"]

    report = analyze_ats(
        resume_text=resume_text,
        job_description=job_description,
        target_role=target_role,
        layout_diagnostics=layout_diagnostics,
        output_language=None if (not language or language.lower() == "auto") else language,
    )
    saved = await db.save_ats_report(
        overall_score=report["overall_score"],
        report=report,
        resume_id=resume_id,
        job_id=job_id,
        language=language or report["job_language"],
    )
    return {"report_id": saved["id"], "analysis": report}


async def optimize_resume_for_job(
    resume_text: str,
    job_description: str,
    target_role: str = "",
    language: str | None = None,
    resume_id: str | None = None,
    job_id: str | None = None,
    layout_diagnostics: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if resume_id and not resume_text:
        res = await db.get_resume(resume_id)
        if res:
            resume_text = res["raw_text"]
            layout_diagnostics = layout_diagnostics or res.get("layout_diagnostics")
    if job_id and not job_description:
        job = await db.get_job(job_id)
        if job:
            job_description = job["description"]
            target_role = target_role or job["title"]

    explicit_lang = language if language and language.lower() != "auto" else None
    target_lang = explicit_lang or detect_language(resume_text or job_description)
    before_analysis = analyze_ats(
        resume_text=resume_text,
        job_description=job_description,
        target_role=target_role,
        layout_diagnostics=layout_diagnostics,
        output_language=target_lang,
    )
    missing_kw = (
        before_analysis["keywords"]["missing_skills"]
        + before_analysis["keywords"]["missing_domain_terms"][:8]
    )

    orig_struct = parse_structured_resume(resume_text)
    messages = ats_rewrite_prompts(
        resume_text=resume_text,
        job_description=job_description,
        missing_keywords=missing_kw,
        language=target_lang,
        target_role=target_role,
        candidate_name=orig_struct.get("name", ""),
        candidate_email=orig_struct.get("email", ""),
    )
    parsed, ai_resp = await ai_router.complete_json(messages, profile="deep", max_tokens=4500)

    rewritten_md = (parsed or {}).get("optimized_resume_markdown", "")
    used_ai = parsed is not None and bool(rewritten_md) and not _is_hallucinated_mock_cv(resume_text, rewritten_md)
    optimization = (
        parsed
        if used_ai
        else _deterministic_optimize_fallback(resume_text, before_analysis, target_lang, target_role)
    )

    optimized_md = optimization.get("optimized_resume_markdown", "") or resume_text
    after_analysis = analyze_ats(
        resume_text=optimized_md,
        job_description=job_description,
        target_role=target_role,
        layout_diagnostics={"warnings": []},
        output_language=target_lang,
    )

    # Coherency guardrail: if an AI rewrite accidentally dropped metrics/sections and lowered
    # the ATS score by >4 points, enrich/preserve original bullets + confirmed skills instead.
    if used_ai and after_analysis["overall_score"] < before_analysis["overall_score"] - 4.0:
        fallback_opt = _offline_apply_suggestions_fallback(
            resume_text, [], target_lang
        )
        fallback_md = fallback_opt["optimized_resume_markdown"]
        fallback_analysis = analyze_ats(
            resume_text=fallback_md,
            job_description=job_description,
            target_role=target_role,
            layout_diagnostics={"warnings": []},
            output_language=target_lang,
        )
        if fallback_analysis["overall_score"] > after_analysis["overall_score"]:
            optimization["optimized_resume_markdown"] = fallback_md
            optimized_md = fallback_md
            after_analysis = fallback_analysis
            notes = list(optimization.get("strategic_notes") or [])
            notes.append(
                "Preserved original quantified bullets to protect your ATS score while integrating confirmed skills."
            )
            optimization["strategic_notes"] = notes

    saved = await db.save_ats_report(
        overall_score=after_analysis["overall_score"],
        report=after_analysis,
        resume_id=resume_id,
        job_id=job_id,
        language=target_lang,
        optimized_text=optimized_md,
        optimization=optimization,
    )

    return {
        "report_id": saved["id"],
        "used_ai": used_ai,
        "ai_meta": {
            "provider": ai_resp.provider,
            "model": ai_resp.model,
            "latency_ms": ai_resp.latency_ms,
            "error": ai_resp.error if not used_ai else None,
        },
        "before_score": before_analysis["overall_score"],
        "after_score": after_analysis["overall_score"],
        "score_delta": round(after_analysis["overall_score"] - before_analysis["overall_score"], 1),
        "before_analysis": before_analysis,
        "after_analysis": after_analysis,
        "optimization": optimization,
    }


def _recover_optimization_from_raw(
    raw_content: str,
    candidate_name: str = "",
    candidate_email: str = "",
) -> dict[str, Any] | None:
    """Extract rewritten resume Markdown from delimited blocks, JSON, or reasoning-prefixed output."""
    if not raw_content:
        return None
    cleaned = re.sub(r"<think>.*?</think>", "", raw_content, flags=re.DOTALL).strip()
    if not cleaned:
        return None

    # 1) Explicit ===RESUME_START=== ... ===RESUME_END=== blocks (pick longest valid one)
    delim_matches = re.findall(
        r"===RESUME_START===\s*(.*?)\s*(?:===RESUME_END===|$)",
        cleaned,
        re.DOTALL,
    )
    for block in sorted(delim_matches, key=len, reverse=True):
        md = re.sub(r"^```(?:markdown|md)?\s*|\s*```$", "", block.strip(), flags=re.DOTALL).strip()
        if len(md) > 180 and "##" in md:
            return {
                "headline": "",
                "optimized_summary": "",
                "optimized_skills": [],
                "bullet_improvements": [],
                "optimized_resume_markdown": md,
                "keywords_integrated": [],
                "confirmation_needed": [],
                "strategic_notes": ["Applied confirmed ATS optimizations with AI."],
            }

    # 2) Try extracting "optimized_resume_markdown": "..." if JSON was emitted
    m = re.search(
        r'"optimized_resume_markdown"\s*:\s*"(.*?)(?:"\s*,\s*"|"\s*\}|$)',
        cleaned,
        re.DOTALL,
    )
    if m and len(m.group(1).strip()) > 60:
        md = (
            m.group(1)
            .replace('\\n', "\n")
            .replace('\\"', '"')
            .replace("\\\\", "\\")
            .strip()
        )
        return {
            "headline": "",
            "optimized_summary": "",
            "optimized_skills": [],
            "bullet_improvements": [],
            "optimized_resume_markdown": md,
            "keywords_integrated": [],
            "confirmation_needed": [],
            "strategic_notes": ["Recovered rewritten resume from partial AI output."],
        }

    # 3) Strip reasoning preamble ("Here's a thinking process:...") by finding the LAST
    #    non-backticked, unindented candidate name heading or summary section.
    if not cleaned.lstrip().startswith("{"):
        anchor_positions: list[int] = []
        if candidate_name:
            first_tok = re.escape(candidate_name.split()[0])
            for hm in re.finditer(
                rf"(?m)^(?:#{{1,3}}\s+|\*\*)?{first_tok}[^\n`]*$",
                cleaned,
                re.IGNORECASE,
            ):
                line_txt = hm.group(0).strip()
                if not line_txt.startswith(("-", "*", "1.", "2.", "3.")) or line_txt.startswith("**"):
                    anchor_positions.append(hm.start())

        # Also check for unindented '## Summary' / '## Professional Summary' / '## Resumo'
        if not anchor_positions:
            for hm in re.finditer(
                r"(?m)^##\s+(?:Professional\s+Summary|Summary|Resumo(?:\s+Profissional)?)\s*$",
                cleaned,
                re.IGNORECASE,
            ):
                # Walk back up to 4 lines to include the Name + Contact header
                prefix_lines = cleaned[: hm.start()].splitlines()
                start_offset = len("\n".join(prefix_lines[:-4])) + (1 if len(prefix_lines) > 4 else 0)
                anchor_positions.append(max(0, start_offset))

        if not anchor_positions:
            for hm in re.finditer(r"(?m)^#\s+[^\n`]+$", cleaned):
                anchor_positions.append(hm.start())

        for pos in reversed(anchor_positions):
            md = cleaned[pos:].strip()
            md = re.sub(r"\s*```\s*$", "", md).strip()
            if len(md) > 250 and md.count("\n") >= 4 and (
                not candidate_email or candidate_email.lower() in md.lower()
            ):
                return {
                    "headline": "",
                    "optimized_summary": "",
                    "optimized_skills": [],
                    "bullet_improvements": [],
                    "optimized_resume_markdown": md,
                    "keywords_integrated": [],
                    "confirmation_needed": [],
                    "strategic_notes": ["Applied AI rewrite from Markdown response."],
                }
    return None


def _offline_apply_suggestions_fallback(
    resume_text: str,
    confirmed_skills: list[str],
    language: str,
) -> dict[str, Any]:
    """Deterministic fallback when no LLM is reachable: inserts confirmed skills cleanly into Skills section."""
    is_pt = language.lower().startswith("pt")
    updated_md = resume_text.strip()
    if confirmed_skills:
        skills_line = ", ".join(confirmed_skills)
        # Try inserting into an existing Skills / Competências section
        pattern = re.compile(
            r"(^(?:#{1,3}\s*|\*{2})?(?:skills|technical\s+skills|core\s+skills|compet[êe]ncias(?:\s+t[ée]cnicas)?|habilidades)(?:\*{2})?\s*:?\s*$)",
            re.IGNORECASE | re.MULTILINE,
        )
        m = pattern.search(updated_md)
        if m:
            insert_pos = m.end()
            updated_md = f"{updated_md[:insert_pos]}\n- {skills_line}{updated_md[insert_pos:]}"
        else:
            header = "## Competências Técnicas" if is_pt else "## Skills"
            updated_md = f"{updated_md}\n\n{header}\n- {skills_line}\n"
    return {
        "headline": "",
        "optimized_summary": "",
        "optimized_skills": confirmed_skills,
        "bullet_improvements": [],
        "optimized_resume_markdown": updated_md,
        "keywords_integrated": confirmed_skills,
        "confirmation_needed": [],
        "strategic_notes": [
            (
                "Skills confirmadas adicionadas à seção de competências. Conecte FreeLLMAPI ou Ollama na Central de IA para reescrita completa dos bullets."
                if is_pt
                else "Confirmed skills added to Skills section. Connect FreeLLMAPI or Ollama in AI Hub for full bullet rewriting."
            )
        ],
    }


async def apply_ats_suggestions(
    resume_text: str,
    job_description: str,
    confirmed_skills: list[str],
    applied_recommendations: list[dict[str, str]],
    target_role: str = "",
    target_pages: int | None = None,
    user_notes: str = "",
    language: str | None = None,
    resume_id: str | None = None,
    job_id: str | None = None,
) -> dict[str, Any]:
    if resume_id and not resume_text:
        res = await db.get_resume(resume_id)
        if res:
            resume_text = res["raw_text"]
    if job_id and not job_description:
        job = await db.get_job(job_id)
        if job:
            job_description = job["description"]
            target_role = target_role or job["title"]

    explicit_lang = language if language and language.lower() != "auto" else None
    target_lang = explicit_lang or detect_language(resume_text or job_description)
    before_analysis = analyze_ats(
        resume_text=resume_text,
        job_description=job_description,
        target_role=target_role,
        output_language=target_lang,
    )

    orig_struct = parse_structured_resume(resume_text)
    messages = ats_apply_suggestions_prompts(
        resume_text=resume_text,
        job_description=job_description,
        confirmed_skills=confirmed_skills,
        applied_recommendations=applied_recommendations,
        target_pages=target_pages,
        user_notes=user_notes,
        language=target_lang,
        target_role=target_role,
        candidate_name=orig_struct.get("name", ""),
        candidate_email=orig_struct.get("email", ""),
    )
    ai_resp = await ai_router.complete(
        messages,
        profile="deep",
        temperature=0.25,
        max_tokens=3200,
        json_mode=False,
    )
    cand_name = orig_struct.get("name", "")
    cand_email = orig_struct.get("email", "")
    parsed = (
        _recover_optimization_from_raw(ai_resp.content, cand_name, cand_email)
        if ai_resp.content
        else None
    )

    # Retry once with FreeLLMAPI 'auto' if deep model timed out or returned unusable output
    if (
        (parsed is None or _is_hallucinated_mock_cv(resume_text, parsed.get("optimized_resume_markdown", "")))
        and ai_router.resolve_provider("deep").model != "auto"
    ):
        auto_resp = await ai_router.complete(
            messages,
            profile="deep",
            temperature=0.25,
            max_tokens=3200,
            json_mode=False,
            provider_override="freellmapi",
            model_override="auto",
        )
        auto_parsed = (
            _recover_optimization_from_raw(auto_resp.content, cand_name, cand_email)
            if auto_resp.content
            else None
        )
        if auto_parsed and not _is_hallucinated_mock_cv(resume_text, auto_parsed.get("optimized_resume_markdown", "")):
            parsed = auto_parsed
            ai_resp = auto_resp

    rewritten_md = (parsed or {}).get("optimized_resume_markdown", "")
    used_ai = parsed is not None and bool(rewritten_md) and not _is_hallucinated_mock_cv(resume_text, rewritten_md)
    optimization = (
        parsed
        if used_ai
        else _offline_apply_suggestions_fallback(resume_text, confirmed_skills, target_lang)
    )
    optimized_md = optimization.get("optimized_resume_markdown", "") or resume_text

    after_analysis = analyze_ats(
        resume_text=optimized_md,
        job_description=job_description,
        target_role=target_role,
        layout_diagnostics={"warnings": []},
        output_language=target_lang,
    )

    # Coherency guardrail: if an AI rewrite accidentally dropped metrics/sections and lowered
    # the ATS score by >4 points, enrich/preserve original bullets + confirmed skills instead.
    if used_ai and after_analysis["overall_score"] < before_analysis["overall_score"] - 4.0:
        fallback_opt = _offline_apply_suggestions_fallback(
            resume_text, [], target_lang
        )
        fallback_md = fallback_opt["optimized_resume_markdown"]
        fallback_analysis = analyze_ats(
            resume_text=fallback_md,
            job_description=job_description,
            target_role=target_role,
            layout_diagnostics={"warnings": []},
            output_language=target_lang,
        )
        if fallback_analysis["overall_score"] > after_analysis["overall_score"]:
            optimization["optimized_resume_markdown"] = fallback_md
            optimized_md = fallback_md
            after_analysis = fallback_analysis
            notes = list(optimization.get("strategic_notes") or [])
            notes.append(
                "Preserved original quantified bullets to protect your ATS score while integrating confirmed skills."
            )
            optimization["strategic_notes"] = notes

    saved = await db.save_ats_report(
        overall_score=after_analysis["overall_score"],
        report=after_analysis,
        resume_id=resume_id,
        job_id=job_id,
        language=target_lang,
        optimized_text=optimized_md,
        optimization=optimization,
    )

    return {
        "report_id": saved["id"],
        "used_ai": used_ai,
        "ai_meta": {
            "provider": ai_resp.provider,
            "model": ai_resp.model,
            "latency_ms": ai_resp.latency_ms,
            "error": ai_resp.error if not used_ai else None,
        },
        "before_score": before_analysis["overall_score"],
        "after_score": after_analysis["overall_score"],
        "score_delta": round(after_analysis["overall_score"] - before_analysis["overall_score"], 1),
        "before_analysis": before_analysis,
        "after_analysis": after_analysis,
        "optimization": optimization,
    }


async def translate_resume(
    resume_text: str,
    target_language: str,
    target_role: str = "",
) -> dict[str, Any]:
    messages = resume_translate_prompts(
        resume_text=resume_text,
        target_language=target_language,
        target_role=target_role,
    )
    parsed, ai_resp = await ai_router.complete_json(messages, profile="deep", max_tokens=3200)
    if parsed and parsed.get("translated_markdown"):
        return {
            "ok": True,
            "translated_markdown": parsed["translated_markdown"],
            "terminology_notes": parsed.get("terminology_notes", []),
            "ai_meta": {
                "provider": ai_resp.provider,
                "model": ai_resp.model,
                "latency_ms": ai_resp.latency_ms,
            },
        }
    return {
        "ok": False,
        "translated_markdown": resume_text,
        "terminology_notes": [],
        "ai_meta": {
            "provider": ai_resp.provider,
            "model": ai_resp.model,
            "error": ai_resp.error or "No LLM connected for translation.",
        },
    }


async def generate_cover_letter(
    resume_text: str,
    job_description: str,
    company: str,
    role_title: str,
    language: str = "pt-BR",
    tone: str = "confident",
) -> dict[str, Any]:
    messages = cover_letter_prompts(
        resume_text=resume_text,
        job_description=job_description,
        company=company,
        role_title=role_title,
        language=language,
        tone=tone,
    )
    parsed, ai_resp = await ai_router.complete_json(messages, profile="deep", max_tokens=1800)
    if parsed and parsed.get("cover_letter"):
        return {
            "ok": True,
            **parsed,
            "ai_meta": {
                "provider": ai_resp.provider,
                "model": ai_resp.model,
                "latency_ms": ai_resp.latency_ms,
            },
        }
    is_pt = language.lower().startswith("pt")
    return {
        "ok": False,
        "cover_letter": (
            f"Olá time da {company or 'empresa'},\n\nTenho grande interesse na vaga de {role_title}. "
            "Configure um motor de IA local (Ollama) ou chave BYOK na Central de IA para gerar a carta personalizada completa."
            if is_pt
            else f"Hello {company or 'Hiring'} Team,\n\nI am excited to apply for the {role_title} role. "
            "Connect local Ollama or a BYOK key in AI Hub to generate a fully tailored cover letter."
        ),
        "recruiter_message": "",
        "talking_points": [],
        "ai_meta": {"provider": ai_resp.provider, "error": ai_resp.error},
    }
