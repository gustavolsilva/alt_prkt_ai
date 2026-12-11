"""Unit & Round-Trip Tests for Bilingual (PT-BR & EN) ATS Engine, Parser, and PDF/DOCX Exporters."""

from __future__ import annotations

from backend.engines.ats_scorer import analyze_ats
from backend.engines.cv_exporter import export_resume_docx, export_resume_pdf
from backend.engines.cv_parser import detect_language, parse_uploaded_resume
from backend.engines.embeddings import embeddings_engine
from backend.engines.speech import is_interview_question
from backend.services.resume_service import _is_hallucinated_mock_cv

SAMPLE_RESUME_PT = """# Ana Carolina Silva
ana.silva@email.com | +55 11 98765-4321 | linkedin.com/in/anasilva

## Resumo Profissional
Engenheira de Software Sênior com 7 anos de experiência em Python, FastAPI, PostgreSQL, Docker, Kubernetes e AWS.

## Experiência Profissional
### Tech Lead Backend — PayFlow (2022 - Atual)
- Arquitetei microsserviços em Python e FastAPI processando 45.000 req/s com 99.98% de disponibilidade.
- Reduzi a latência P95 de APIs críticas em 62% otimizando consultas PostgreSQL e cache Redis.
- Liderei squad de 6 engenheiros implementando pipelines CI/CD com GitHub Actions e observabilidade Grafana.

### Desenvolvedora Backend Sênior — CloudLabs (2019 - 2022)
- Migrei 12 serviços legados para Docker e Kubernetes (AWS EKS), reduzindo custos de nuvem em 34%.
- Implementei testes automatizados com pytest elevando a cobertura para 88%.

## Competências Técnicas
Python, FastAPI, PostgreSQL, Redis, Docker, Kubernetes, AWS, CI/CD, GitHub Actions, Pytest, Microsserviços, Liderança Técnica

## Formação Acadêmica
Bacharelado em Engenharia da Computação — UNICAMP
"""

SAMPLE_JOB_PT = """Engenheiro(a) de Software Sênior — Backend & Plataforma
Requisitos:
- Forte experiência com Python, FastAPI e arquitetura de microsserviços REST.
- Domínio de PostgreSQL, Redis, Docker, Kubernetes e AWS.
- Experiência com CI/CD, observabilidade (Grafana/Prometheus) e testes automatizados.
- Experiência em liderança técnica e mentoria de times.
- Diferenciais: Terraform, LLMs / IA Generativa e Inglês fluente.
"""

SAMPLE_JOB_EN = """Senior Backend Software Engineer
Requirements:
- 5+ years building scalable Python APIs (FastAPI or Django) and microservices.
- Production experience with PostgreSQL, Redis, Docker, Kubernetes (K8s), and AWS.
- Strong CI/CD automation, observability, and automated testing (pytest).
- Nice to have: Terraform, LLM / RAG systems.
"""


def test_language_detection_pt_and_en() -> None:
    assert detect_language(SAMPLE_RESUME_PT) == "pt-BR"
    assert detect_language(SAMPLE_JOB_EN) == "en-US"


def test_auto_language_locks_to_resume_language() -> None:
    english_cv = """# John Doe
john@example.com
## Professional Summary
Senior Software Engineer with 6 years of experience in Python, AWS, and PostgreSQL.
## Experience
- Led backend microservices development and reduced latency by 40%.
## Skills
Python, AWS, PostgreSQL, Docker
## Education
B.S. in Computer Science"""
    report = analyze_ats(
        resume_text=english_cv,
        job_description=SAMPLE_JOB_PT,
        output_language="auto",
    )
    assert report["resume_language"] == "en-US"
    # Recommendations & dimension labels must match the CV's own detected language (en-US)
    assert report["dimensions"][0]["label"] == "Keywords & Hard Skills"


def test_ats_analysis_high_fit_pt() -> None:
    report = analyze_ats(
        resume_text=SAMPLE_RESUME_PT,
        job_description=SAMPLE_JOB_PT,
        target_role="Engenheira de Software Sênior",
        output_language="pt-BR",
    )
    assert report["overall_score"] >= 70.0
    assert "python" in report["keywords"]["matched_skills"]
    assert "kubernetes" in report["keywords"]["matched_skills"]
    assert "terraform" in report["keywords"]["missing_skills"]
    assert report["structure"]["quantified_bullets"] >= 4
    assert len(report["dimensions"]) == 5
    assert len(report["requirement_matches"]) >= 3


