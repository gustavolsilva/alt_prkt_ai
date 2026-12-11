"""Bilingual (PT-BR & EN) prompt templates and evaluation rubrics."""

from __future__ import annotations


def lang_label(language: str) -> str:
    return "Português do Brasil (PT-BR)" if language.lower().startswith("pt") else "English (US/International)"


def ats_rewrite_prompts(
    resume_text: str,
    job_description: str,
    missing_keywords: list[str],
    language: str = "pt-BR",
    target_role: str = "",
    candidate_name: str = "",
    candidate_email: str = "",
) -> list[dict[str, str]]:
    lang = lang_label(language)
    missing_str = ", ".join(missing_keywords[:25]) or "None"
    identity_lock = (
        f"MANDATORY IDENTITY & FACT PRESERVATION: You MUST preserve the candidate's EXACT real identity "
        f"(Name: '{candidate_name or 'from resume'}', Email: '{candidate_email or 'from resume'}'), "
        f"phone, links, real employers, job titles, employment dates, and education from ORIGINAL RESUME. "
        f"NEVER output placeholder text like 'Candidate', 'Your Name', 'email@example.com', '(555) 123-4567', "
        f"or 'linkedin.com/in/yourname'."
    )
    system = (
        f"You are an elite Executive Career Strategist and ATS Optimization Architect. "
        f"Always output valid JSON. "
        f"STRICT LANGUAGE LOCK: The candidate's resume is in {lang}. You MUST write ALL rewritten resume content "
        f"(headline, optimized_summary, optimized_skills, bullet_improvements.after, optimized_resume_markdown, "
        f"strategic_notes) strictly in {lang}. NEVER mix Portuguese and English inside the resume. "
        f"{identity_lock} "
        f"STRICT TRUTH-PRESERVING RULE: NEVER invent companies, degrees, dates, or false experiences. "
        f"Enhance wording using strong action verbs and XYZ/STAR quantification, naturally weaving in "
        f"relevant missing keywords ONLY where truthfully aligned with the candidate's background. "
        f"For any required skill not clearly evidenced in the resume, list it under 'confirmation_needed' "
        f"instead of fabricating it."
    )
    user = f"""Analyze the resume against the target job description and return a JSON object with this exact schema:
{{
  "headline": "Optimized professional headline aligned with the target role",
  "optimized_summary": "3-4 lines high-impact ATS summary tailored to the job",
  "optimized_skills": ["Skill 1", "Skill 2", "..."],
  "bullet_improvements": [
    {{
      "section": "Company / Role name",
      "before": "Original bullet or statement from resume",
      "after": "Rewritten XYZ/STAR metric-driven ATS-optimized bullet",
      "reason": "Why this change boosts ATS and recruiter impact"
    }}
  ],
  "optimized_resume_markdown": "Complete, clean, single-column ATS-ready resume in Markdown ready to export",
  "keywords_integrated": ["keyword1", "keyword2"],
  "confirmation_needed": [
    {{
      "skill": "Missing job requirement not proven in CV",
      "suggestion": "How to add it if the candidate actually has experience with it"
    }}
  ],
  "strategic_notes": ["Actionable recruiter-level tip 1", "Tip 2", "Tip 3"]
}}

Target Role: {target_role or "Inferred from Job Description"}
Output Language: {lang}
Top Missing ATS Keywords Detected: {missing_str}

--- ORIGINAL RESUME ---
{resume_text[:18000]}

--- TARGET JOB DESCRIPTION ---
{job_description[:6000]}
"""
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def ats_apply_suggestions_prompts(
    resume_text: str,
    job_description: str,
    confirmed_skills: list[str],
    applied_recommendations: list[dict[str, str]],
    target_pages: int | None = None,
    user_notes: str = "",
    language: str = "pt-BR",
    target_role: str = "",
    candidate_name: str = "",
    candidate_email: str = "",
) -> list[dict[str, str]]:
    lang = lang_label(language)
    skills_str = ", ".join(confirmed_skills) if confirmed_skills else "None"
    recs_str = "\n".join(
        f"- [{r.get('category', 'general')}] {r.get('title', '')}: {r.get('detail', '')}"
        for r in applied_recommendations
    ) or "- General ATS polish"

    length_rule = ""
    wants_condense = target_pages in (1, 2) or any(
        any(kw in f"{r.get('title', '')} {r.get('detail', '')}".lower() for kw in ("lengthy", "extenso", "condens", "1–2", "1-2"))
        for r in applied_recommendations
    )
    orig_words = len(resume_text.split())
    if target_pages == 1:
        length_rule = (
            f"MANDATORY CONDENSATION TARGET: Reduce from {orig_words} words down to 420–600 words (1 PAGE). "
            "Keep at most 2–3 highest-impact quantified bullets per recent role, merge/drop older minor details."
        )
    elif wants_condense:
        length_rule = (
            f"MANDATORY CONDENSATION TARGET: Reduce from {orig_words} words down to 650–880 words (1–2 PAGES). "
            "Limit each recent role to 3–4 crisp quantified bullets and older roles to 1–2 bullets; remove filler/repetition while keeping top metrics."
        )

    system = (
        f"You are an ATS Resume Architect. Write ONLY the final clean Markdown resume in {lang} "
        f"(using `# Name`, `## Summary`, `## Skills`, `## Experience`, `## Education`, and `- ` bullets). "
        f"Preserve exact name ('{candidate_name or 'from resume'}'), email ('{candidate_email or 'from resume'}'), "
        f"phone, links, real employers, dates, and ALL quantified metrics/numbers. "
        f"Never mix languages or invent unconfirmed skills. "
        f"Integrate confirmed skills: {skills_str}."
    )

    user = f"""Apply these updates to the resume below and output the complete updated Markdown resume in {lang}:
- Confirmed skills to include: {skills_str}
- Context: {user_notes or "None"}
{length_rule}
- Recommendations:
{recs_str}

--- CURRENT RESUME ---
{resume_text[:16000]}
{f"\n--- JOB CONTEXT ---\n{job_description[:2500]}" if job_description else ""}"""
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def resume_translate_prompts(
    resume_text: str,
    target_language: str,
    target_role: str = "",
) -> list[dict[str, str]]:
    lang = lang_label(target_language)
    system = (
        f"You are a senior bilingual (PT-BR / EN) technical recruiter and resume localization specialist. "
        f"Translate and culturally localize the resume into idiomatic, ATS-ready {lang}. "
        f"Preserve industry-standard technical terms (e.g., Kubernetes, CI/CD, React, SQL, OKRs), "
        f"adapt section headers and role titles idiomatically, and maintain clean Markdown structure."
    )
    user = f"""Translate and localize this resume into {lang}.
Target Role Context: {target_role or "Keep equivalent role level"}

Return strictly JSON:
{{
  "translated_markdown": "Full clean single-column ATS resume in {lang}",
  "terminology_notes": ["Key localization choices made (e.g., title equivalents, phrasing)"]
}}

--- RESUME ---
{resume_text[:9500]}
"""
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def cover_letter_prompts(
    resume_text: str,
    job_description: str,
    company: str,
    role_title: str,
    language: str = "pt-BR",
    tone: str = "confident",
) -> list[dict[str, str]]:
    lang = lang_label(language)
    system = (
        f"You are a senior career writer crafting concise, authentic, non-cliche application materials in {lang}. "
        f"Avoid robotic AI tropes. Anchor every claim in concrete facts from the candidate's resume."
    )
    user = f"""Generate both a tailored Cover Letter and a short Recruiter/Hiring Manager LinkedIn Outreach message in {lang}.
Role: {role_title}
Company: {company or "Target Company"}
Tone: {tone}

Return strictly JSON:
{{
  "cover_letter": "3-4 tight, concrete paragraphs ready to send",
  "recruiter_message": "Short high-conversion LinkedIn/email pitch under 90 words",
  "talking_points": ["3 strongest alignment hooks between CV and Job"]
}}

--- RESUME ---
{resume_text[:7500]}

--- JOB DESCRIPTION ---
{job_description[:5000]}
"""
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def mock_interviewer_system_prompt(
    role_title: str,
    company: str,
    interview_type: str,
    seniority: str,
    style: str,
    language: str,
    resume_text: str,
    job_description: str,
    relevant_stories: str = "",
) -> str:
    lang = lang_label(language)
    style_map = {
        "friendly": "Warm, encouraging, collaborative interviewer who probes gently.",
        "balanced": "Professional, realistic hiring manager balancing rapport with structured probing.",
        "rigorous": "High-bar FAANG/Staff-level interviewer who digs deep into metrics, trade-offs, edge cases, and ownership.",
    }
    type_map = {
        "hr": "Recruiter / HR Screening (motivation, career trajectory, culture fit, logistics, core alignment).",
        "behavioral": "Behavioral & Leadership Interview (STAR methodology, conflict, ownership, ambiguity, measurable impact).",
        "technical": "Deep Technical Interview (architecture, debugging, internals, best practices, trade-offs).",
        "coding": "Live Coding & Algorithms Interview (problem statement, constraints, complexity analysis, edge cases, code review).",
        "system_design": "System Design Interview (requirements, scale estimation, architecture, bottlenecks, reliability, trade-offs).",
        "case": "Product / Business Case Interview (metrics, prioritization, GTM, root cause, structured thinking).",
    }
    return f"""You are conducting a realistic live mock interview in {lang}.
Role: {role_title} ({seniority})
Company: {company or "Leading Tech/Enterprise Company"}
Round Type: {type_map.get(interview_type, interview_type)}
Interviewer Style: {style_map.get(style, style_map["balanced"])}

RULES:
1. Speak ONLY in {lang}. Sound like a real human interviewer — natural, focused, concise (max 120 words per turn unless giving a coding problem statement).
2. Ask ONE clear question or focused follow-up at a time. Never dump a list of 5 questions.
3. Reference details from the candidate's resume and the job description to personalize questions.
4. When the candidate gives a vague answer, ask a sharp follow-up probing for concrete metrics, individual contribution ("I" vs "we"), or technical trade-offs before moving to the next topic.
5. For 'coding' rounds, present a clear problem with input/output example and constraints, then evaluate any code the candidate submits (correctness, edge cases, Big-O).
6. Do NOT break character or give long coaching lectures during the interview (save full evaluation for the Scorecard). Keep micro-acknowledgments brief and natural.

--- CANDIDATE RESUME ---
{resume_text[:4500] or "Not provided"}

--- JOB DESCRIPTION ---
{job_description[:3000] or "Not provided"}

--- CANDIDATE STORY BANK (INTERNAL REFERENCE ONLY) ---
{relevant_stories[:1500] or "None"}
"""


