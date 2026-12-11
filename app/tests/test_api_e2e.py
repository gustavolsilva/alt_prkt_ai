"""End-to-End FastAPI REST, SSE Streaming, Export, and WebSocket Copilot Tests."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.db.database import db
from backend.engines.cv_exporter import export_resume_pdf
from backend.main import app


@pytest.fixture(autouse=True)
def isolated_db(tmp_path: Path):
    """Use an isolated temporary SQLite database for every test."""
    original_path = db.db_path
    db.db_path = tmp_path / "test_alt_prkt.db"
    yield
    db.db_path = original_path


def test_system_health_diagnostics_and_settings() -> None:
    with TestClient(app) as client:
        r = client.get("/api/system/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"

        d = client.get("/api/system/diagnostics")
        assert d.status_code == 200
        body = d.json()
        assert "local_engines" in body
        assert "routing" in body

        ov = client.get("/api/system/overview")
        assert ov.status_code == 200
        assert ov.json()["counts"]["resumes"] == 0


def test_resume_upload_ats_optimize_and_export_flow() -> None:
    sample_md = """# Joao Pereira
joao@example.com | linkedin.com/in/joao

## Resumo
Engenheiro de Dados com 5 anos de experiência em Python, SQL, Spark, Airflow e AWS.

## Experiência Profissional
### Engenheiro de Dados Sênior — DataCorp (2021 - Atual)
- Construí pipelines ETL em Python, Spark e Airflow processando 2TB/dia com redução de 40% em custo AWS.
- Otimizei consultas SQL no BigQuery e PostgreSQL reduzindo tempo de relatórios em 55%.

## Competências
Python, SQL, Spark, Airflow, AWS, PostgreSQL, Docker, Git

