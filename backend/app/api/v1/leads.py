from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_customer_user
from app.core.database import get_db
from app.models.comment import Comment
from app.models.lead import Lead
from app.models.site import Site
from app.models.user import User
from app.services.audit_service import write_audit_log

router = APIRouter(prefix="/leads", tags=["Leads"])

LEAD_STATUSES = {"new", "contacted", "qualified", "converted", "lost", "dismissed"}
TRANSITIONS = {
    "new": {"contacted", "qualified", "lost", "dismissed"},
    "contacted": {"qualified", "converted", "lost", "dismissed"},
    "qualified": {"contacted", "converted", "lost", "dismissed"},
    "converted": set(),
    "lost": set(),
    "dismissed": set(),
}


class LeadOut(BaseModel):
    id: str
    site_id: str
    site_name: str
    comment_id: str
    source_comment: str
    source_page: str | None
    lead_type: str
    priority: str
    status: str
    summary: str
    extracted_data: dict | None
    recommended_action: str | None
    follow_up_notes: str | None
    created_at: datetime
    updated_at: datetime | None


class LeadUpdate(BaseModel):
    status: str | None = Field(None, pattern="^(new|contacted|qualified|converted|lost|dismissed)$")
    follow_up_notes: str | None = Field(None, max_length=4000)


def _out(lead: Lead, comment: Comment, site: Site) -> LeadOut:
    return LeadOut(
        id=lead.id, site_id=site.id, site_name=site.name, comment_id=comment.id,
        source_comment=comment.content, source_page=comment.post_url,
        lead_type=lead.lead_type, priority=lead.priority, status=lead.status,
        summary=lead.summary, extracted_data=lead.extracted_data,
        recommended_action=lead.recommended_action, follow_up_notes=lead.follow_up_notes,
        created_at=lead.created_at, updated_at=lead.updated_at,
    )


@router.get("", response_model=list[LeadOut])
async def list_leads(
    priority: str | None = Query(None, pattern="^(high|medium|low)$"),
    status_filter: str | None = Query(None, alias="status", pattern="^(new|contacted|qualified|converted|lost|dismissed)$"),
    lead_type: str | None = Query(None, pattern="^(purchase|quotation_request|wholesale|product_interest|pricing_interest|contact_request|other)$"),
    limit: int = Query(100, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_customer_user),
):
    query = select(Lead, Comment, Site).join(Comment, Comment.id == Lead.comment_id).join(Site, Site.id == Lead.site_id).where(Lead.owner_id == current_user.id).order_by(desc(Lead.created_at)).limit(limit)
    if priority:
        query = query.where(Lead.priority == priority)
    if status_filter:
        query = query.where(Lead.status == status_filter)
    if lead_type:
        query = query.where(Lead.lead_type == lead_type)
    return [_out(lead, comment, site) for lead, comment, site in (await db.execute(query)).all()]


@router.patch("/{lead_id}", response_model=LeadOut)
async def update_lead(
    lead_id: str,
    payload: LeadUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_customer_user),
):
    row = (await db.execute(select(Lead, Comment, Site).join(Comment, Comment.id == Lead.comment_id).join(Site, Site.id == Lead.site_id).where(Lead.id == lead_id, Lead.owner_id == current_user.id))).one_or_none()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lead not found")
    lead, comment, site = row
    if payload.status and payload.status != lead.status:
        if payload.status not in TRANSITIONS[lead.status]:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid lead status transition")
        lead.status = payload.status
    if payload.follow_up_notes is not None:
        lead.follow_up_notes = payload.follow_up_notes.strip() or None
    await write_audit_log(db, action="lead.updated", actor_id=current_user.id, site_id=site.id, target_type="lead", target_id=lead.id, metadata={"status": lead.status})
    await db.flush()
    return _out(lead, comment, site)