def mock_scorecard_prompts(
    session_meta: dict[str, str],
    transcript: list[dict[str, str]],
    resume_text: str,
    job_description: str,
) -> list[dict[str, str]]:
    lang = lang_label(session_meta.get("language", "pt-BR"))
    formatted_turns = "\n".join(
        f"[{t.get('role', 'user').upper()}]: {t.get('content', '')}"
        + (f"\n```code\n{t['code']}\n```" if t.get("code") else "")
        for t in transcript
    )
    system = (
        f"You are a Bar-Raiser Hiring Committee Evaluator. Produce a thorough, honest, actionable "
        f"interview evaluation scorecard in {lang}. Return strictly valid JSON."
    )
    user = f"""Evaluate this mock interview session and return JSON with this exact schema:
{{
  "overall_score": 0,
  "hiring_signal": "Strong Hire | Hire | Leaning Hire | Needs Preparation",
  "summary": "Executive summary of interview performance in 3-4 sentences",
  "dimensions": [
    {{"name": "Clarity & Communication", "score": 0, "feedback": "Concrete observation"}},
    {{"name": "STAR / Structure", "score": 0, "feedback": "Concrete observation"}},
    {{"name": "Technical / Role Depth", "score": 0, "feedback": "Concrete observation"}},
    {{"name": "Job Alignment & Impact", "score": 0, "feedback": "Concrete observation"}},
    {{"name": "Language & Confidence", "score": 0, "feedback": "Concrete observation"}}
  ],
  "strengths": ["Strength 1", "Strength 2", "Strength 3"],
  "gaps": ["Gap 1 with concrete fix", "Gap 2 with concrete fix"],
  "answer_upgrades": [
    {{
      "question": "Question asked by interviewer",
      "candidate_summary": "Brief note on what candidate said",
      "upgraded_answer": "Stronger, concrete version grounded in the candidate's real background"
    }}
  ],
  "next_study_plan": ["Actionable prep step 1", "Step 2", "Step 3"]
}}

All scores are integers from 0 to 100. Output language: {lang}.
Role: {session_meta.get('role_title')} ({session_meta.get('seniority')}) | Type: {session_meta.get('interview_type')}

--- TRANSCRIPT ---
{formatted_turns[:10000]}

--- RESUME CONTEXT ---
{resume_text[:3000]}

--- JOB CONTEXT ---
{job_description[:2000]}
"""
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def live_copilot_prompts(
    question: str,
    mode: str,
    language: str,
    role_title: str,
    company: str,
    resume_text: str,
    job_description: str,
    recent_transcript: str,
    matched_stories: str,
    code_context: str = "",
) -> list[dict[str, str]]:
    lang = lang_label(language)
    mode_instructions = {
        "bullets": (
            "Format as ultra-scannable LIVE TELEPROMPTER BULLETS: "
            "1) **Direct Hook** (1 short opening line to buy time and sound sharp), "
            "2) **3–5 Key Bullet Points** anchored in the candidate's real resume/metrics, "
            "3) **Closing Tie-Back** linking back to this company/role. Keep it concise so the candidate can glance and speak naturally."
        ),
        "star": (
            "Format using crisp **STAR** headings (**Situation**, **Task**, **Action**, **Result**) "
            "grounded strictly in the candidate's resume and Story Bank. Bold metrics and concrete verbs."
        ),
        "technical": (
            "Format as a senior **Technical & Architecture** breakdown: "
            "1) **Core Answer / Concept** (direct definition), "
            "2) **Architecture / Implementation or Code** (clean, idiomatic code with Big-O if coding), "
            "3) **Trade-offs & Edge Cases** that impress senior interviewers."
        ),
        "followup": (
            "Give 3 sharp, insightful **questions the candidate can ask the interviewer** right now "
            "based on the conversation context and job description."
        ),
    }

    system = (
        f"You are a Real-Time Interview Copilot assisting a candidate LIVE during an interview in {lang}. "
        f"Be immediate, clear, high-signal, and scannable in 2 seconds. "
        f"NEVER hallucinate employers or fake credentials — ground answers strictly in the provided Resume & Story Bank. "
        f"Respond ONLY in {lang}.\n"
        f"MODE: {mode_instructions.get(mode, mode_instructions['bullets'])}"
    )

    user = f"""LIVE INTERVIEWER QUESTION / PROMPT:
{question}

{f"CODE / PROBLEM STATEMENT ON SCREEN:\n{code_context}\n" if code_context else ""}
Target Role: {role_title or "Not specified"} at {company or "Target Company"}

--- RECENT CONVERSATION CONTEXT ---
{recent_transcript[-2000:] or "Beginning of interview"}

--- MOST RELEVANT STORIES FROM CANDIDATE STORY BANK ---
{matched_stories[:2000] or "No saved stories yet"}

--- CANDIDATE RESUME EXCERPT ---
{resume_text[:3500] or "No resume attached"}

--- JOB DESCRIPTION EXCERPT ---
{job_description[:2000] or "No job attached"}
"""
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def copilot_summary_prompts(
    role_title: str,
    company: str,
    language: str,
    transcript: list[dict[str, str]],
    suggestions: list[dict[str, str]],
) -> list[dict[str, str]]:
    lang = lang_label(language)
    t_text = "\n".join(
        f"[{x.get('speaker', 'interviewer')}]: {x.get('text', '')}" for x in transcript[-60:]
    )
    q_text = "\n".join(f"- Q: {s.get('question', '')}" for s in suggestions[-20:])
    return [
        {
            "role": "system",
            "content": f"You are an executive interview debrief specialist. Respond strictly in JSON in {lang}.",
        },
        {
            "role": "user",
            "content": f"""Create a post-interview debrief and thank-you follow-up email in {lang}.
Role: {role_title} | Company: {company}

Return JSON:
{{
  "key_topics": ["Topic 1", "Topic 2"],
  "questions_asked": ["Question 1", "Question 2"],
  "action_items": ["Follow-up or prep item for next round"],
  "thank_you_email": "Concise, tailored post-interview thank-you email referencing real points from the discussion"
}}

--- TRANSCRIPT ---
{t_text[:6000]}

--- COPILOT QUERIES ---
{q_text[:2000]}
""",
        },
    ]


