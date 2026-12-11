"""Bilingual (PT-BR & EN) 5-Axis Deterministic + Semantic ATS Scoring Engine."""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from typing import Any

from backend.engines.cv_parser import detect_language, parse_structured_resume
from backend.engines.embeddings import embeddings_engine

# Canonical skill -> list of bilingual synonyms & abbreviations
SKILL_SYNONYMS: dict[str, list[str]] = {
    # Programming & Engineering
    "python": ["python", "python3", "py"],
    "javascript": ["javascript", "js", "ecmascript", "es6"],
    "typescript": ["typescript", "ts"],
    "react": ["react", "reactjs", "react.js"],
    "next.js": ["next.js", "nextjs", "next"],
    "vue": ["vue", "vue.js", "vuejs"],
    "angular": ["angular", "angularjs"],
    "node.js": ["node.js", "nodejs", "node"],
    "fastapi": ["fastapi", "fast api"],
    "django": ["django"],
    "flask": ["flask"],
    "java": ["java", "jvm"],
    "spring boot": ["spring boot", "spring", "springboot"],
    "c#": ["c#", ".net", "dotnet", "asp.net"],
    "go": ["golang", "go lang"],
    "rust": ["rust"],
    "c++": ["c++", "cpp"],
    "sql": ["sql", "t-sql", "pl/sql", "consultas sql"],
    "postgresql": ["postgresql", "postgres"],
    "mysql": ["mysql", "mariadb"],
    "mongodb": ["mongodb", "mongo"],
    "redis": ["redis"],
    "elasticsearch": ["elasticsearch", "opensearch"],
    "graphql": ["graphql"],
    "rest api": ["rest", "restful", "rest api", "apis rest", "api rest"],
    "microservices": ["microservices", "microsserviços", "microserviços", "microservicos"],
    "system design": ["system design", "arquitetura de sistemas", "arquitetura de software", "software architecture"],
    "git": ["git", "github", "gitlab", "bitbucket"],
    # Cloud & DevOps
    "aws": ["aws", "amazon web services"],
    "gcp": ["gcp", "google cloud", "google cloud platform"],
    "azure": ["azure", "microsoft azure"],
    "docker": ["docker", "containers", "conteineres", "contêineres"],
    "kubernetes": ["kubernetes", "k8s", "eks", "gke", "aks"],
    "terraform": ["terraform", "iac", "infrastructure as code", "infraestrutura como código"],
    "ci/cd": ["ci/cd", "cicd", "github actions", "gitlab ci", "jenkins", "pipelines"],
    "linux": ["linux", "unix", "bash", "shell script"],
    "observability": ["observability", "observabilidade", "prometheus", "grafana", "datadog", "opentelemetry"],
    "cybersecurity": ["cybersecurity", "segurança da informação", "appsec", "devsecops", "owasp", "lgpd", "gdpr"],
    # AI & Data
    "machine learning": ["machine learning", "aprendizado de máquina", "aprendizado de maquina"],
    "deep learning": ["deep learning", "aprendizado profundo", "redes neurais", "neural networks"],
    "llm / generative ai": ["llm", "llms", "generative ai", "ia generativa", "genai", "rag", "langchain", "prompt engineering", "agentes de ia", "ai agents"],
    "nlp": ["nlp", "natural language processing", "processamento de linguagem natural"],
    "data engineering": ["data engineering", "engenharia de dados", "etl", "elt", "airflow", "dbt", "spark", "kafka", "databricks", "snowflake", "bigquery"],
    "data analysis": ["data analysis", "análise de dados", "analise de dados", "analytics", "bi", "business intelligence"],
    "power bi": ["power bi", "powerbi"],
    "tableau": ["tableau"],
    "excel": ["excel", "planilhas", "vba", "google sheets"],
    "pandas": ["pandas", "numpy", "scikit-learn", "pytorch", "tensorflow"],
    # Product, Design & Agile
    "product management": ["product management", "gestão de produto", "gestao de produto", "product manager", "product owner", "roadmap", "discovery"],
    "agile / scrum": ["agile", "ágil", "agil", "scrum", "kanban", "safe", "metodologias ágeis"],
    "okrs / kpis": ["okr", "okrs", "kpi", "kpis", "métricas", "metricas", "indicadores"],
    "ux/ui design": ["ux", "ui", "ux/ui", "ui/ux", "design system", "figma", "prototipagem", "wireframes", "user research", "pesquisa com usuários"],
    "a/b testing": ["a/b testing", "teste a/b", "testes a/b", "experimentação", "experimentation"],
    # Business, Leadership, Sales, Finance, Marketing, HR
    "leadership": ["leadership", "liderança", "lideranca", "tech lead", "gestão de pessoas", "people management", "mentoria", "mentoring"],
    "stakeholder management": ["stakeholders", "stakeholder management", "gestão de stakeholders", "comunicação executiva", "c-level"],
    "project management": ["project management", "gestão de projetos", "gestao de projetos", "pmp", "pmo", "jira", "confluence"],
    "sales / b2b": ["b2b", "saas sales", "vendas", "prospecção", "negociação", "negotiation", "account executive", "pipeline", "closing"],
    "crm": ["crm", "salesforce", "hubspot", "pipedrive", "rd station"],
    "digital marketing": ["seo", "sem", "google ads", "meta ads", "growth", "marketing digital", "copywriting", "inbound", "crm marketing"],
    "finance / fp&a": ["fp&a", "finanças", "financas", "dre", "budget", "orçamento", "valuation", "controladoria", "contabilidade", "sap", "erp"],
    "customer success": ["customer success", "sucesso do cliente", "churn", "nps", "csat", "onboarding", "retenção"],
    "human resources": ["recrutamento", "seleção", "talent acquisition", "tech recruiter", "people analytics", "dho", "remuneração"],
    "testing / qa": ["qa", "quality assurance", "testes automatizados", "automated testing", "pytest", "jest", "playwright", "cypress", "selenium", "tdd"],
    "english proficiency": ["inglês", "ingles", "english", "fluent english", "inglês fluente", "inglês avançado", "bilingual", "bilíngue"],
}

