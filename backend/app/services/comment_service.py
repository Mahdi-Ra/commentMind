from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, Integer

from app.models.comment import Comment
from app.models.site import Site
from app.schemas.comment import CommentSubmit, CommentResult, CommentStats
from app.services.ai_service import analyze_comment
from app.services.embedding_service import get_relevant_chunk_matches
from app.services.reply_quality_service import evaluate_reply_quality
from app.services.automation_service import evaluate_automation, workflow_for_decision
from app.services.audit_service import write_audit_log
from app.services.email_service import send_automation_owner_notification, send_high_priority_lead_notification
from app.services.lead_service import create_lead_if_needed
from app.services.knowledge_gap_service import record_knowledge_gap
from app.services.search_console_service import get_page_query_context
from app.services.brand_voice_service import build_brand_voice_context


def determine_comment_status(site: Site, analysis: dict) -> tuple[str, float]:
    """Apply one moderation policy for both synchronous and worker processing."""
    spam_score = max(0.0, min(1.0, float(analysis.get("spam_score", 0.1))))
    approval_confidence = max(
        0.0,
        min(1.0, float(analysis.get("approval_confidence", 1 - spam_score))),
    )

    if spam_score >= site.spam_threshold and site.auto_spam:
        return "spam", spam_score

    if site.auto_approve and approval_confidence >= site.approve_threshold:
        return "approved", spam_score

    return "uncertain", spam_score


