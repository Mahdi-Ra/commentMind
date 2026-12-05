from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_customer_user
from app.core.database import get_db
from app.models.brand_voice import BrandVoiceExample, BrandVoiceLearningCandidate
from app.models.site import Site
from app.models.user import User
from app.services.ai_service import generate_standalone_reply
from app.services.audit_service import write_audit_log
from app.services.brand_voice_service import build_brand_voice_context, resolve_learning_candidate
from app.services.embedding_service import get_relevant_chunk_matches
from app.services.site_service import get_site

router = APIRouter(prefix="/sites/{site_id}/brand-voice", tags=["Brand Voice"])


class ExampleIn(BaseModel):
    example_comment: str = Field(min_length=1, max_length=3000)
    approved_reply: str = Field(min_length=1, max_length=5000)
    category: str | None = Field(None, max_length=80)
    language: str = Field("en", max_length=12)
    is_active: bool = True


class ExampleOut(ExampleIn):
    id: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class CandidateOut(BaseModel):
    id: str
    comment_id: str
    preference_key: str
    suggested_value: dict
    reason: str
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class CandidateAction(BaseModel):
    apply: bool


class PreviewIn(BaseModel):
    comment: str = Field(min_length=1, max_length=3000)


@router.get("/examples", response_model=list[ExampleOut])
async def list_examples(site_id: str, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_customer_user)):
    await get_site(db, site_id, current_user.id)
    result = await db.execute(select(BrandVoiceExample).where(BrandVoiceExample.site_id == site_id).order_by(desc(BrandVoiceExample.updated_at)))
    return result.scalars().all()


@router.post("/examples", response_model=ExampleOut, status_code=status.HTTP_201_CREATED)
async def add_example(site_id: str, payload: ExampleIn, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_customer_user)):
    await get_site(db, site_id, current_user.id)
    example = BrandVoiceExample(site_id=site_id, **payload.model_dump())
    db.add(example)
    await write_audit_log(db, action="brand_voice.example_added", actor_id=current_user.id, site_id=site_id, target_type="brand_voice_example", target_id=example.id)
    await db.flush()
    return example


@router.patch("/examples/{example_id}", response_model=ExampleOut)
async def update_example(site_id: str, example_id: str, payload: ExampleIn, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_customer_user)):
    await get_site(db, site_id, current_user.id)
    example = await db.scalar(select(BrandVoiceExample).where(BrandVoiceExample.id == example_id, BrandVoiceExample.site_id == site_id))
    if not example:
        raise HTTPException(status_code=404, detail="Brand voice example not found")
    for field, value in payload.model_dump().items():
        setattr(example, field, value)
    await write_audit_log(db, action="brand_voice.example_updated", actor_id=current_user.id, site_id=site_id, target_type="brand_voice_example", target_id=example.id)
    await db.flush()
    return example


@router.delete("/examples/{example_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_example(site_id: str, example_id: str, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_customer_user)):
    await get_site(db, site_id, current_user.id)
    example = await db.scalar(select(BrandVoiceExample).where(BrandVoiceExample.id == example_id, BrandVoiceExample.site_id == site_id))
    if not example:
        raise HTTPException(status_code=404, detail="Brand voice example not found")
    await write_audit_log(db, action="brand_voice.example_deleted", actor_id=current_user.id, site_id=site_id, target_type="brand_voice_example", target_id=example.id)
    await db.delete(example)


@router.get("/learning", response_model=list[CandidateOut])
async def list_learning_candidates(site_id: str, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_customer_user)):
    await get_site(db, site_id, current_user.id)
    result = await db.execute(select(BrandVoiceLearningCandidate).where(BrandVoiceLearningCandidate.site_id == site_id).order_by(desc(BrandVoiceLearningCandidate.created_at)))
    return result.scalars().all()


@router.post("/learning/{candidate_id}", response_model=CandidateOut)
async def resolve_candidate(site_id: str, candidate_id: str, payload: CandidateAction, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_customer_user)):
    site = await get_site(db, site_id, current_user.id)
    candidate = await db.scalar(select(BrandVoiceLearningCandidate).where(BrandVoiceLearningCandidate.id == candidate_id, BrandVoiceLearningCandidate.site_id == site_id, BrandVoiceLearningCandidate.status == "pending"))
    if not candidate:
        raise HTTPException(status_code=404, detail="Learning suggestion not found")
    await resolve_learning_candidate(site, candidate, payload.apply)
    await write_audit_log(db, action="brand_voice.learning_applied" if payload.apply else "brand_voice.learning_dismissed", actor_id=current_user.id, site_id=site_id, target_type="brand_voice_learning_candidate", target_id=candidate.id, metadata={"preference_key": candidate.preference_key})
    await db.flush()
    return candidate


@router.post("/learning/reset", status_code=status.HTTP_204_NO_CONTENT)
async def reset_learning(site_id: str, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_customer_user)):
    site = await get_site(db, site_id, current_user.id)
    site.brand_learned_preferences = None
    await write_audit_log(db, action="brand_voice.learning_reset", actor_id=current_user.id, site_id=site_id)
    await db.flush()


@router.post("/preview")
async def preview(site_id: str, payload: PreviewIn, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_customer_user)):
    site = await get_site(db, site_id, current_user.id)
    matches = await get_relevant_chunk_matches(db, site.id, payload.comment, limit=4)
    knowledge_context = "\n---\n".join(match["content"] for match in matches)
    reply = await generate_standalone_reply(payload.comment, site.name, site.tone, site.language, knowledge_context, await build_brand_voice_context(db, site))
    return {"reply": reply}
