"""Deterministic business-impact metrics sourced from processed comment records."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.comment import Comment
from app.models.knowledge_gap import KnowledgeGap
from app.models.lead import Lead


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def percentage(numerator: int, denominator: int) -> float | None:
    return round((numerator / denominator) * 100, 1) if denominator else None


def change_percent(current: int, previous: int) -> float | None:
    return round(((current - previous) / previous) * 100, 1) if previous else None


def estimated_time_saved_minutes(automatically_handled: int, manual_seconds: int) -> int:
    return round((automatically_handled * manual_seconds) / 60)


async def _count(db: AsyncSession, model, conditions: list) -> int:
    return int((await db.scalar(select(func.count()).select_from(model).where(*conditions))) or 0)


async def _grouped(db: AsyncSession, column, conditions: list) -> dict[str, int]:
    rows = (await db.execute(select(column, func.count()).where(*conditions).group_by(column))).all()
    return {str(key or "unknown"): int(value) for key, value in rows}


async def build_business_impact(db: AsyncSession, owner_id: str, manual_seconds: int, days: int) -> dict:
    end = utcnow()
    start = end - timedelta(days=days)
    previous_start = start - timedelta(days=days)
    # Business-impact periods are based on when CommentMind completed work, not when a
    # platform first created the comment. A queued comment can cross a reporting boundary.
    current = [Comment.site.has(owner_id=owner_id), Comment.processed_at >= start, Comment.processed_at < end]
    previous = [Comment.site.has(owner_id=owner_id), Comment.processed_at >= previous_start, Comment.processed_at < start]

    total = await _count(db, Comment, current)
    previous_total = await _count(db, Comment, previous)
    replies_generated = await _count(db, Comment, [*current, Comment.ai_reply.is_not(None)])
    replies_published = await _count(db, Comment, [*current, Comment.publication_state == "published"])
    replies_approved = await _count(db, Comment, [*current, Comment.publication_state == "published", Comment.decision_source == "manual"])
    auto_replies = await _count(db, Comment, [*current, Comment.publication_state == "published", Comment.automation_decision == "auto_reply", Comment.decision_source == "ai"])
    reply_eligible = await _count(db, Comment, [*current, Comment.ai_reply.is_not(None), Comment.status != "spam"])
    review_required = await _count(db, Comment, [*current, Comment.automation_decision.in_(("suggest_reply", "require_approval", "mark_for_review", "escalate"))])
    resolved = await _count(db, Comment, [*current, Comment.workflow_status == "resolved"])
    failed_auto_reply = await _count(db, Comment, [*current, Comment.automation_decision == "auto_reply", Comment.publication_state == "failed"])
    escalated = await _count(db, Comment, [*current, Comment.automation_decision == "escalate"])
    automatically_handled = await _count(
        db,
        Comment,
        [
            *current,
            Comment.decision_source == "ai",
            or_(
                Comment.status.in_(("approved", "spam")),
                (Comment.status == "replied") & (Comment.publication_state == "published"),
            ),
        ],
    )

    leads_conditions = [Lead.owner_id == owner_id, Lead.created_at >= start, Lead.created_at < end]
    leads_detected = await _count(db, Lead, leads_conditions)
    leads_by_priority = await _grouped(db, Lead.priority, leads_conditions)
    leads_by_status = await _grouped(db, Lead.status, leads_conditions)
    gaps = await _count(db, KnowledgeGap, [KnowledgeGap.owner_id == owner_id, KnowledgeGap.first_detected_at >= start, KnowledgeGap.first_detected_at < end])

    metrics = {
        "total_comments_processed": total,
        "replies_generated": replies_generated,
        "replies_published": replies_published,
        "replies_approved": replies_approved,
        "replies_automatically_published": auto_replies,
        "comments_requiring_human_review": review_required,
        "comments_resolved": resolved,
        "reply_eligible_comments": reply_eligible,
        "automatically_handled_comments": automatically_handled,
        "automation_rate": percentage(auto_replies, reply_eligible),
        "automation_failure_rate": percentage(failed_auto_reply, auto_replies + failed_auto_reply),
        "escalation_rate": percentage(escalated, reply_eligible),
        "leads_detected": leads_detected,
        "leads_by_priority": leads_by_priority,
        "leads_by_status": leads_by_status,
        "knowledge_gaps_identified": gaps,
        "estimated_time_saved_minutes": estimated_time_saved_minutes(automatically_handled, manual_seconds),
    }
    return {
        "period": {"days": days, "start": start, "end": end, "has_sufficient_data": total >= 3},
        "assumption": {"manual_comment_handling_seconds": manual_seconds, "formula": "Automatically handled comments × estimated average manual handling time"},
        "metrics": metrics,
        "comparison": {"total_comments_processed_change": change_percent(total, previous_total)},
    }