STRONG_ACTION_VERBS_PT = {
    "liderei", "arquitetei", "desenvolvi", "implementei", "otimizei", "reduzi", "aumentei",
    "escalei", "entreguei", "construi", "construí", "criei", "estruturei", "automatizei",
    "coordenei", "gerenciei", "negociei", "migrei", "redesenhei", "lancei", "conduzi",
    "acelerei", "transformei", "consolidei", "orquestrei", "mentorei", "integrei",
    "projetei", "elevei", "economizei", "capturei", "expandi", "reestruturei",
    "liderou", "desenvolveu", "implementou", "otimizou", "reduziu", "aumentou", "escalou",
    "liderar", "desenvolver", "implementar", "otimizar", "reduzir", "aumentar", "escalar",
}

STRONG_ACTION_VERBS_EN = {
    "led", "architected", "engineered", "developed", "implemented", "optimized", "reduced",
    "increased", "scaled", "delivered", "built", "designed", "automated", "spearheaded",
    "launched", "migrated", "streamlined", "drove", "accelerated", "transformed", "mentored",
    "orchestrated", "integrated", "pioneered", "negotiated", "generated", "saved", "expanded",
    "improved", "established", "directed", "managed", "executed", "resolved", "refactored",
    "boosted", "cut", "doubled", "tripled", "owned", "shipped",
}

WEAK_PHRASES = [
    r"\brespons[áa]vel por\b",
    r"\bajudei a\b",
    r"\bauxiliei n[ao]\b",
    r"\bparticipei de\b",
    r"\btrabalhei com\b",
    r"\bresponsible for\b",
    r"\bhelped with\b",
    r"\bassisted in\b",
    r"\bworked on\b",
    r"\btasked with\b",
    r"\bduties included\b",
]

