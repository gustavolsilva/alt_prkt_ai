"""Resumes, Jobs, ATS Analysis, Optimization, Localization & Export API Routes."""

from __future__ import annotations

import re
from typing import Any

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel

from backend.config import settings
from backend.db.database import db
from backend.engines.cv_exporter import export_resume_docx, export_resume_pdf
from backend.engines.cv_parser import detect_language, parse_structured_resume, parse_uploaded_resume
from backend.services.resume_service import (
    apply_ats_suggestions,
    generate_cover_letter,
    optimize_resume_for_job,
    run_ats_analysis,
    translate_resume,
)

router = APIRouter(prefix="/api", tags=["resumes-ats"])


def _next_sequential_title(base_title: str, existing_titles: list[str]) -> str:
    """Return 'Title (2)', 'Title (3)', etc., if base_title already exists (case-insensitive)."""
    cleaned = base_title.strip() or "Untitled"
    existing_low = {t.strip().lower() for t in existing_titles if t}
    if cleaned.lower() not in existing_low:
        return cleaned
    root = re.sub(r"\s*\(\d+\)\s*$", "", cleaned).strip()
    n = 2
    while f"{root} ({n})".lower() in existing_low:
        n += 1
    return f"{root} ({n})"


class ResumeCreate(BaseModel):
    title: str
    raw_text: str
    language: str | None = None
    is_master: bool = False
    replace_existing: bool = False


class ResumeUpdate(BaseModel):
    title: str | None = None
    raw_text: str | None = None
    language: str | None = None
    is_master: bool | None = None


class JobCreate(BaseModel):
    title: str
    description: str
    company: str = ""
    seniority: str = "mid"
    language: str | None = None
    replace_existing: bool = False


class ATSAnalyzeRequest(BaseModel):
    resume_text: str = ""
    job_description: str = ""
    target_role: str = ""
    resume_id: str | None = None
    job_id: str | None = None
    language: str | None = None


class ATSApplySuggestionsRequest(BaseModel):
    resume_text: str = ""
    job_description: str = ""
    target_role: str = ""
    confirmed_skills: list[str] = []
    applied_recommendations: list[dict[str, str]] = []
    target_pages: int | None = None
    user_notes: str = ""
    resume_id: str | None = None
    job_id: str | None = None
    language: str | None = None


class TranslateRequest(BaseModel):
    resume_text: str
    target_language: str = "en-US"
    target_role: str = ""


class CoverLetterRequest(BaseModel):
    resume_text: str
    job_description: str
    company: str = ""
    role_title: str = ""
    language: str = "pt-BR"
    tone: str = "confident"


class ExportRequest(BaseModel):
    markdown_text: str
    filename: str = "resume_ats_optimized"
    template: str = "modern_indigo"
    page_size: str = "A4"


# ------------------------------------------------------------------ Resumes CRUD
@router.get("/resumes")
async def list_resumes() -> list[dict[str, Any]]:
    return await db.list_resumes()


@router.post("/resumes")
async def create_resume(req: ResumeCreate) -> dict[str, Any]:
    structured = parse_structured_resume(req.raw_text)
    lang = req.language or structured["language"]
    existing = await db.list_resumes()
    match = next(
        (r for r in existing if r["title"].strip().lower() == req.title.strip().lower()),
        None,
    )
    if match and req.replace_existing:
        updated = await db.update_resume(
            match["id"],
            title=req.title.strip(),
            raw_text=req.raw_text,
            language=lang,
            structured=structured,
            is_master=req.is_master,
        )
        if updated:
            return updated

    final_title = _next_sequential_title(req.title, [r["title"] for r in existing])
    return await db.create_resume(
        title=final_title,
        raw_text=req.raw_text,
        language=lang,
        structured=structured,
        is_master=req.is_master,
    )


@router.post("/resumes/upload")
async def upload_resume(
    file: UploadFile = File(...),
    title: str = Form(""),
    is_master: bool = Form(False),
    replace_existing: bool = Form(False),
) -> dict[str, Any]:
    data = await file.read()
    max_bytes = settings.max_upload_mb * 1024 * 1024
    if len(data) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds {settings.max_upload_mb} MB limit.",
        )
    filename = file.filename or "resume.txt"
    raw_text, structured, diagnostics = parse_uploaded_resume(data, filename)
    if not raw_text and not diagnostics.get("is_scanned_image_pdf"):
        raise HTTPException(status_code=400, detail="Could not extract text from uploaded file.")

    base_title = title.strip() or filename.rsplit(".", 1)[0]
    existing = await db.list_resumes()
    match = next(
        (r for r in existing if r["title"].strip().lower() == base_title.lower()),
        None,
    )
    if match and replace_existing:
        updated = await db.update_resume(
            match["id"],
            title=base_title,
            raw_text=raw_text or "[Scanned PDF without selectable text]",
            language=structured["language"],
            structured=structured,
            layout_diagnostics=diagnostics,
            is_master=is_master,
        )
        if updated:
            return updated

    final_title = _next_sequential_title(base_title, [r["title"] for r in existing])
    return await db.create_resume(
        title=final_title,
        raw_text=raw_text or "[Scanned PDF without selectable text]",
        language=structured["language"],
        source_filename=filename,
        structured=structured,
        layout_diagnostics=diagnostics,
        is_master=is_master,
    )


