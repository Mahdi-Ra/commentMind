from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_customer_user
from app.core.database import get_db
from app.models.knowledge import KnowledgeChunk
from app.models.knowledge_gap import KnowledgeGap
from app.models.site import Site
from app.models.user import User
from app.services.audit_service import write_audit_log
from app.services.embedding_service import embed_chunk

router = APIRouter(prefix="/knowledge-gaps", tags=["Knowledge Gaps"])

class GapOut(BaseModel):
    id: str; site_id: str; site_name: str; topic: str; description: str; example_questions: list[str] | None; related_comment_ids: list[str] | None; occurrence_count: int; knowledge_coverage: str; priority: str; status: str; suggested_knowledge: str | None; first_detected_at: datetime; last_detected_at: datetime | None; resolved_at: datetime | None

class GapUpdate(BaseModel):
    status: str | None = Field(None, pattern="^(open|in_progress|resolved|dismissed)$")
    suggested_knowledge: str | None = Field(None, max_length=8000)

def out(gap, site): return GapOut(**{field: getattr(gap, field) for field in GapOut.model_fields if field not in {"site_id", "site_name"}}, site_id=site.id, site_name=site.name)

async def owned(db, gap_id, user_id):
    row = (await db.execute(select(KnowledgeGap, Site).join(Site, Site.id == KnowledgeGap.site_id).where(KnowledgeGap.id == gap_id, KnowledgeGap.owner_id == user_id))).one_or_none()
    if not row: raise HTTPException(status_code=404, detail="Knowledge gap not found")
    return row

@router.get("", response_model=list[GapOut])
async def list_gaps(status_filter: str | None = Query(None, alias="status"), priority: str | None = None, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_customer_user)):
    query = select(KnowledgeGap, Site).join(Site, Site.id == KnowledgeGap.site_id).where(KnowledgeGap.owner_id == current_user.id).order_by(desc(KnowledgeGap.last_detected_at))
    if status_filter: query = query.where(KnowledgeGap.status == status_filter)
    if priority: query = query.where(KnowledgeGap.priority == priority)
    return [out(gap, site) for gap, site in (await db.execute(query)).all()]

@router.patch("/{gap_id}", response_model=GapOut)
async def update_gap(gap_id: str, payload: GapUpdate, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_customer_user)):
    gap, site = await owned(db, gap_id, current_user.id)
    if payload.status: gap.status = payload.status; gap.resolved_at = datetime.now(timezone.utc).replace(tzinfo=None) if payload.status == "resolved" else None
    if payload.suggested_knowledge is not None: gap.suggested_knowledge = payload.suggested_knowledge.strip() or None
    await write_audit_log(db, action="knowledge_gap.updated", actor_id=current_user.id, site_id=site.id, target_type="knowledge_gap", target_id=gap.id, metadata={"status": gap.status})
    await db.flush(); return out(gap, site)

@router.post("/{gap_id}/approve", response_model=GapOut)
async def approve_gap(gap_id: str, payload: GapUpdate, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_customer_user)):
    gap, site = await owned(db, gap_id, current_user.id)
    content = (payload.suggested_knowledge or gap.suggested_knowledge or "").strip()
    if not content: raise HTTPException(status_code=400, detail="Add reviewed knowledge before approval")
    chunk = KnowledgeChunk(site_id=site.id, source_name=f"knowledge-gap:{gap.topic}", content=content, chunk_index=0)
    db.add(chunk); await db.flush(); await embed_chunk(db, chunk)
    gap.suggested_knowledge = content; gap.status = "resolved"; gap.resolved_at = datetime.now(timezone.utc).replace(tzinfo=None)
    await write_audit_log(db, action="knowledge_gap.approved", actor_id=current_user.id, site_id=site.id, target_type="knowledge_gap", target_id=gap.id, metadata={"knowledge_chunk_id": chunk.id})
    await db.flush(); return out(gap, site)
