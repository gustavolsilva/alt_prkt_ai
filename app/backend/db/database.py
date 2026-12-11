"""Async SQLite database layer for Resumes, Jobs, ATS Reports, Interviews, and Story Bank."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import aiosqlite

from backend.config import DB_PATH, settings

SCHEMA_SQL = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS resumes (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    language TEXT NOT NULL DEFAULT 'pt-BR',
    source_filename TEXT DEFAULT '',
    raw_text TEXT NOT NULL,
    structured_json TEXT NOT NULL DEFAULT '{}',
    layout_diagnostics_json TEXT NOT NULL DEFAULT '{}',
    is_master INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    company TEXT NOT NULL DEFAULT '',
    seniority TEXT NOT NULL DEFAULT 'mid',
    language TEXT NOT NULL DEFAULT 'pt-BR',
    description TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ats_reports (
    id TEXT PRIMARY KEY,
    resume_id TEXT,
    job_id TEXT,
    language TEXT NOT NULL DEFAULT 'pt-BR',
    overall_score REAL NOT NULL,
    report_json TEXT NOT NULL,
    optimized_text TEXT DEFAULT '',
    optimization_json TEXT DEFAULT '{}',
    created_at TEXT NOT NULL,
    FOREIGN KEY (resume_id) REFERENCES resumes(id) ON DELETE SET NULL,
    FOREIGN KEY (job_id) REFERENCES jobs(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS story_bank (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    language TEXT NOT NULL DEFAULT 'pt-BR',
    category TEXT NOT NULL DEFAULT 'leadership',
    tags_json TEXT NOT NULL DEFAULT '[]',
    situation TEXT NOT NULL,
    task TEXT NOT NULL,
    action TEXT NOT NULL,
    result TEXT NOT NULL,
    metrics TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS mock_sessions (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    resume_id TEXT,
    job_id TEXT,
    role_title TEXT NOT NULL,
    company TEXT NOT NULL DEFAULT '',
    interview_type TEXT NOT NULL DEFAULT 'behavioral',
    seniority TEXT NOT NULL DEFAULT 'mid',
    interviewer_style TEXT NOT NULL DEFAULT 'balanced',
    language TEXT NOT NULL DEFAULT 'pt-BR',
    status TEXT NOT NULL DEFAULT 'active',
    config_json TEXT NOT NULL DEFAULT '{}',
    messages_json TEXT NOT NULL DEFAULT '[]',
    scorecard_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (resume_id) REFERENCES resumes(id) ON DELETE SET NULL,
    FOREIGN KEY (job_id) REFERENCES jobs(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS copilot_sessions (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    resume_id TEXT,
    job_id TEXT,
    role_title TEXT NOT NULL DEFAULT '',
    company TEXT NOT NULL DEFAULT '',
    language TEXT NOT NULL DEFAULT 'pt-BR',
    status TEXT NOT NULL DEFAULT 'active',
    transcript_json TEXT NOT NULL DEFAULT '[]',
    suggestions_json TEXT NOT NULL DEFAULT '[]',
    summary_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (resume_id) REFERENCES resumes(id) ON DELETE SET NULL,
    FOREIGN KEY (job_id) REFERENCES jobs(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS prep_banks (
    id TEXT PRIMARY KEY,
    role_title TEXT NOT NULL,
    company TEXT NOT NULL DEFAULT '',
    seniority TEXT NOT NULL DEFAULT 'mid',
    language TEXT NOT NULL DEFAULT 'pt-BR',
    items_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL
);
"""


def utc_now() -> str:
    return datetime.now(UTC).isoformat()


def new_id(prefix: str = "") -> str:
    raw = uuid.uuid4().hex[:12]
    return f"{prefix}_{raw}" if prefix else raw