def test_ats_analysis_cross_language_pt_cv_vs_en_jd() -> None:
    report = analyze_ats(
        resume_text=SAMPLE_RESUME_PT,
        job_description=SAMPLE_JOB_EN,
        target_role="Senior Backend Engineer",
        output_language="en-US",
    )
    assert report["resume_language"] == "pt-BR"
    assert report["job_language"] == "en-US"
    # Bilingual synonym map matches PT microsserviços <-> EN microservices, etc.
    assert "microservices" in report["keywords"]["matched_skills"]
    assert "python" in report["keywords"]["matched_skills"]
    # Should proactively recommend aligning language
    categories = [r["category"] for r in report["recommendations"]]
    assert "language" in categories


def test_pdf_and_docx_export_and_parse_roundtrip() -> None:
    pdf_bytes = export_resume_pdf(SAMPLE_RESUME_PT, template="modern_indigo")
    assert pdf_bytes.startswith(b"%PDF")
    parsed_pdf_text, structured_pdf, diag_pdf = parse_uploaded_resume(pdf_bytes, "optimized.pdf")
    assert "Ana Carolina Silva" in parsed_pdf_text
    assert "FastAPI" in parsed_pdf_text
    assert diag_pdf["is_scanned_image_pdf"] is False
    assert diag_pdf["has_tables"] is False
    assert structured_pdf["email"] == "ana.silva@email.com"

    docx_bytes = export_resume_docx(SAMPLE_RESUME_PT, template="executive")
    assert len(docx_bytes) > 5000
    parsed_docx_text, structured_docx, diag_docx = parse_uploaded_resume(docx_bytes, "optimized.docx")
    assert "Ana Carolina Silva" in parsed_docx_text
    assert diag_docx["has_tables"] is False
    assert structured_docx["word_count"] >= 80


def test_story_bank_semantic_retrieval() -> None:
    stories = [
        {
            "id": "s1",
            "title": "PostgreSQL latency cut by 62%",
            "category": "architecture",
            "tags": ["postgresql", "redis", "performance"],
            "situation": "Checkout API slowed down during Black Friday.",
            "task": "Keep P95 under 120ms.",
            "action": "Added composite indexes and Redis read-through caching.",
            "result": "Cut latency by 62% with zero downtime.",
            "metrics": "-62% P95 latency",
        },
        {
            "id": "s2",
            "title": "Aligning PM and Design conflict",
            "category": "conflict",
            "tags": ["stakeholders", "product", "communication"],
            "situation": "PM and Design disagreed on launch scope.",
            "task": "Unblock Q3 release.",
            "action": "Facilitated an impact-effort workshop with user metrics.",
            "result": "Shipped MVP 2 weeks early.",
            "metrics": "+18% activation",
        },
    ]
    ranked = embeddings_engine.retrieve_relevant_stories(
        "Tell me about a time you resolved a disagreement with stakeholders", stories, top_k=2
    )
    assert ranked[0]["id"] == "s2"


def test_bilingual_question_detector() -> None:
    assert is_interview_question("Me conte sobre um projeto desafiador que você liderou.") is True
    assert is_interview_question("Tell me about a time you handled a production incident.") is True
    assert is_interview_question("How would you design a rate limiter?") is True
    assert is_interview_question("Ok, sounds good.") is False


def test_hallucinated_mock_cv_guardrail() -> None:
    mock_cv = """# Associate Forward Deployed Engineer Candidate
**Contact:** | San Francisco, CA | (555) 123-4567 | email@example.com | LinkedIn.com/in/yourname
"""
    assert _is_hallucinated_mock_cv(SAMPLE_RESUME_PT, mock_cv) is True
    assert _is_hallucinated_mock_cv(SAMPLE_RESUME_PT, SAMPLE_RESUME_PT) is False


def test_bold_headings_and_prose_metrics_do_not_drop_score() -> None:
    bold_cv = """# Maria Oliveira
maria@example.com

**Professional Summary**
Senior Data Engineer with 8 years of experience in Python, AWS, SQL, and TypeScript.

**Skills**
- Python, AWS, SQL, TypeScript, GCP, CI/CD

**Professional Experience**
Lead Data Engineer at Acme Corp (2021 - Present)
Architected ETL pipelines processing 5TB/day with 99.95% SLA and cut AWS costs by 38%.
1. Led a team of 6 engineers and reduced API P95 latency by 55% using Redis.

**Education**
B.S. Computer Science
"""
    report = analyze_ats(bold_cv, SAMPLE_JOB_EN, output_language="en-US")
    assert "skills" in report["structure"]["sections_detected"]
    assert report["structure"]["missing_sections"] == []
    assert report["structure"]["quantified_bullets"] >= 2
