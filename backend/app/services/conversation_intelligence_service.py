"""Database-backed, tenant-isolated conversation metrics and actionable insights."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy.exc import IntegrityError

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.comment import Comment
from app.models.conversation_insight import ConversationInsight
from app.models.knowledge_gap import KnowledgeGap
from app.models.lead import Lead

INTENT_LABELS = {
    "purchase_intent": "Purchase intent", "product_inquiry": "Product questions", "pricing_inquiry": "Pricing questions",
    "shipping_inquiry": "Shipping questions", "technical_question": "Technical questions", "complaint": "Complaints",
    "order_issue": "Order issues", "contact_request": "Contact requests", "general_question": "General questions",
}
UNANSWERED_WORKFLOWS = ("new", "unanswered", "needs_review", "ai_suggested", "escalated")


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def change_percent(current: int, previous: int) -> float | None:
    if previous <= 0:
        return None
    return round(((current - previous) / previous) * 100, 1)


def reporting_period(days: int, now: datetime | None = None) -> tuple[datetime, datetime, datetime]:
    """Return stable UTC day boundaries for insight persistence and comparison."""
    reference = now or utcnow()
    end = (reference + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    start = end - timedelta(days=days)
    return start, end, start - timedelta(days=days)


def insight_candidates(metrics: dict) -> list[dict]:
    """Create grounded recommendations only from explicitly supplied aggregate metrics."""
    items: list[dict] = []
    unanswered_purchase = metrics["unanswered_by_intent"].get("purchase_intent", 0)
    if unanswered_purchase:
        items.append({"category": "purchase_intent", "topic": "unanswered_purchase_intent", "summary": f"{unanswered_purchase} purchase-intent comment{'s' if unanswered_purchase != 1 else ''} still need{'s' if unanswered_purchase == 1 else ''} a response.", "recommendation": "Review these comments in Smart Inbox or follow up through Sales opportunities.", "supporting_metrics": {"unanswered_purchase_intent": unanswered_purchase}})
    complaints = metrics["intent_counts"].get("complaint", 0) + metrics["intent_counts"].get("order_issue", 0)
    if complaints:
        items.append({"category": "complaint", "topic": "customer_complaints", "summary": f"{complaints} complaint or order-issue comment{'s' if complaints != 1 else ''} appeared in this period.", "recommendation": "Review complaints and resolve or escalate them from Smart Inbox.", "supporting_metrics": {"complaints": complaints}})
    for gap in metrics["knowledge_gaps"][:3]:
        items.append({"category": "knowledge_gap", "topic": gap["topic"], "summary": f"{gap['count']} comments point to a knowledge gap about {gap['label']}.", "recommendation": "Review the gap and add owner-approved information to the Knowledge Base.", "supporting_metrics": {"occurrences": gap["count"], "priority": gap["priority"]}})
    for intent in ("shipping_inquiry", "pricing_inquiry", "technical_question"):
        count = metrics["intent_counts"].get(intent, 0)
        if count >= 2:
            items.append({"category": "recurring_topic", "topic": intent, "summary": f"{count} {INTENT_LABELS[intent].lower()} were detected in this period.", "recommendation": f"Review your {INTENT_LABELS[intent].lower()} content and publish a clearer answer if needed.", "supporting_metrics": {"comment_count": count}})
    for intent, change in metrics["intent_changes"].items():
        if change is not None and change >= 50 and metrics["intent_counts"].get(intent, 0) >= 3:
            items.append({"category": "emerging_topic", "topic": f"rising_{intent}", "summary": f"{INTENT_LABELS.get(intent, intent)} increased by {change}% compared with the previous period.", "recommendation": f"Review recent {INTENT_LABELS.get(intent, intent).lower()} and make the answer easier to find.", "supporting_metrics": {"current_count": metrics["intent_counts"][intent], "change_percent": change}})
    return items[:8]


async def _count(db: AsyncSession, model, conditions: list) -> int:
    return int((await db.scalar(select(func.count()).select_from(model).where(*conditions))) or 0)


async def build_conversation_intelligence(db: AsyncSession, owner_id: str, days: int, site_id: str | None = None) -> dict:
    # Insight records have a daily period identity. A rolling timestamp caused a
    # new "same" insight on every dashboard refresh and discarded its lifecycle.
    start, end, previous_start = reporting_period(days)
    site_condition = [Comment.site_id == site_id] if site_id else []
    lead_site_condition = [Lead.site_id == site_id] if site_id else []
    gap_site_condition = [KnowledgeGap.site_id == site_id] if site_id else []

    current_conditions = [Comment.site.has(owner_id=owner_id), Comment.created_at >= start, Comment.created_at < end, *site_condition]
    previous_conditions = [Comment.site.has(owner_id=owner_id), Comment.created_at >= previous_start, Comment.created_at < start, *site_condition]
    total = await _count(db, Comment, current_conditions)
    previous_total = await _count(db, Comment, previous_conditions)

    intent_rows = (await db.execute(select(Comment.intent, func.count()).where(*current_conditions).group_by(Comment.intent))).all()
    previous_intent_rows = (await db.execute(select(Comment.intent, func.count()).where(*previous_conditions).group_by(Comment.intent))).all()
    sentiment_rows = (await db.execute(select(Comment.sentiment, func.count()).where(*current_conditions).group_by(Comment.sentiment))).all()
    intent_counts = {str(key or "other"): int(value) for key, value in intent_rows}
    previous_intent_counts = {str(key or "other"): int(value) for key, value in previous_intent_rows}
    intent_changes = {intent: change_percent(count, previous_intent_counts.get(intent, 0)) for intent, count in intent_counts.items()}
    sentiment_counts = {str(key or "neutral"): int(value) for key, value in sentiment_rows}
    unanswered_rows = (await db.execute(select(Comment.intent, func.count()).where(*current_conditions, Comment.workflow_status.in_(UNANSWERED_WORKFLOWS)).group_by(Comment.intent))).all()
    unanswered_by_intent = {str(key or "other"): int(value) for key, value in unanswered_rows}
    unanswered = sum(unanswered_by_intent.values())

    lead_conditions = [Lead.owner_id == owner_id, Lead.created_at >= start, Lead.created_at < end, *lead_site_condition]
    leads_detected = await _count(db, Lead, lead_conditions)
    open_gaps = (await db.execute(select(KnowledgeGap).where(KnowledgeGap.owner_id == owner_id, KnowledgeGap.status.in_(("open", "in_progress")), *gap_site_condition).order_by(KnowledgeGap.priority.desc(), KnowledgeGap.last_detected_at.desc()).limit(8))).scalars().all()
    gaps = [{"topic": gap.topic, "label": gap.description, "count": gap.occurrence_count, "priority": gap.priority, "status": gap.status} for gap in open_gaps]

    metrics = {"total_comments": total, "previous_comments": previous_total, "comment_volume_change": change_percent(total, previous_total), "intent_counts": intent_counts, "intent_changes": intent_changes, "sentiment_counts": sentiment_counts, "unanswered": unanswered, "unanswered_by_intent": unanswered_by_intent, "leads_detected": leads_detected, "knowledge_gaps": gaps}
    candidates = insight_candidates(metrics)
    insights = await _upsert_insights(db, owner_id, site_id or "", start, end, candidates)
    return {"period": {"days": days, "start": start, "end": end, "has_sufficient_data": total >= 3}, "metrics": metrics, "topics": _topics(intent_counts, gaps), "insights": insights}


def _topics(intent_counts: dict[str, int], gaps: list[dict]) -> list[dict]:
    topics = [{"key": intent, "label": INTENT_LABELS.get(intent, intent.replace("_", " ").title()), "count": count, "kind": "intent"} for intent, count in intent_counts.items() if intent in INTENT_LABELS and count > 0]
    topics += [{"key": gap["topic"], "label": gap["label"], "count": gap["count"], "kind": "knowledge_gap"} for gap in gaps]
    seen = set()
    return [topic for topic in sorted(topics, key=lambda item: item["count"], reverse=True) if not (topic["key"] in seen or seen.add(topic["key"]))][:8]


async def _upsert_insights(db: AsyncSession, owner_id: str, site_id: str, start: datetime, end: datetime, candidates: list[dict]) -> list[dict]:
    result: list[dict] = []
    for candidate in candidates:
        existing = await db.scalar(select(ConversationInsight).where(ConversationInsight.owner_id == owner_id, ConversationInsight.site_id == site_id, ConversationInsight.category == candidate["category"], ConversationInsight.topic == candidate["topic"], ConversationInsight.period_start == start, ConversationInsight.period_end == end))
        if existing:
            existing.payload = candidate
            record = existing
        else:
            record = ConversationInsight(owner_id=owner_id, site_id=site_id, category=candidate["category"], topic=candidate["topic"], period_start=start, period_end=end, payload=candidate)
            try:
                async with db.begin_nested():
                    db.add(record)
                    await db.flush()
            except IntegrityError:
                # Another concurrent dashboard refresh inserted the same record.
                record = await db.scalar(
                    select(ConversationInsight).where(
                        ConversationInsight.owner_id == owner_id,
                        ConversationInsight.site_id == site_id,
                        ConversationInsight.category == candidate["category"],
                        ConversationInsight.topic == candidate["topic"],
                        ConversationInsight.period_start == start,
                        ConversationInsight.period_end == end,
                    )
                )
                if record is None:
                    raise
        result.append({"id": record.id, "status": record.status, **candidate})
    return result
