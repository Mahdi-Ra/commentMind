from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_customer_user
from app.core.database import get_db
from app.models.conversation_insight import ConversationInsight
from app.models.site import Site
from app.models.user import User
from app.services.audit_service import write_audit_log
from app.services.conversation_intelligence_service import build_conversation_intelligence

router = APIRouter(prefix="/conversation-intelligence", tags=["Conversation Intelligence"])


class InsightUpdate(BaseModel):
    status: str = Field(pattern="^(new|viewed|actioned|dismissed)$")


@router.get("")
async def intelligence(days: int = Query(30, ge=7, le=90), site_id: str | None = None, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_customer_user)):
    if days not in {7, 30, 90}:
        raise HTTPException(status_code=400, detail="Use a 7, 30, or 90 day period")
    if site_id and not await db.scalar(select(Site.id).where(Site.id == site_id, Site.owner_id == current_user.id)):
        raise HTTPException(status_code=404, detail="Site not found")
    return await build_conversation_intelligence(db, current_user.id, days, site_id)


@router.patch("/{insight_id}")
async def update_insight(insight_id: str, payload: InsightUpdate, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_customer_user)):
    insight = await db.scalar(select(ConversationInsight).where(ConversationInsight.id == insight_id, ConversationInsight.owner_id == current_user.id))
    if not insight:
        raise HTTPException(status_code=404, detail="Insight not found")
    insight.status = payload.status
    await write_audit_log(db, action="conversation_insight.updated", actor_id=current_user.id, site_id=insight.site_id or None, target_type="conversation_insight", target_id=insight.id, metadata={"status": insight.status})
    await db.flush()
    return {"id": insight.id, "status": insight.status}