METRIC_RE = re.compile(
    r"(?:"
    r"\d+(?:[.,]\d+)?\s*%"
    r"|(?:r\$|\$|€|£|usd|brl)\s*\d+(?:[.,]\d+)?(?:\s*[kmb]|mil|mi|bi)?"
    r"|\b\d+(?:[.,]\d+)?\s*(?:x|vezes|times)\b"
    r"|\b\d+(?:[.,]\d+)?\s*(?:ms|s|min|horas|hours|dias|days|semanas|weeks|meses|months)\b"
    r"|\b\d+(?:[.,]\d+)?\s*(?:k|m|b|\+|mil|milh[õo]es|users|usu[áa]rios|clientes|clients|req/s|rps|pessoas|engineers|devs|squads|projetos|projects)\b"
    r")",
    re.IGNORECASE,
)

STOPWORDS = {
    # PT
    "a", "o", "os", "as", "de", "da", "do", "das", "dos", "em", "no", "na", "nos", "nas",
    "para", "por", "com", "sem", "sobre", "entre", "como", "mais", "menos", "muito", "que",
    "uma", "um", "uns", "umas", "seu", "sua", "seus", "suas", "nosso", "nossa", "você", "voce",
    "ser", "estar", "ter", "fazer", "ir", "vir", "pode", "podem", "deve", "devem", "será",
    "buscamos", "procuramos", "vaga", "empresa", "time", "equipe", "trabalho", "modelo",
    "remoto", "híbrido", "hibrido", "presencial", "benefícios", "beneficios", "requisitos",
    "diferenciais", "atividades", "experiência", "experiencia", "anos", "conhecimento",
    "atuação", "atuacao", "forma", "partir", "através", "atraves", "junto", "dentro", "todos",
    "todas", "outros", "outras", "também", "tambem", "além", "alem", "assim", "onde", "quando",
    "estamos", "sendo", "possuir", "desejável", "desejavel", "obrigatório", "obrigatorio",
    # EN
    "the", "and", "for", "with", "that", "this", "from", "you", "your", "our", "are", "will",
    "have", "has", "was", "were", "been", "being", "about", "into", "over", "under", "such",
    "more", "most", "some", "other", "than", "then", "them", "they", "their", "what", "which",
    "when", "where", "who", "how", "can", "should", "would", "could", "must", "need", "needs",
    "role", "team", "company", "work", "working", "experience", "years", "strong", "ability",
    "skills", "required", "preferred", "qualifications", "responsibilities", "benefits",
    "remote", "hybrid", "onsite", "position", "candidate", "looking", "join", "across",
    "using", "build", "building", "help", "make", "good", "great", "new", "high", "well",
    "including", "knowledge", "understanding", "plus", "bonus", "nice", "etc",
}

SENIORITY_LEVELS: list[tuple[str, int, list[str]]] = [
    ("intern", 1, ["estagiário", "estagiario", "estágio", "intern", "internship", "trainee"]),
    ("junior", 2, ["júnior", "junior", "jr", "entry level", "entry-level", "associate"]),
    ("mid", 3, ["pleno", "mid-level", "mid level", "intermediate", "ii", "l4"]),
    ("senior", 4, ["sênior", "senior", "sr", "iii", "l5", "especialista", "specialist"]),
    ("staff_lead", 5, ["staff", "principal", "tech lead", "lead", "líder técnico", "lider tecnico", "architect", "arquiteto", "l6"]),
    ("manager_exec", 6, ["manager", "gerente", "head", "director", "diretor", "vp", "cto", "cpo", "ceo", "coordenador", "coordinator"]),
]


def _strip_accents(text: str) -> str:
    return "".join(
        ch for ch in unicodedata.normalize("NFD", text) if unicodedata.category(ch) != "Mn"
    )


def _norm(text: str) -> str:
    return _strip_accents(text.lower())