class Database:
    """Lightweight async SQLite repository."""

    def __init__(self, db_path: Path | str | None = None) -> None:
        self.db_path = Path(db_path) if db_path else DB_PATH

    async def init(self) -> None:
        settings.ensure_dirs()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        async with aiosqlite.connect(self.db_path) as conn:
            await conn.executescript(SCHEMA_SQL)
            await conn.commit()

    async def _fetchall(self, query: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as conn:
            conn.row_factory = aiosqlite.Row
            cursor = await conn.execute(query, params)
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]

    async def _fetchone(self, query: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
        async with aiosqlite.connect(self.db_path) as conn:
            conn.row_factory = aiosqlite.Row
            cursor = await conn.execute(query, params)
            row = await cursor.fetchone()
            return dict(row) if row else None

    async def _execute(self, query: str, params: tuple[Any, ...] = ()) -> None:
        async with aiosqlite.connect(self.db_path) as conn:
            await conn.execute(query, params)
            await conn.commit()

    # ------------------------------------------------------------------ Resumes
    async def create_resume(
        self,
        title: str,
        raw_text: str,
        language: str = "pt-BR",
        source_filename: str = "",
        structured: dict[str, Any] | None = None,
        layout_diagnostics: dict[str, Any] | None = None,
        is_master: bool = False,
    ) -> dict[str, Any]:
        rid = new_id("res")
        now = utc_now()
        if is_master:
            await self._execute("UPDATE resumes SET is_master = 0")
        await self._execute(
            """
            INSERT INTO resumes (
                id, title, language, source_filename, raw_text,
                structured_json, layout_diagnostics_json, is_master, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                rid,
                title,
                language,
                source_filename,
                raw_text,
                json.dumps(structured or {}, ensure_ascii=False),
                json.dumps(layout_diagnostics or {}, ensure_ascii=False),
                1 if is_master else 0,
                now,
                now,
            ),
        )
        return await self.get_resume(rid)  # type: ignore[return-value]

    async def update_resume(self, rid: str, **fields: Any) -> dict[str, Any] | None:
        existing = await self.get_resume(rid)
        if not existing:
            return None
        title = fields.get("title", existing["title"])
        language = fields.get("language", existing["language"])
        raw_text = fields.get("raw_text", existing["raw_text"])
        structured = fields.get("structured", existing["structured"])
        layout_diagnostics = fields.get("layout_diagnostics", existing["layout_diagnostics"])
        is_master = fields.get("is_master", existing["is_master"])
        if is_master:
            await self._execute("UPDATE resumes SET is_master = 0 WHERE id != ?", (rid,))
        await self._execute(
            """
            UPDATE resumes
            SET title = ?, language = ?, raw_text = ?,
                structured_json = ?, layout_diagnostics_json = ?,
                is_master = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                title,
                language,
                raw_text,
                json.dumps(structured, ensure_ascii=False),
                json.dumps(layout_diagnostics, ensure_ascii=False),
                1 if is_master else 0,
                utc_now(),
                rid,
            ),
        )
        return await self.get_resume(rid)

    def _hydrate_resume(self, row: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": row["id"],
            "title": row["title"],
            "language": row["language"],
            "source_filename": row["source_filename"],
            "raw_text": row["raw_text"],
            "structured": json.loads(row["structured_json"] or "{}"),
            "layout_diagnostics": json.loads(row["layout_diagnostics_json"] or "{}"),
            "is_master": bool(row["is_master"]),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    async def get_resume(self, rid: str) -> dict[str, Any] | None:
        row = await self._fetchone("SELECT * FROM resumes WHERE id = ?", (rid,))
        return self._hydrate_resume(row) if row else None

    async def list_resumes(self) -> list[dict[str, Any]]:
        rows = await self._fetchall(
            "SELECT * FROM resumes ORDER BY is_master DESC, updated_at DESC"
        )
        return [self._hydrate_resume(r) for r in rows]

    async def delete_resume(self, rid: str) -> bool:
        existing = await self.get_resume(rid)
        if not existing:
            return False
        await self._execute("DELETE FROM resumes WHERE id = ?", (rid,))
        return True

    # --------------------------------------------------------------------- Jobs
    async def create_job(
        self,
        title: str,
        description: str,
        company: str = "",
        seniority: str = "mid",
        language: str = "pt-BR",
    ) -> dict[str, Any]:
        jid = new_id("job")
        now = utc_now()
        await self._execute(
            """
            INSERT INTO jobs (id, title, company, seniority, language, description, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (jid, title, company, seniority, language, description, now),
        )
        return await self.get_job(jid)  # type: ignore[return-value]

    async def get_job(self, jid: str) -> dict[str, Any] | None:
        return await self._fetchone("SELECT * FROM jobs WHERE id = ?", (jid,))

    async def list_jobs(self) -> list[dict[str, Any]]:
        return await self._fetchall("SELECT * FROM jobs ORDER BY created_at DESC")

    async def delete_job(self, jid: str) -> bool:
        existing = await self.get_job(jid)
        if not existing:
            return False
        await self._execute("DELETE FROM jobs WHERE id = ?", (jid,))
        return True

    # -------------------------------------------------------------- ATS Reports
    async def save_ats_report(
        self,
        overall_score: float,
        report: dict[str, Any],
        resume_id: str | None = None,
        job_id: str | None = None,
        language: str = "pt-BR",
        optimized_text: str = "",
        optimization: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        aid = new_id("ats")
        now = utc_now()
        await self._execute(
            """
            INSERT INTO ats_reports (
                id, resume_id, job_id, language, overall_score,
                report_json, optimized_text, optimization_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                aid,
                resume_id,
                job_id,
                language,
                overall_score,
                json.dumps(report, ensure_ascii=False),
                optimized_text,
                json.dumps(optimization or {}, ensure_ascii=False),
                now,
            ),
        )
        return await self.get_ats_report(aid)  # type: ignore[return-value]

    def _hydrate_ats_report(self, row: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": row["id"],
            "resume_id": row["resume_id"],
            "job_id": row["job_id"],
            "language": row["language"],
            "overall_score": row["overall_score"],
            "report": json.loads(row["report_json"] or "{}"),
            "optimized_text": row["optimized_text"],
            "optimization": json.loads(row["optimization_json"] or "{}"),
            "created_at": row["created_at"],
        }

    async def get_ats_report(self, aid: str) -> dict[str, Any] | None:
        row = await self._fetchone("SELECT * FROM ats_reports WHERE id = ?", (aid,))
        return self._hydrate_ats_report(row) if row else None

    async def list_ats_reports(self, limit: int = 25) -> list[dict[str, Any]]:
        rows = await self._fetchall(
            "SELECT * FROM ats_reports ORDER BY created_at DESC LIMIT ?", (limit,)
        )
        return [self._hydrate_ats_report(r) for r in rows]

    # --------------------------------------------------------------- Story Bank
    async def create_story(
        self,
        title: str,
        situation: str,
        task: str,
        action: str,
        result: str,
        metrics: str = "",
        category: str = "leadership",
        tags: list[str] | None = None,
        language: str = "pt-BR",
    ) -> dict[str, Any]:
        sid = new_id("str")
        now = utc_now()
        await self._execute(
            """
            INSERT INTO story_bank (
                id, title, language, category, tags_json,
                situation, task, action, result, metrics, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                sid,
                title,
                language,
                category,
                json.dumps(tags or [], ensure_ascii=False),
                situation,
                task,
                action,
                result,
                metrics,
                now,
                now,
            ),
        )
        return await self.get_story(sid)  # type: ignore[return-value]

    def _hydrate_story(self, row: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": row["id"],
            "title": row["title"],
            "language": row["language"],
            "category": row["category"],
            "tags": json.loads(row["tags_json"] or "[]"),
            "situation": row["situation"],
            "task": row["task"],
            "action": row["action"],
            "result": row["result"],
            "metrics": row["metrics"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    async def get_story(self, sid: str) -> dict[str, Any] | None:
        row = await self._fetchone("SELECT * FROM story_bank WHERE id = ?", (sid,))
        return self._hydrate_story(row) if row else None

    async def list_stories(self) -> list[dict[str, Any]]:
        rows = await self._fetchall("SELECT * FROM story_bank ORDER BY updated_at DESC")
        return [self._hydrate_story(r) for r in rows]

    async def update_story(self, sid: str, **fields: Any) -> dict[str, Any] | None:
        existing = await self.get_story(sid)
        if not existing:
            return None
        merged = {**existing, **fields}
        await self._execute(
            """
            UPDATE story_bank
            SET title = ?, language = ?, category = ?, tags_json = ?,
                situation = ?, task = ?, action = ?, result = ?, metrics = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                merged["title"],
                merged["language"],
                merged["category"],
                json.dumps(merged["tags"], ensure_ascii=False),
                merged["situation"],
                merged["task"],
                merged["action"],
                merged["result"],
                merged["metrics"],
                utc_now(),
                sid,
            ),
        )
        return await self.get_story(sid)

    async def delete_story(self, sid: str) -> bool:
        existing = await self.get_story(sid)
        if not existing:
            return False
        await self._execute("DELETE FROM story_bank WHERE id = ?", (sid,))
        return True

    # ------------------------------------------------------------ Mock Sessions
    async def create_mock_session(
        self,
        title: str,
        role_title: str,
        company: str = "",
        interview_type: str = "behavioral",
        seniority: str = "mid",
        interviewer_style: str = "balanced",
        language: str = "pt-BR",
        resume_id: str | None = None,
        job_id: str | None = None,
        config: dict[str, Any] | None = None,
        messages: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        mid = new_id("mock")
        now = utc_now()
        await self._execute(
            """
            INSERT INTO mock_sessions (
                id, title, resume_id, job_id, role_title, company,
                interview_type, seniority, interviewer_style, language,
                status, config_json, messages_json, scorecard_json, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'active', ?, ?, '{}', ?, ?)
            """,
            (
                mid,
                title,
                resume_id,
                job_id,
                role_title,
                company,
                interview_type,
                seniority,
                interviewer_style,
                language,
                json.dumps(config or {}, ensure_ascii=False),
                json.dumps(messages or [], ensure_ascii=False),
                now,
                now,
            ),
        )
        return await self.get_mock_session(mid)  # type: ignore[return-value]

    def _hydrate_mock(self, row: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": row["id"],
            "title": row["title"],
            "resume_id": row["resume_id"],
            "job_id": row["job_id"],
            "role_title": row["role_title"],
            "company": row["company"],
            "interview_type": row["interview_type"],
            "seniority": row["seniority"],
            "interviewer_style": row["interviewer_style"],
            "language": row["language"],
            "status": row["status"],
            "config": json.loads(row["config_json"] or "{}"),
            "messages": json.loads(row["messages_json"] or "[]"),
            "scorecard": json.loads(row["scorecard_json"] or "{}"),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    async def get_mock_session(self, mid: str) -> dict[str, Any] | None:
        row = await self._fetchone("SELECT * FROM mock_sessions WHERE id = ?", (mid,))
        return self._hydrate_mock(row) if row else None

    async def list_mock_sessions(self) -> list[dict[str, Any]]:
        rows = await self._fetchall("SELECT * FROM mock_sessions ORDER BY updated_at DESC")
        return [self._hydrate_mock(r) for r in rows]

    async def update_mock_session(
        self,
        mid: str,
        messages: list[dict[str, Any]] | None = None,
        status: str | None = None,
        scorecard: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        existing = await self.get_mock_session(mid)
        if not existing:
            return None
        await self._execute(
            """
            UPDATE mock_sessions
            SET messages_json = ?, status = ?, scorecard_json = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                json.dumps(
                    messages if messages is not None else existing["messages"],
                    ensure_ascii=False,
                ),
                status or existing["status"],
                json.dumps(
                    scorecard if scorecard is not None else existing["scorecard"],
                    ensure_ascii=False,
                ),
                utc_now(),
                mid,
            ),
        )
        return await self.get_mock_session(mid)

    async def delete_mock_session(self, mid: str) -> bool:
        existing = await self.get_mock_session(mid)
        if not existing:
            return False
        await self._execute("DELETE FROM mock_sessions WHERE id = ?", (mid,))
        return True

    # --------------------------------------------------------- Copilot Sessions
    async def create_copilot_session(
        self,
        title: str,
        role_title: str = "",
        company: str = "",
        language: str = "pt-BR",
        resume_id: str | None = None,
        job_id: str | None = None,
    ) -> dict[str, Any]:
        cid = new_id("live")
        now = utc_now()
        await self._execute(
            """
            INSERT INTO copilot_sessions (
                id, title, resume_id, job_id, role_title, company, language,
                status, transcript_json, suggestions_json, summary_json, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'active', '[]', '[]', '{}', ?, ?)
            """,
            (cid, title, resume_id, job_id, role_title, company, language, now, now),
        )
        return await self.get_copilot_session(cid)  # type: ignore[return-value]

    def _hydrate_copilot(self, row: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": row["id"],
            "title": row["title"],
            "resume_id": row["resume_id"],
            "job_id": row["job_id"],
            "role_title": row["role_title"],
            "company": row["company"],
            "language": row["language"],
            "status": row["status"],
            "transcript": json.loads(row["transcript_json"] or "[]"),
            "suggestions": json.loads(row["suggestions_json"] or "[]"),
            "summary": json.loads(row["summary_json"] or "{}"),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    async def get_copilot_session(self, cid: str) -> dict[str, Any] | None:
        row = await self._fetchone("SELECT * FROM copilot_sessions WHERE id = ?", (cid,))
        return self._hydrate_copilot(row) if row else None

    async def list_copilot_sessions(self) -> list[dict[str, Any]]:
        rows = await self._fetchall("SELECT * FROM copilot_sessions ORDER BY updated_at DESC")
        return [self._hydrate_copilot(r) for r in rows]

    async def update_copilot_session(
        self,
        cid: str,
        transcript: list[dict[str, Any]] | None = None,
        suggestions: list[dict[str, Any]] | None = None,
        summary: dict[str, Any] | None = None,
        status: str | None = None,
    ) -> dict[str, Any] | None:
        existing = await self.get_copilot_session(cid)
        if not existing:
            return None
        await self._execute(
            """
            UPDATE copilot_sessions
            SET transcript_json = ?, suggestions_json = ?, summary_json = ?,
                status = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                json.dumps(
                    transcript if transcript is not None else existing["transcript"],
                    ensure_ascii=False,
                ),
                json.dumps(
                    suggestions if suggestions is not None else existing["suggestions"],
                    ensure_ascii=False,
                ),
                json.dumps(
                    summary if summary is not None else existing["summary"],
                    ensure_ascii=False,
                ),
                status or existing["status"],
                utc_now(),
                cid,
            ),
        )
        return await self.get_copilot_session(cid)

    # --------------------------------------------------------------- Prep Banks
    async def save_prep_bank(
        self,
        role_title: str,
        company: str,
        seniority: str,
        language: str,
        items: list[dict[str, Any]],
    ) -> dict[str, Any]:
        pid = new_id("prep")
        now = utc_now()
        await self._execute(
            """
            INSERT INTO prep_banks (id, role_title, company, seniority, language, items_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (pid, role_title, company, seniority, language, json.dumps(items, ensure_ascii=False), now),
        )
        return {
            "id": pid,
            "role_title": role_title,
            "company": company,
            "seniority": seniority,
            "language": language,
            "items": items,
            "created_at": now,
        }

    async def list_prep_banks(self, limit: int = 20) -> list[dict[str, Any]]:
        rows = await self._fetchall(
            "SELECT * FROM prep_banks ORDER BY created_at DESC LIMIT ?", (limit,)
        )
        return [
            {
                "id": r["id"],
                "role_title": r["role_title"],
                "company": r["company"],
                "seniority": r["seniority"],
                "language": r["language"],
                "items": json.loads(r["items_json"] or "[]"),
                "created_at": r["created_at"],
            }
            for r in rows
        ]


db = Database()