## Formação
Sistemas de Informação — UFMG
"""
    pdf_bytes = export_resume_pdf(sample_md)

    with TestClient(app) as client:
        # Upload PDF
        up = client.post(
            "/api/resumes/upload",
            files={"file": ("joao_cv.pdf", pdf_bytes, "application/pdf")},
            data={"title": "CV Joao Data", "is_master": "true"},
        )
        assert up.status_code == 200
        resume = up.json()
        assert resume["is_master"] is True
        assert "Airflow" in resume["raw_text"]

        # Create Job
        job_resp = client.post(
            "/api/jobs",
            json={
                "title": "Senior Data Engineer",
                "company": "GlobalBank",
                "description": "Need strong Python, SQL, Airflow, Spark, dbt, AWS, and Docker skills.",
            },
        )
        assert job_resp.status_code == 200
        job = job_resp.json()

        # Analyze ATS
        ats = client.post(
            "/api/ats/analyze",
            json={"resume_id": resume["id"], "job_id": job["id"], "language": "en-US"},
        )
        assert ats.status_code == 200
        report = ats.json()["analysis"]
        assert 0 <= report["overall_score"] <= 100
        assert "python" in report["keywords"]["matched_skills"]

        # Optimize (works even offline with deterministic blueprint fallback)
        opt = client.post(
            "/api/ats/optimize",
            json={"resume_id": resume["id"], "job_id": job["id"], "language": "en-US"},
        )
        assert opt.status_code == 200
        opt_body = opt.json()
        assert opt_body["optimization"]["optimized_resume_markdown"]

        # Apply user-confirmed missing skills & recommendations
        applied = client.post(
            "/api/ats/apply-suggestions",
            json={
                "resume_id": resume["id"],
                "job_id": job["id"],
                "confirmed_skills": ["dbt"],
                "applied_recommendations": [
                    {
                        "category": "keywords",
                        "title": "Add confirmed skills",
                        "detail": "Include dbt where applicable.",
                    }
                ],
                "target_pages": 2,
                "language": "en-US",
            },
        )
        assert applied.status_code == 200
        app_body = applied.json()
        assert "dbt" in app_body["optimization"]["optimized_resume_markdown"].lower()

        # Export PDF & DOCX
        exp_pdf = client.post(
            "/api/ats/export/pdf",
            json={"markdown_text": sample_md, "filename": "joao_ats"},
        )
        assert exp_pdf.status_code == 200
        assert exp_pdf.content.startswith(b"%PDF")

        exp_docx = client.post(
            "/api/ats/export/docx",
            json={"markdown_text": sample_md, "filename": "joao_ats"},
        )
        assert exp_docx.status_code == 200
        assert len(exp_docx.content) > 4000


def test_mock_interview_lifecycle_and_scorecard() -> None:
    with TestClient(app) as client:
        start = client.post(
            "/api/mock/sessions",
            json={
                "role_title": "Staff Backend Engineer",
                "company": "Acme",
                "interview_type": "behavioral",
                "seniority": "staff",
                "language": "en-US",
            },
        )
        assert start.status_code == 200
        sess = start.json()
        assert len(sess["messages"]) == 1

        # Stream a reply turn
        reply = client.post(
            f"/api/mock/sessions/{sess['id']}/reply",
            json={
                "answer": "I led the database sharding migration across 4 teams and reduced p99 latency by 58% while serving 200k RPS."
            },
        )
        assert reply.status_code == 200
        assert "done" in reply.text

        # Finish & Scorecard
        fin = client.post(f"/api/mock/sessions/{sess['id']}/finish")
        assert fin.status_code == 200
        finished = fin.json()
        assert finished["status"] == "completed"
        assert 0 <= finished["scorecard"]["overall_score"] <= 100


def test_live_copilot_websocket_and_story_bank_rag() -> None:
    with TestClient(app) as client:
        # Seed Story Bank
        st = client.post(
            "/api/prep/stories",
            json={
                "title": "Zero-downtime Kafka migration",
                "category": "architecture",
                "tags": ["kafka", "microservices", "scale"],
                "situation": "Legacy RabbitMQ broker hit memory limits.",
                "task": "Migrate 15 services to Kafka with zero dropped events.",
                "action": "Built dual-write consumers with shadow validation.",
                "result": "Zero lost messages and 4x throughput increase.",
                "metrics": "4x throughput, 0 downtime",
                "language": "en-US",
            },
        )
        assert st.status_code == 200

        # Create Live Copilot session
        cs = client.post(
            "/api/copilot/sessions",
            json={"role_title": "Senior Backend Engineer", "company": "Stripe", "language": "en-US"},
        )
        assert cs.status_code == 200
        cid = cs.json()["id"]

        # Test WebSocket real-time transcript + auto question detection + streamed answer
        with client.websocket_connect(f"/api/copilot/ws/{cid}") as ws:
            hello = ws.receive_json()
            assert hello["type"] == "connected"

            ws.send_json(
                {
                    "action": "transcript",
                    "speaker": "interviewer",
                    "text": "Tell me about a time you migrated a high-throughput messaging architecture?",
                }
            )
            events = []
            for _ in range(12):
                ev = ws.receive_json()
                events.append(ev)
                if ev["type"] == "answer_done":
                    break
            types = [e["type"] for e in events]
            assert "transcript" in types
            assert "answer_start" in types
            assert "answer_done" in types

        # End & debrief
        end_resp = client.post(f"/api/copilot/sessions/{cid}/end")
        assert end_resp.status_code == 200
        assert end_resp.json()["summary"]["thank_you_email"]


def test_prep_question_bank_and_story_match() -> None:
    with TestClient(app) as client:
        qb = client.post(
            "/api/prep/questions/generate",
            json={"role_title": "Product Manager", "seniority": "senior", "language": "pt-BR", "count": 5},
        )
        assert qb.status_code == 200
        assert len(qb.json()["items"]) >= 3


def test_resume_duplicate_title_sequential_and_replace() -> None:
    with TestClient(app) as client:
        r1 = client.post(
            "/api/resumes",
            json={"title": "CV Teste", "raw_text": "Python AWS SQL Senior Engineer experience"},
        )
        assert r1.status_code == 200
        assert r1.json()["title"] == "CV Teste"

        # Auto-sequential title when duplicate without replace_existing
        r2 = client.post(
            "/api/resumes",
            json={"title": "CV Teste", "raw_text": "Python AWS SQL Staff Engineer experience"},
        )
        assert r2.status_code == 200
        assert r2.json()["title"] == "CV Teste (2)"

        # Replace existing when replace_existing=True
        r3 = client.post(
            "/api/resumes",
            json={
                "title": "CV Teste",
                "raw_text": "Python AWS SQL Principal Engineer updated",
                "replace_existing": True,
            },
        )
        assert r3.status_code == 200
        assert r3.json()["id"] == r1.json()["id"]
        assert "Principal" in r3.json()["raw_text"]