def _contains_term(normalized_text: str, term: str) -> bool:
    t = _norm(term).strip()
    if not t:
        return False
    # Handle symbols like c++, c#, .net, ci/cd safely
    escaped = re.escape(t)
    pattern = rf"(?<![a-z0-9]){escaped}(?![a-z0-9])"
    return bool(re.search(pattern, normalized_text))


def _extract_canonical_skills(text: str) -> set[str]:
    norm_text = _norm(text)
    found: set[str] = set()
    for canonical, aliases in SKILL_SYNONYMS.items():
        for alias in aliases:
            if _contains_term(norm_text, alias):
                found.add(canonical)
                break
    return found


def _extract_dynamic_keywords(job_description: str, max_terms: int = 24) -> list[str]:
    """Extract domain-specific keywords from ANY job description (tech or non-tech)."""
    # Keep acronyms, tech tokens, and meaningful unigrams/bigrams
    tokens = re.findall(r"[A-Za-zÀ-ÿ][A-Za-zÀ-ÿ0-9+#./-]{1,28}", job_description)
    cleaned: list[str] = []
    for tok in tokens:
        t = tok.strip(".,;:()[]{}/-")
        low = t.lower()
        if len(t) < 2 or low in STOPWORDS or low.isdigit():
            continue
        cleaned.append(t)

    counts = Counter(t.lower() for t in cleaned)
    # Also capture strong 2-word domain bigrams (e.g., "supply chain", "credit risk", "clinical trials")
    words_lower = [t.lower() for t in cleaned]
    bigrams = [
        f"{words_lower[i]} {words_lower[i + 1]}"
        for i in range(len(words_lower) - 1)
        if words_lower[i] not in STOPWORDS and words_lower[i + 1] not in STOPWORDS
    ]
    bigram_counts = Counter(bigrams)

    ranked: list[tuple[str, float]] = []
    seen: set[str] = set()
    for bg, cnt in bigram_counts.most_common(12):
        if cnt >= 2 and bg not in seen:
            ranked.append((bg, cnt * 2.2))
            seen.add(bg)

    # Preserve original casing for acronyms/proper nouns where helpful
    display_map: dict[str, str] = {}
    for tok in cleaned:
        low = tok.lower()
        if low not in display_map or (tok.isupper() and len(tok) <= 6):
            display_map[low] = tok

    for low, cnt in counts.most_common(45):
        if low in seen or len(low) < 3:
            continue
        bonus = 1.5 if display_map[low].isupper() and len(low) <= 6 else 1.0
        ranked.append((display_map[low], cnt * bonus))
        seen.add(low)

    ranked.sort(key=lambda x: x[1], reverse=True)
    return [term for term, _ in ranked[:max_terms]]


def _extract_jd_requirements(job_description: str) -> list[str]:
    """Extract individual requirement lines from the JD for granular coverage tracking."""
    lines = [ln.strip() for ln in job_description.splitlines() if ln.strip()]
    reqs: list[str] = []
    for ln in lines:
        cleaned = re.sub(r"^[•\-\*▪▸►\d.)\s]+", "", ln).strip()
        if 25 <= len(cleaned) <= 260 and (
            re.match(r"^[•\-\*▪▸►]", ln)
            or any(
                kw in cleaned.lower()
                for kw in (
                    "experiência", "experiencia", "conhecimento", "domínio", "dominio",
                    "experience", "proficiency", "knowledge", "familiarity", "strong",
                    "ability", "hands-on", "skills", "fluent", "fluente", "graduação", "degree",
                )
            )
        ):
            reqs.append(cleaned)
    if not reqs:
        # Fallback: split into meaningful sentences
        sents = re.split(r"(?<=[.!?])\s+", job_description.strip())
        reqs = [s.strip() for s in sents if 30 <= len(s.strip()) <= 240]
    return reqs[:12]