async def process_comment(
    db: AsyncSession,
    site: Site,
    payload: CommentSubmit,
    existing_comment: Optional[Comment] = None,
) -> CommentResult:
    """
    Full AI pipeline:
    1. Retrieve relevant knowledge via vector search
    2. Call GPT for analysis
    3. Determine status
    4. Save / update comment in DB
    5. Return decision to caller

    If `existing_comment` is provided (already saved as "pending"),
    it is updated in-place instead of creating a new row.
    """
    # 1. Vector-aware knowledge retrieval
    knowledge_matches = await get_relevant_chunk_matches(
        db, site.id, payload.content, limit=8
    )
    knowledge_context = "\n---\n".join(match["content"] for match in knowledge_matches)
    search_context = await get_page_query_context(db, site.id, payload.post_url)
    brand_voice_context = await build_brand_voice_context(db, site)

    # 2. AI analysis
    page_context = _build_page_context(payload, search_context)
    analysis = await analyze_comment(
        content=payload.content,
        site_name=site.name,
        tone=site.tone,
        language=site.language,
        knowledge_context=knowledge_context,
        page_context=page_context,
        custom_instructions=site.custom_instructions or "",
        brand_voice_context=brand_voice_context,
    )
    analysis.update(evaluate_reply_quality(payload.content, analysis, knowledge_matches))

    # 3. Determine status
    status, spam_score = determine_comment_status(site, analysis)
    analysis.update(evaluate_automation(site, analysis, status))
    analysis["notify_owner"] = bool(
        site.automation_notify_owner
        and analysis.get("automation_decision") in {"escalate", "require_approval", "mark_for_review"}
    )
    if analysis.get("automation_decision") == "auto_reply":
        status = "replied"
    workflow_status = workflow_for_decision(status, analysis)
    moderation_confidence = spam_score if status == "spam" else max(
        0.0,
        min(1.0, float(analysis.get("approval_confidence", 1 - spam_score))),
    )

    # Database columns use TIMESTAMP WITHOUT TIME ZONE; store UTC consistently.
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    # 4. Save or update
    if existing_comment is not None:
        comment = existing_comment
        comment.status = status
        comment.intent = analysis.get("intent")
        comment.intent_confidence = analysis.get("intent_confidence")
        comment.intent_reason = analysis.get("intent_reason")
        comment.classifier_version = analysis.get("classifier_version")
        comment.spam_score = spam_score
        comment.moderation_confidence = moderation_confidence
        comment.moderation_reason = analysis.get("moderation_reason")
        comment.decision_source = "ai"
        comment.sentiment = analysis.get("sentiment")
        comment.sentiment_score = analysis.get("sentiment_score")
        comment.urgency = analysis.get("urgency")
        comment.detected_entities = analysis.get("detected_entities")
        comment.reply_confidence = analysis.get("reply_confidence")
        comment.knowledge_coverage = analysis.get("knowledge_coverage")
        comment.reply_safety_state = analysis.get("reply_safety_state")
        comment.reply_safety_reason = analysis.get("reply_safety_reason")
        comment.evidence_references = analysis.get("evidence_references")
        comment.reply_evaluation_version = analysis.get("reply_evaluation_version")
        comment.automation_decision = analysis.get("automation_decision")
        comment.automation_rule = analysis.get("automation_rule")
        comment.automation_reason = analysis.get("automation_reason")
        comment.automation_evaluation_version = analysis.get("automation_evaluation_version")
        comment.workflow_status = workflow_status
        comment.ai_reply = analysis.get("reply")
        comment.product_sku = payload.product_sku
        comment.product_price = payload.product_price
        comment.product_stock_status = payload.product_stock_status
        comment.product_context = payload.product_context
        is_external_publish = bool(payload.external_id and payload.external_id.startswith("wp-pending-"))
        comment.publication_state = "pending" if status == "replied" and is_external_publish else ("published" if status == "replied" else "not_applicable")
        comment.reply_sent = comment.publication_state == "published"
        comment.reply_sent_at = now if comment.reply_sent else None
        comment.processing_time_ms = analysis.get("processing_time_ms")
        comment.processed_at = now
    else:
        comment = Comment(
            site_id=site.id,
            external_id=payload.external_id,
            author_name=payload.author_name,
            author_email=payload.author_email,
            content=payload.content,
            post_title=payload.post_title,
            post_url=payload.post_url,
            product_sku=payload.product_sku,
            product_price=payload.product_price,
            product_stock_status=payload.product_stock_status,
            product_context=payload.product_context,
            status=status,
            intent=analysis.get("intent"),
            intent_confidence=analysis.get("intent_confidence"),
            intent_reason=analysis.get("intent_reason"),
            classifier_version=analysis.get("classifier_version"),
            spam_score=spam_score,
            moderation_confidence=moderation_confidence,
            moderation_reason=analysis.get("moderation_reason"),
            decision_source="ai",
            sentiment=analysis.get("sentiment"),
            sentiment_score=analysis.get("sentiment_score"),
            urgency=analysis.get("urgency"),
            detected_entities=analysis.get("detected_entities"),
            reply_confidence=analysis.get("reply_confidence"),
            knowledge_coverage=analysis.get("knowledge_coverage"),
            reply_safety_state=analysis.get("reply_safety_state"),
            reply_safety_reason=analysis.get("reply_safety_reason"),
            evidence_references=analysis.get("evidence_references"),
            reply_evaluation_version=analysis.get("reply_evaluation_version"),
            automation_decision=analysis.get("automation_decision"),
            automation_rule=analysis.get("automation_rule"),
            automation_reason=analysis.get("automation_reason"),
            automation_evaluation_version=analysis.get("automation_evaluation_version"),
            workflow_status=workflow_status,
            ai_reply=analysis.get("reply"),
            publication_state="pending" if status == "replied" and payload.external_id and payload.external_id.startswith("wp-pending-") else ("published" if status == "replied" else "not_applicable"),
            reply_sent=status == "replied" and not bool(payload.external_id and payload.external_id.startswith("wp-pending-")),
            reply_sent_at=now if status == "replied" and not bool(payload.external_id and payload.external_id.startswith("wp-pending-")) else None,
            processing_time_ms=analysis.get("processing_time_ms"),
            processed_at=now,
        )
        db.add(comment)

    await db.flush()
    lead = await create_lead_if_needed(db, site, comment, analysis)
    gap = await record_knowledge_gap(db, site, comment)
    await write_audit_log(
        db,
        action="comment.automation_evaluated",
        site_id=site.id,
        target_type="comment",
        target_id=comment.id,
        metadata={
            "decision": analysis.get("automation_decision"),
            "rule": analysis.get("automation_rule"),
            "reason": analysis.get("automation_reason"),
            "publication_result": comment.publication_state,
            "classifier_version": analysis.get("classifier_version"),
            "reply_evaluation_version": analysis.get("reply_evaluation_version"),
            "automation_evaluation_version": analysis.get("automation_evaluation_version"),
            "owner_notified": analysis.get("notify_owner"),
        },
    )
    if lead:
        await write_audit_log(
            db,
            action="lead.detected",
            site_id=site.id,
            target_type="lead",
            target_id=lead.id,
            metadata={"comment_id": comment.id, "type": lead.lead_type, "priority": lead.priority},
        )
    if gap:
        await write_audit_log(db, action="knowledge_gap.detected", site_id=site.id, target_type="knowledge_gap", target_id=gap.id, metadata={"topic": gap.topic, "occurrences": gap.occurrence_count})
    if lead and lead.priority == "high" and site.owner:
        send_high_priority_lead_notification(site.owner.email, site.name, lead.summary)
    if analysis.get("notify_owner") and site.owner:
        send_automation_owner_notification(
            site.owner.email,
            site.name,
            analysis.get("automation_decision") or "review",
            analysis.get("automation_reason") or "A comment needs your attention.",
        )

    return CommentResult(
        comment_id=comment.id,
        status=status,
        ai_reply=analysis.get("reply") if status == "replied" else None,
        spam_score=spam_score,
        intent=analysis.get("intent"),
        intent_confidence=analysis.get("intent_confidence"),
        intent_reason=analysis.get("intent_reason"),
        classifier_version=analysis.get("classifier_version"),
        sentiment=analysis.get("sentiment"),
        sentiment_score=analysis.get("sentiment_score"),
        urgency=analysis.get("urgency"),
        detected_entities=analysis.get("detected_entities"),
        moderation_confidence=moderation_confidence,
        moderation_reason=analysis.get("moderation_reason"),
        reply_confidence=analysis.get("reply_confidence"),
        knowledge_coverage=analysis.get("knowledge_coverage"),
        reply_safety_state=analysis.get("reply_safety_state"),
        reply_safety_reason=analysis.get("reply_safety_reason"),
        evidence_references=analysis.get("evidence_references"),
        reply_evaluation_version=analysis.get("reply_evaluation_version"),
        automation_decision=analysis.get("automation_decision"),
        automation_rule=analysis.get("automation_rule"),
        automation_reason=analysis.get("automation_reason"),
        automation_evaluation_version=analysis.get("automation_evaluation_version"),
    )