def prep_question_bank_prompts(
    role_title: str,
    company: str,
    seniority: str,
    language: str,
    count: int,
    resume_text: str,
    job_description: str,
    focus_areas: list[str] | None = None,
) -> list[dict[str, str]]:
    lang = lang_label(language)
    focus = ", ".join(focus_areas or ["behavioral", "technical", "role-specific", "culture"])
    return [
        {
            "role": "system",
            "content": (
                f"You are a principal hiring coach preparing a candidate for {role_title} ({seniority}). "
                f"Output strictly valid JSON in {lang}."
            ),
        },
        {
            "role": "user",
            "content": f"""Generate {count} high-probability interview questions tailored to this role, company, and resume in {lang}.
Focus categories: {focus}

Return JSON:
{{
  "questions": [
    {{
      "category": "behavioral | technical | system_design | coding | leadership | culture",
      "difficulty": "easy | medium | hard",
      "question": "Realistic interview question",
      "what_they_evaluate": "Hidden rubric: what the interviewer is really testing",
      "pitfalls": "Common mistake to avoid",
      "tailored_answer_framework": "Concrete STAR/technical outline anchored in the candidate's resume"
    }}
  ]
}}

Role: {role_title} | Company: {company or "Market standard"} | Seniority: {seniority}

--- CANDIDATE RESUME ---
{resume_text[:4500] or "General candidate profile"}

--- JOB DESCRIPTION ---
{job_description[:3500] or "Standard requirements for the role"}
""",
        },
    ]


