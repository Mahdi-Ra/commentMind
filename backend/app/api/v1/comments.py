import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, func, and_
from app.core.database import get_db
from app.models.comment import Comment
from app.models.site import Site
from app.schemas.comment import CommentModerateIn, CommentOut, CommentStats, SENTIMENT_TAXONOMY
from app.services.comment_service import get_comment_stats
from app.api.v1.deps import get_customer_user
from app.models.user import User
from app.services.site_service import get_user_sites, get_site
from app.services.audit_service import write_audit_log
from app.services.insight_service import InsightScope, build_insights
from app.models.professional import CommentFeedback
from app.models.audit import AuditLog
from app.services.brand_voice_service import create_learning_candidates_from_edit

router = APIRouter(tags=["Comments"])


class UsageSummary(BaseModel):
    comments_this_month: int
    sites_count: int


class CommentFeedbackIn(BaseModel):
    rating: int = Field(ge=1, le=5)
    corrected_status: str | None = None
    corrected_intent: str | None = Field(
        None,
        pattern=(
            "^(purchase_intent|product_inquiry|pricing_inquiry|shipping_inquiry|"
            "order_issue|complaint|technical_question|contact_request|positive_feedback|"
            "negative_feedback|general_question|spam|other)$"
        ),
    )
    corrected_reply: str | None = None
    note: str | None = None


class AnalyticsSummary(BaseModel):
    by_status: dict[str, int]
    by_intent: dict[str, int]
    by_sentiment: dict[str, int]
    avg_processing_time_ms: int | None


class InsightSummary(BaseModel):
    roi: dict
    lost_sales: dict
    confidence: dict
    knowledge_gaps: list[dict]
    suggested_faqs: list[dict]
    comment_funnel: dict
    review_queue: list[dict]
    risk_radar: dict
    weekly_report: dict


class AutomationAuditOut(BaseModel):
    id: str
    comment_id: str | None
    decision: str | None
    rule: str | None
    reason: str | None
    publication_result: str | None
    created_at: datetime


# ─── Dashboard endpoints (authenticated via JWT) ───────────────────────────

@router.get("/sites/{site_id}/comments", response_model=list[CommentOut])
async def list_comments(
    site_id: str,
    status: str | None = Query(None),
    risk: str | None = Query(None, pattern="^(high)$"),
    intent: str | None = Query(None, max_length=64),
    sentiment: str | None = Query(
        None,
        pattern=f"^({'|'.join(SENTIMENT_TAXONOMY)})$",
    ),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_customer_user),
):
    await get_site(db, site_id, current_user.id)  # ownership check

    query = select(Comment).where(Comment.site_id == site_id).order_by(desc(Comment.created_at))
    if status:
        query = query.where(Comment.status == status)
    if risk == "high":
        query = query.where(Comment.status == "spam", Comment.spam_score >= 0.85)
    if intent:
        query = query.where(Comment.intent == intent)
    if sentiment:
        query = query.where(Comment.sentiment == sentiment)
    query = query.offset((page - 1) * limit).limit(limit)

    result = await db.execute(query)
    return result.scalars().all()


@router.get("/sites/{site_id}/stats", response_model=CommentStats)
async def stats(
    site_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_customer_user),
):
    await get_site(db, site_id, current_user.id)
    return await get_comment_stats(db, site_id)


@router.get("/sites/{site_id}/automation-audit", response_model=list[AutomationAuditOut])
async def automation_audit(
    site_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_customer_user),
):
    await get_site(db, site_id, current_user.id)
    result = await db.execute(
        select(AuditLog)
        .where(AuditLog.site_id == site_id, AuditLog.action == "comment.automation_evaluated")
        .order_by(desc(AuditLog.created_at))
        .limit(200)
    )
    rows = result.scalars().all()
    return [
        AutomationAuditOut(
            id=row.id,
            comment_id=row.target_id,
            decision=(metadata := json.loads(row.metadata_json or "{}")).get("decision"),
            rule=metadata.get("rule"),
            reason=metadata.get("reason"),
            publication_result=metadata.get("publication_result"),
            created_at=row.created_at,
        )
        for row in rows
    ]


@router.get("/sites/{site_id}/analytics", response_model=AnalyticsSummary)
async def analytics(
    site_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_customer_user),
):
    await get_site(db, site_id, current_user.id)

    async def grouped(column):
        result = await db.execute(
            select(column, func.count()).where(Comment.site_id == site_id).group_by(column)
        )
        return {str(key or "unknown"): int(value or 0) for key, value in result.all()}

    avg_result = await db.execute(
        select(func.avg(Comment.processing_time_ms)).where(Comment.site_id == site_id)
    )
    avg = avg_result.scalar()
    return AnalyticsSummary(
        by_status=await grouped(Comment.status),
        by_intent=await grouped(Comment.intent),
        by_sentiment=await grouped(Comment.sentiment),
        avg_processing_time_ms=int(avg) if avg is not None else None,
    )