def _build_page_context(payload: CommentSubmit, search_context: str = "") -> str:
    parts = []
    if payload.post_title:
        parts.append(f"Page/product title: {payload.post_title}")
    if payload.post_url:
        parts.append(f"URL: {payload.post_url}")
    if payload.product_sku:
        parts.append(f"SKU: {payload.product_sku}")
    if payload.product_price:
        parts.append(f"Price: {payload.product_price}")
    if payload.product_stock_status:
        parts.append(f"Stock status: {payload.product_stock_status}")
    if payload.product_context:
        parts.append(payload.product_context)
    if search_context:
        parts.append(search_context)
    return "\n".join(parts)


async def get_comment_stats(db: AsyncSession, site_id: str) -> CommentStats:
    today_start = datetime.now(timezone.utc).replace(
        hour=0, minute=0, second=0, microsecond=0, tzinfo=None
    )

    result = await db.execute(
        select(
            func.count().label("total"),
            func.sum((Comment.status == "approved").cast(Integer)).label("approved"),
            func.sum((Comment.status == "spam").cast(Integer)).label("spam"),
            func.sum((Comment.status == "replied").cast(Integer)).label("replied"),
            func.sum((Comment.status == "uncertain").cast(Integer)).label("uncertain"),
        ).where(Comment.site_id == site_id)
    )
    row = result.one()

    today_result = await db.execute(
        select(func.count()).where(
            and_(Comment.site_id == site_id, Comment.created_at >= today_start)
        )
    )
    today_count = today_result.scalar() or 0

    return CommentStats(
        total=row.total or 0,
        approved=row.approved or 0,
        spam=row.spam or 0,
        replied=row.replied or 0,
        uncertain=row.uncertain or 0,
        today=today_count,
    )