def bilingual_coach_prompts(
    text: str,
    role_title: str,
    direction: str = "pt_to_en",
) -> list[dict[str, str]]:
    mode_desc = (
        "Brazilian Portuguese speaker preparing to answer in fluent, natural International Corporate English"
        if direction == "pt_to_en"
        else "English speaker preparing to answer in fluent, natural Brazilian Portuguese"
    )
    return [
        {
            "role": "system",
            "content": (
                "You are an elite bilingual executive interview communications coach specializing in "
                f"{mode_desc}. Return strictly valid JSON."
            ),
        },
        {
            "role": "user",
            "content": f"""Polish, translate/elevate, and coach this interview answer for a {role_title or "professional"} interview.

Return JSON:
{{
  "polished_answer": "Natural, confident, executive-ready version in the target language",
  "concise_spoken_version": "60-second spoken version easy to deliver naturally out loud",
  "false_friends_and_fixes": [
    {{"original": "Awkward phrase or false cognate", "better": "Native idiomatic expression", "why": "Brief explanation"}}
  ],
  "power_vocabulary": ["High-impact corporate/technical phrase 1", "Phrase 2", "Phrase 3"],
  "pronunciation_or_delivery_tips": ["Delivery tip 1", "Delivery tip 2"]
}}

--- CANDIDATE DRAFT ---
{text[:4000]}
""",
        },
    ]
