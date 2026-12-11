"""Career Prep Routes: STAR Story Bank, Question Bank Generator, and Bilingual Interview Coach."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from backend.db.database import db
from backend.services.prep_service import (
    coach_bilingual_answer,
    generate_question_bank,
    match_stories_for_question,
)

router = APIRouter(prefix="/api/prep", tags=["prep-storybank"])


class StoryCreate(BaseModel):
    title: str
    situation: str
    task: str
    action: str
    result: str
    metrics: str = ""
    category: str = "leadership"
    tags: list[str] = []
    language: str = "pt-BR"


class StoryMatchRequest(BaseModel):
    question: str
    top_k: int = 3


class QuestionBankRequest(BaseModel):
    role_title: str
    company: str = ""
    seniority: str = "mid"
    language: str = "pt-BR"
    count: int = 8
    resume_id: str | None = None
    job_id: str | None = None
    resume_text: str = ""
    job_description: str = ""
    focus_areas: list[str] | None = None


class BilingualCoachRequest(BaseModel):
    text: str
    role_title: str = ""
    direction: str = "pt_to_en"  # pt_to_en | en_to_pt


# --------------------------------------------------------------- Story Bank
@router.get("/stories")
async def list_stories() -> list[dict[str, Any]]:
    return await db.list_stories()


@router.post("/stories")
async def create_story(req: StoryCreate) -> dict[str, Any]:
    return await db.create_story(**req.model_dump())


@router.patch("/stories/{story_id}")
async def update_story(story_id: str, req: dict[str, Any]) -> dict[str, Any]:
    updated = await db.update_story(story_id, **req)
    if not updated:
        raise HTTPException(status_code=404, detail="Story not found")
    return updated


@router.delete("/stories/{story_id}")
async def delete_story(story_id: str) -> dict[str, bool]:
    ok = await db.delete_story(story_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Story not found")
    return {"deleted": True}


@router.post("/stories/match")
async def match_stories(req: StoryMatchRequest) -> list[dict[str, Any]]:
    return await match_stories_for_question(req.question, top_k=req.top_k)


# ------------------------------------------------------------ Question Bank
@router.get("/questions")
async def list_question_banks() -> list[dict[str, Any]]:
    return await db.list_prep_banks()


@router.post("/questions/generate")
async def generate_questions(req: QuestionBankRequest) -> dict[str, Any]:
    return await generate_question_bank(**req.model_dump())


# ---------------------------------------------------------- Bilingual Coach
@router.post("/bilingual-coach")
async def bilingual_coach(req: BilingualCoachRequest) -> dict[str, Any]:
    return await coach_bilingual_answer(**req.model_dump())