@router.get("/sites/{site_id}/insights", response_model=InsightSummary)
async def site_insights(
    site_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_customer_user),
):
    await get_site(db, site_id, current_user.id)
    return await build_insights(db, InsightScope(site_ids=[site_id]))


@router.get("/insights", response_model=InsightSummary)
async def account_insights(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_customer_user),
):
    sites = await get_user_sites(db, current_user.id)
    return await build_insights(db, InsightScope(site_ids=[site.id for site in sites]))


@router.patch("/sites/{site_id}/comments/{comment_id}", response_model=CommentOut)
async def moderate_comment(
    site_id: str,
    comment_id: str,
    payload: CommentModerateIn,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_customer_user),
):
    site = await get_site(db, site_id, current_user.id)
    result = await db.execute(
        select(Comment).where(Comment.id == comment_id, Comment.site_id == site_id)
    )
    comment = result.scalar_one_or_none()
    if not comment:
        from fastapi import HTTPException, status

        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Comment not found")

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    learning_candidates = []
    if payload.action == "approve":
        comment.status = "approved"
        comment.reply_sent = False
        comment.reply_sent_at = None
        comment.publication_state = "not_applicable"
    elif payload.action == "spam":
        comment.status = "spam"
        comment.reply_sent = False
        comment.reply_sent_at = None
        comment.publication_state = "not_applicable"
    elif payload.action in {"reply", "save_reply_draft"}:
        if payload.ai_reply and payload.ai_reply.strip() != (comment.ai_reply or "").strip():
            learning_candidates = await create_learning_candidates_from_edit(
                db, site, comment, payload.ai_reply
            )
        # The dashboard cannot publish into a customer platform by itself. Keep
        # edits as drafts until an integration confirms publication.
        comment.status = "approved"
        comment.ai_reply = payload.ai_reply or comment.ai_reply
        comment.reply_sent = False
        comment.reply_sent_at = None
        comment.publication_state = "not_applicable"
        comment.workflow_status = "ai_suggested"
    elif payload.action == "pending":
        comment.status = "pending"
        comment.reply_sent = False
        comment.reply_sent_at = None
        comment.publication_state = "not_applicable"
    else:
        comment.status = "uncertain"
        comment.reply_sent = False
        comment.reply_sent_at = None
        comment.publication_state = "not_applicable"

    comment.decision_source = "manual"
    comment.processed_at = now
    await write_audit_log(
        db,
        action=f"comment.{payload.action}",
        actor_id=current_user.id,
        site_id=site_id,
        target_type="comment",
        target_id=comment_id,
        metadata={"status": comment.status, "learning_candidates": len(learning_candidates)},
    )
    await db.flush()
    return comment


@router.post("/sites/{site_id}/comments/{comment_id}/feedback", status_code=201)
async def add_comment_feedback(
    site_id: str,
    comment_id: str,
    payload: CommentFeedbackIn,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_customer_user),
):
    await get_site(db, site_id, current_user.id)
    result = await db.execute(select(Comment).where(Comment.id == comment_id, Comment.site_id == site_id))
    comment = result.scalar_one_or_none()
    if not comment:
        from fastapi import HTTPException, status

        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Comment not found")

    feedback = CommentFeedback(
        comment_id=comment_id,
        user_id=current_user.id,
        rating=payload.rating,
        corrected_status=payload.corrected_status,
        corrected_intent=payload.corrected_intent,
        corrected_reply=payload.corrected_reply,
        note=payload.note,
    )
    db.add(feedback)
    site = await get_site(db, site_id, current_user.id)
    candidates = await create_learning_candidates_from_edit(db, site, comment, payload.corrected_reply)
    await write_audit_log(
        db,
        action="comment.feedback_added",
        actor_id=current_user.id,
        site_id=site_id,
        target_type="comment",
        target_id=comment_id,
        metadata={"rating": payload.rating, "corrected_intent": payload.corrected_intent, "learning_candidates": len(candidates)},
    )
    return {"ok": True}


@router.get("/usage", response_model=UsageSummary)
async def usage_summary(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_customer_user),
):
    """Return total comments this month + site count for the current user."""
    sites = await get_user_sites(db, current_user.id)
    site_ids = [s.id for s in sites]

    if not site_ids:
        return UsageSummary(comments_this_month=0, sites_count=0)

    month_start = datetime.now(timezone.utc).replace(
        day=1, hour=0, minute=0, second=0, microsecond=0
    )

    result = await db.execute(
        select(func.count()).where(
            and_(
                Comment.site_id.in_(site_ids),
                Comment.created_at >= month_start.replace(tzinfo=None),
            )
        )
    )
    count = result.scalar() or 0

    return UsageSummary(comments_this_month=count, sites_count=len(sites))