@router.get("/resumes/{resume_id}")
async def get_resume(resume_id: str) -> dict[str, Any]:
    res = await db.get_resume(resume_id)
    if not res:
        raise HTTPException(status_code=404, detail="Resume not found")
    return res


@router.patch("/resumes/{resume_id}")
async def update_resume(resume_id: str, req: ResumeUpdate) -> dict[str, Any]:
    updates = req.model_dump(exclude_none=True)
    if "raw_text" in updates:
        updates["structured"] = parse_structured_resume(updates["raw_text"])
    res = await db.update_resume(resume_id, **updates)
    if not res:
        raise HTTPException(status_code=404, detail="Resume not found")
    return res


@router.delete("/resumes/{resume_id}")
async def delete_resume(resume_id: str) -> dict[str, bool]:
    ok = await db.delete_resume(resume_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Resume not found")
    return {"deleted": True}


# --------------------------------------------------------------------- Jobs CRUD
@router.get("/jobs")
async def list_jobs() -> list[dict[str, Any]]:
    return await db.list_jobs()


@router.post("/jobs")
async def create_job(req: JobCreate) -> dict[str, Any]:
    lang = req.language or detect_language(req.description)
    existing = await db.list_jobs()
    match = next(
        (
            j
            for j in existing
            if j["title"].strip().lower() == req.title.strip().lower()
            and j["company"].strip().lower() == req.company.strip().lower()
        ),
        None,
    )
    if match and req.replace_existing:
        await db.delete_job(match["id"])

    final_title = (
        req.title.strip()
        if (match and req.replace_existing)
        else _next_sequential_title(req.title, [j["title"] for j in existing])
    )
    return await db.create_job(
        title=final_title,
        description=req.description,
        company=req.company,
        seniority=req.seniority,
        language=lang,
    )


@router.delete("/jobs/{job_id}")
async def delete_job(job_id: str) -> dict[str, bool]:
    ok = await db.delete_job(job_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Job not found")
    return {"deleted": True}


# ------------------------------------------------------------------ ATS & Rewrite
@router.post("/ats/analyze")
async def ats_analyze(req: ATSAnalyzeRequest) -> dict[str, Any]:
    if not req.resume_text and not req.resume_id:
        raise HTTPException(status_code=400, detail="Provide resume_text or resume_id.")
    return await run_ats_analysis(
        resume_text=req.resume_text,
        job_description=req.job_description,
        target_role=req.target_role,
        resume_id=req.resume_id,
        job_id=req.job_id,
        language=req.language,
    )


@router.post("/ats/optimize")
async def ats_optimize(req: ATSAnalyzeRequest) -> dict[str, Any]:
    if not req.resume_text and not req.resume_id:
        raise HTTPException(status_code=400, detail="Provide resume_text or resume_id.")
    if not req.job_description and not req.job_id:
        raise HTTPException(status_code=400, detail="Provide job_description or job_id.")
    return await optimize_resume_for_job(
        resume_text=req.resume_text,
        job_description=req.job_description,
        target_role=req.target_role,
        language=req.language,
        resume_id=req.resume_id,
        job_id=req.job_id,
    )


@router.post("/ats/apply-suggestions")
async def ats_apply_suggestions(req: ATSApplySuggestionsRequest) -> dict[str, Any]:
    if not req.resume_text and not req.resume_id:
        raise HTTPException(status_code=400, detail="Provide resume_text or resume_id.")
    return await apply_ats_suggestions(
        resume_text=req.resume_text,
        job_description=req.job_description,
        confirmed_skills=req.confirmed_skills,
        applied_recommendations=req.applied_recommendations,
        target_role=req.target_role,
        target_pages=req.target_pages,
        user_notes=req.user_notes,
        language=req.language,
        resume_id=req.resume_id,
        job_id=req.job_id,
    )


@router.post("/ats/translate")
async def ats_translate(req: TranslateRequest) -> dict[str, Any]:
    return await translate_resume(
        resume_text=req.resume_text,
        target_language=req.target_language,
        target_role=req.target_role,
    )


@router.post("/ats/cover-letter")
async def ats_cover_letter(req: CoverLetterRequest) -> dict[str, Any]:
    return await generate_cover_letter(
        resume_text=req.resume_text,
        job_description=req.job_description,
        company=req.company,
        role_title=req.role_title,
        language=req.language,
        tone=req.tone,
    )


@router.get("/ats/reports")
async def list_ats_reports() -> list[dict[str, Any]]:
    return await db.list_ats_reports(limit=30)


@router.post("/ats/export/pdf")
async def ats_export_pdf(req: ExportRequest) -> Response:
    pdf_bytes = export_resume_pdf(
        markdown_text=req.markdown_text,
        template=req.template,
        page_size=req.page_size,
    )
    safe_name = "".join(c for c in req.filename if c.isalnum() or c in ("-", "_")) or "resume"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}.pdf"'},
    )


@router.post("/ats/export/docx")
async def ats_export_docx(req: ExportRequest) -> Response:
    docx_bytes = export_resume_docx(
        markdown_text=req.markdown_text,
        template=req.template,
    )
    safe_name = "".join(c for c in req.filename if c.isalnum() or c in ("-", "_")) or "resume"
    return Response(
        content=docx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}.docx"'},
    )