def _detect_seniority(text: str) -> tuple[str, int]:
    norm_text = _norm(text)
    matched: list[tuple[str, int]] = []
    for name, rank, terms in SENIORITY_LEVELS:
        for t in terms:
            if _contains_term(norm_text, t):
                matched.append((name, rank))
                break
    if not matched:
        return "mid", 3
    # Prefer the highest explicitly mentioned level in the title/top section
    matched.sort(key=lambda x: x[1], reverse=True)
    return matched[0]


def analyze_ats(
    resume_text: str,
    job_description: str,
    target_role: str = "",
    layout_diagnostics: dict[str, Any] | None = None,
    output_language: str | None = None,
) -> dict[str, Any]:
    """Run full 5-axis ATS evaluation (works 100% deterministically + semantically offline)."""
    resume_text = (resume_text or "").strip()
    job_description = (job_description or "").strip()
    structured = parse_structured_resume(resume_text)
    resume_lang = structured["language"]
    jd_lang = detect_language(job_description) if job_description else resume_lang
    ui_lang = output_language if (output_language and output_language.lower() != "auto") else resume_lang
    is_pt = ui_lang.lower().startswith("pt")

    norm_resume = _norm(resume_text)

    # ------------------------------------------------- 1. Hard Skills & Keywords (32%)
    jd_canonical = _extract_canonical_skills(job_description)
    cv_canonical = _extract_canonical_skills(resume_text)
    matched_canonical = sorted(jd_canonical & cv_canonical)
    missing_canonical = sorted(jd_canonical - cv_canonical)
    extra_cv_skills = sorted(cv_canonical - jd_canonical)

    # Also match dynamic industry keywords extracted directly from JD
    dynamic_jd_terms = _extract_dynamic_keywords(job_description, max_terms=24)
    # Exclude terms already represented by canonical skills to avoid double counting
    canonical_flat = {_norm(a) for aliases in SKILL_SYNONYMS.values() for a in aliases}
    dynamic_filtered = [t for t in dynamic_jd_terms if _norm(t) not in canonical_flat][:16]
    matched_dynamic = [t for t in dynamic_filtered if _contains_term(norm_resume, t)]
    missing_dynamic = [t for t in dynamic_filtered if not _contains_term(norm_resume, t)]

    total_expected = len(jd_canonical) * 2 + len(dynamic_filtered)
    total_hit = len(matched_canonical) * 2 + len(matched_dynamic)
    if total_expected > 0:
        keyword_score = min(100.0, round((total_hit / total_expected) * 100.0, 1))
    else:
        keyword_score = 72.0 if len(cv_canonical) >= 5 else 45.0

    # ------------------------------------------------- 2. Semantic Alignment (24%)
    overall_sem = embeddings_engine.similarity(job_description, resume_text) if job_description else 0.5
    jd_reqs = _extract_jd_requirements(job_description) if job_description else []
    requirement_matches: list[dict[str, Any]] = []
    if jd_reqs:
        # Compare each JD requirement against resume bullets + substantial prose lines
        prose_lines = [
            ln.strip()
            for ln in resume_text.splitlines()
            if len(ln.strip()) > 30 and not ln.strip().startswith("#")
        ]
        merged_chunks = list(dict.fromkeys([*structured["bullets"], *prose_lines]))
        chunk_corpus = merged_chunks[:65] if merged_chunks else [resume_text]
        req_scores: list[float] = []
        for req in jd_reqs:
            sims = embeddings_engine.batch_similarity(req, chunk_corpus)
            best_sim = max(sims) if sims else 0.0
            best_idx = sims.index(best_sim) if sims else 0
            # Boost slightly when canonical skills in req also appear in resume
            req_skills = _extract_canonical_skills(req)
            skill_overlap = (
                len(req_skills & cv_canonical) / len(req_skills) if req_skills else best_sim
            )
            combined = min(1.0, 0.65 * best_sim + 0.35 * skill_overlap)
            req_scores.append(combined)
            status = "matched" if combined >= 0.58 else "partial" if combined >= 0.36 else "missing"
            requirement_matches.append(
                {
                    "requirement": req,
                    "score": round(combined * 100, 1),
                    "status": status,
                    "best_evidence": chunk_corpus[best_idx][:180] if status != "missing" else "",
                }
            )
        avg_req_sim = sum(req_scores) / len(req_scores)
        semantic_score = round((0.45 * overall_sem + 0.55 * avg_req_sim) * 100.0, 1)
    else:
        semantic_score = round(overall_sem * 100.0, 1)
    semantic_score = max(0.0, min(100.0, semantic_score))

    # ------------------------------------------------- 3. ATS Parseability & Structure (16%)
    parse_score = 100.0
    structure_issues: list[str] = []
    diag = layout_diagnostics or {}
    if diag.get("is_scanned_image_pdf"):
        parse_score -= 55
        structure_issues.append(
            "PDF escaneado sem texto selecionável (bloqueio crítico em ATS)."
            if is_pt
            else "Scanned image-only PDF with non-selectable text (critical ATS blocker)."
        )
    if diag.get("has_tables"):
        parse_score -= 15
        structure_issues.append(
            "Uso de tabelas detectado — pode embaralhar a leitura em Gupy/Workday/Taleo."
            if is_pt
            else "Tables detected — can scramble parsing in Workday/Taleo/Greenhouse."
        )
    if diag.get("suspected_multi_column"):
        parse_score -= 14
        structure_issues.append(
            "Layout em múltiplas colunas detectado — prefira 1 coluna limpa."
            if is_pt
            else "Multi-column layout detected — single-column is safer for ATS."
        )
    if diag.get("has_images"):
        parse_score -= 10
        structure_issues.append(
            "Imagens/ícones detectados — remova foto, gráficos e barras de skill."
            if is_pt
            else "Images/icons detected — remove photos, charts, and skill bars."
        )

    sections = set(structured["sections_detected"])
    required_sections = {"experience", "skills", "education"}
    missing_sections = sorted(required_sections - sections)
    if missing_sections:
        parse_score -= len(missing_sections) * 10
        structure_issues.append(
            f"Seções essenciais não identificadas claramente: {', '.join(missing_sections)}."
            if is_pt
            else f"Essential ATS sections not clearly labeled: {', '.join(missing_sections)}."
        )
    if "summary" not in sections:
        parse_score -= 6
    if not structured["email"]:
        parse_score -= 8
        structure_issues.append(
            "E-mail de contato não encontrado no cabeçalho."
            if is_pt
            else "Contact email not found in header."
        )
    if not structured["links"]:
        parse_score -= 4
    wc = structured["word_count"]
    if wc < 180:
        parse_score -= 18
        structure_issues.append(
            f"Currículo muito curto ({wc} palavras). Ideal entre 350 e 900 palavras."
            if is_pt
            else f"Resume is too short ({wc} words). Ideal ATS range is 350–900 words."
        )
    elif wc > 1250:
        parse_score -= 10
        structure_issues.append(
            f"Currículo extenso ({wc} palavras). Tente condensar para 1–2 páginas."
            if is_pt
            else f"Resume is lengthy ({wc} words). Aim for a crisp 1–2 pages."
        )
    parse_score = max(0.0, min(100.0, round(parse_score, 1)))

    # ------------------------------------------------- 4. Impact & Quantification (18%)
    bullets = structured["bullets"]
    prose_candidates = [
        ln.strip()
        for ln in resume_text.splitlines()
        if len(ln.strip()) > 35 and not ln.strip().startswith("#")
    ]
    candidate_lines = bullets if len(bullets) >= 6 else (prose_candidates or bullets)
    metric_lines = [ln for ln in candidate_lines if METRIC_RE.search(ln)]
    metric_ratio = len(metric_lines) / max(1, len(candidate_lines))

    all_strong_verbs = STRONG_ACTION_VERBS_PT | STRONG_ACTION_VERBS_EN
    strong_verb_lines = 0
    for ln in candidate_lines:
        first_words = re.findall(r"[a-zA-ZáéíóúàâêôãõçÁÉÍÓÚÀÂÊÔÃÕÇ]+", ln.lower())[:3]
        if any(w in all_strong_verbs for w in first_words):
            strong_verb_lines += 1
    verb_ratio = strong_verb_lines / max(1, len(candidate_lines))

    weak_hits = sum(len(re.findall(pat, resume_text, re.IGNORECASE)) for pat in WEAK_PHRASES)
    bullet_bonus = 15.0 if len(bullets) >= 6 else (8.0 if len(bullets) >= 3 else 0.0)
    impact_score = (
        min(50.0, metric_ratio * 95.0)
        + min(35.0, verb_ratio * 58.0)
        + bullet_bonus
        - min(20.0, weak_hits * 5.0)
    )
    impact_score = max(0.0, min(100.0, round(impact_score, 1)))

    # ------------------------------------------------- 5. Role & Seniority Alignment (10%)
    jd_seniority, jd_rank = _detect_seniority(f"{target_role}\n{job_description[:800]}")
    cv_seniority, cv_rank = _detect_seniority(resume_text[:1200])
    rank_diff = abs(jd_rank - cv_rank)
    seniority_base = 100.0 if rank_diff == 0 else (80.0 if rank_diff == 1 else 55.0)

    role_match_bonus = 0.0
    if target_role:
        role_tokens = [
            _norm(t)
            for t in re.findall(r"[A-Za-zÀ-ÿ0-9+#]+", target_role)
            if len(t) > 2 and t.lower() not in STOPWORDS
        ]
        if role_tokens:
            hits = sum(1 for t in role_tokens if t in norm_resume[:1500])
            role_match_bonus = (hits / len(role_tokens)) * 100.0
            role_score = round(0.5 * seniority_base + 0.5 * role_match_bonus, 1)
        else:
            role_score = seniority_base
    else:
        role_score = seniority_base

    # ------------------------------------------------- Weighted Overall Score
    overall = round(
        0.32 * keyword_score
        + 0.24 * semantic_score
        + 0.16 * parse_score
        + 0.18 * impact_score
        + 0.10 * role_score,
        1,
    )

    if overall >= 82:
        tier = "Excelente / Pronto para Enviar" if is_pt else "Excellent / Ready to Apply"
    elif overall >= 68:
        tier = "Bom / Pequenos Ajustes Recomendados" if is_pt else "Good / Minor Tailoring Recommended"
    elif overall >= 50:
        tier = "Moderado / Precisa Otimização ATS" if is_pt else "Moderate / Needs ATS Optimization"
    else:
        tier = "Baixo / Risco Alto de Filtro ATS" if is_pt else "Low / High ATS Rejection Risk"

    # ------------------------------------------------- Actionable Recommendations
    recommendations: list[dict[str, str]] = []
    if missing_canonical:
        top_missing = ", ".join(missing_canonical[:8])
        recommendations.append(
            {
                "priority": "high",
                "category": "keywords",
                "title": "Adicionar competências críticas da vaga" if is_pt else "Add critical missing job skills",
                "detail": (
                    f"Inclua (se você realmente tiver vivência) nos bullets e na seção de Skills: {top_missing}."
                    if is_pt
                    else f"Naturally weave these missing skills (where truthful) into bullets and Skills: {top_missing}."
                ),
            }
        )
    if metric_ratio < 0.35:
        recommendations.append(
            {
                "priority": "high",
                "category": "impact",
                "title": "Quantificar resultados com métricas (XYZ/STAR)" if is_pt else "Quantify achievements with metrics (XYZ/STAR)",
                "detail": (
                    f"Apenas {len(metric_lines)} de {len(candidate_lines)} itens possuem números (%, R$, tempo, escala). Recrutadores e ATS priorizam impacto mensurável."
                    if is_pt
                    else f"Only {len(metric_lines)} of {len(candidate_lines)} bullets contain numbers (%, $, latency, users). Quantify outcomes."
                ),
            }
        )
    if weak_hits > 0:
        recommendations.append(
            {
                "priority": "medium",
                "category": "impact",
                "title": "Substituir frases passivas por verbos de ação" if is_pt else "Replace passive phrases with strong action verbs",
                "detail": (
                    f"Detectadas {weak_hits} expressões passivas ('responsável por', 'ajudei a'). Troque por 'Arquitetei', 'Reduzi', 'Liderei', 'Implementei'."
                    if is_pt
                    else f"Detected {weak_hits} passive phrases ('responsible for', 'worked on'). Use 'Architected', 'Reduced', 'Led', 'Delivered'."
                ),
            }
        )
    for issue in structure_issues[:3]:
        recommendations.append(
            {
                "priority": "high" if diag.get("is_scanned_image_pdf") else "medium",
                "category": "structure",
                "title": "Ajuste de compatibilidade ATS" if is_pt else "ATS formatting fix",
                "detail": issue,
            }
        )
    if resume_lang != jd_lang and job_description:
        recommendations.append(
            {
                "priority": "high",
                "category": "language",
                "title": "Idioma diferente entre Currículo e Vaga" if is_pt else "Language mismatch between Resume and Job",
                "detail": (
                    f"Currículo em {resume_lang} e vaga em {jd_lang}. Use o tradutor/localizador ATS para alinhar ao idioma exato da vaga."
                    if is_pt
                    else f"Resume is in {resume_lang} while the job is in {jd_lang}. Use the ATS localizer to match the job's language."
                ),
            }
        )

    dimensions = [
        {
            "key": "keywords_skills",
            "label": "Keywords & Hard Skills" if not is_pt else "Palavras-chave & Skills",
            "score": keyword_score,
            "weight": 32,
        },
        {
            "key": "semantic_alignment",
            "label": "Semantic Alignment" if not is_pt else "Aderência Semântica (IA)",
            "score": semantic_score,
            "weight": 24,
        },
        {
            "key": "impact_metrics",
            "label": "Impact & Metrics" if not is_pt else "Impacto & Métricas",
            "score": impact_score,
            "weight": 18,
        },
        {
            "key": "ats_parseability",
            "label": "ATS Structure & Parsing" if not is_pt else "Estrutura & Leitura ATS",
            "score": parse_score,
            "weight": 16,
        },
        {
            "key": "role_seniority",
            "label": "Role & Seniority Fit" if not is_pt else "Cargo & Senioridade",
            "score": role_score,
            "weight": 10,
        },
    ]

    return {
        "overall_score": overall,
        "tier": tier,
        "resume_language": resume_lang,
        "job_language": jd_lang,
        "embedding_backend": embeddings_engine.active_backend,
        "dimensions": dimensions,
        "keywords": {
            "matched_skills": matched_canonical,
            "missing_skills": missing_canonical,
            "matched_domain_terms": matched_dynamic,
            "missing_domain_terms": missing_dynamic,
            "extra_resume_skills": extra_cv_skills[:18],
        },
        "requirement_matches": requirement_matches,
        "structure": {
            "word_count": wc,
            "bullet_count": len(bullets),
            "quantified_bullets": len(metric_lines),
            "weak_phrases_count": weak_hits,
            "sections_detected": structured["sections_detected"],
            "missing_sections": missing_sections,
            "layout_issues": structure_issues,
            "contact_found": {
                "name": bool(structured["name"]),
                "email": bool(structured["email"]),
                "phone": bool(structured["phone"]),
                "links": len(structured["links"]),
            },
        },
        "seniority": {
            "detected_resume": cv_seniority,
            "detected_job": jd_seniority,
        },
        "recommendations": recommendations,
    }
