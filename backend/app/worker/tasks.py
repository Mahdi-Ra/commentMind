"""
Celery tasks for background processing.

Main task: process_comment_async
  - Called by the widget endpoint immediately after saving a "pending" comment
  - Runs the full AI pipeline (embedding lookup → GPT analysis → status update)
  - Updates the comment row in-place when done
"""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone

from celery import Task

from app.worker.celery_app import celery_app

logger = logging.getLogger(__name__)


class _AsyncTask(Task):
    """Base task that runs async functions inside a fresh event loop."""

    def run_async(self, coro):
        return asyncio.run(coro)


@celery_app.task(
    bind=True,
    base=_AsyncTask,
    name="app.worker.tasks.process_comment_async",
    max_retries=3,
    default_retry_delay=15,
)
def process_comment_async(self, comment_id: str, site_id: str) -> dict:
    """
    Background task: run AI analysis on a saved comment and update its status.

    Args:
        comment_id: UUID of the Comment row (already saved as "pending")
        site_id:    UUID of the owning Site row

    Returns:
        dict with final status and ai_reply (for result inspection / webhooks)
    """
    return self.run_async(_run(self, comment_id, site_id))


@celery_app.task(base=_AsyncTask, name="app.worker.tasks.run_account_lifecycle")
def run_account_lifecycle() -> dict:
    """Send lifecycle emails and downgrade expired subscriptions every six hours."""
    return asyncio.run(_run_account_lifecycle())


async def _run_account_lifecycle() -> dict:
    from sqlalchemy import select
    from app.core.config import settings
    from app.core.database import AsyncSessionLocal
    from app.models.user import User
    from app.services.billing_service import downgrade_expired_plan
    from app.services.email_service import (
        send_plan_expired_email,
        send_plan_renewal_reminder_email,
        send_trial_ending_email,
        send_welcome_email,
    )

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    trial_reminder_cutoff = now + timedelta(days=settings.TRIAL_REMINDER_DAYS)
    plan_reminder_cutoff = now + timedelta(days=settings.PLAN_RENEWAL_REMINDER_DAYS)
    sent = {"welcome": 0, "trial_reminder": 0, "plan_reminder": 0, "expired": 0}

    async with AsyncSessionLocal() as db:
        users = list((await db.execute(select(User).where(User.is_active.is_(True)))).scalars().all())
        for user in users:
            if user.is_verified and not user.welcome_email_sent_at and send_welcome_email(user.email):
                user.welcome_email_sent_at = now
                sent["welcome"] += 1

            if user.trial_plan and user.trial_ends_at:
                if user.trial_ends_at <= now:
                    user.plan = "free"
                    user.trial_plan = None
                    user.trial_ends_at = None
                    user.trial_reminder_sent_at = None
                elif user.trial_ends_at <= trial_reminder_cutoff and not user.trial_reminder_sent_at:
                    if send_trial_ending_email(user.email, user.trial_plan, user.trial_ends_at.date().isoformat()):
                        user.trial_reminder_sent_at = now
                        sent["trial_reminder"] += 1

            if user.plan != "free" and not user.trial_plan and user.plan_ends_at:
                if user.plan_ends_at <= now:
                    if downgrade_expired_plan(user):
                        send_plan_expired_email(user.email)
                        sent["expired"] += 1
                elif user.plan_ends_at <= plan_reminder_cutoff and not user.plan_reminder_sent_at:
                    if send_plan_renewal_reminder_email(user.email, user.plan, user.plan_ends_at.date().isoformat()):
                        user.plan_reminder_sent_at = now
                        sent["plan_reminder"] += 1
        await db.commit()
    logger.info("Account lifecycle completed: %s", sent)
    return sent


async def _run(task, comment_id: str, site_id: str) -> dict:
    from sqlalchemy import select
    from app.core.database import AsyncSessionLocal
    from app.models.comment import Comment
    from app.models.site import Site
    from app.models.knowledge import KnowledgeChunk
    from app.services.ai_service import analyze_comment
    from app.services.comment_service import _build_page_context, determine_comment_status
    from app.services.embedding_service import get_relevant_chunk_matches
    from app.services.reply_quality_service import evaluate_reply_quality
    from app.services.automation_service import evaluate_automation, workflow_for_decision
    from app.services.audit_service import write_audit_log
    from app.services.email_service import send_automation_owner_notification, send_high_priority_lead_notification
    from app.services.lead_service import create_lead_if_needed
    from app.services.knowledge_gap_service import record_knowledge_gap
    from app.services.search_console_service import get_page_query_context
    from app.services.brand_voice_service import build_brand_voice_context

    async with AsyncSessionLocal() as db:
        try:
            # Load comment
            result = await db.execute(select(Comment).where(Comment.id == comment_id).with_for_update())
            comment = result.scalar_one_or_none()
            if not comment:
                logger.error("Comment %s not found", comment_id)
                return {"error": "comment_not_found"}
            if comment.processed_at:
                return {"comment_id": comment_id, "status": comment.status, "skipped": "already_processed"}

            # Load site
            result = await db.execute(select(Site).where(Site.id == site_id))
            site = result.scalar_one_or_none()
            if not site:
                logger.error("Site %s not found", site_id)
                return {"error": "site_not_found"}

            # Get relevant knowledge via vector search
            knowledge_matches = await get_relevant_chunk_matches(
                db, site_id, comment.content, limit=8
            )
            knowledge_context = "\n---\n".join(match["content"] for match in knowledge_matches)
            search_context = await get_page_query_context(db, site_id, comment.post_url)
            brand_voice_context = await build_brand_voice_context(db, site)

            # Run AI analysis
            analysis = await analyze_comment(
                content=comment.content,
                site_name=site.name,
                tone=site.tone,
                language=site.language,
                knowledge_context=knowledge_context,
                page_context=_build_page_context(comment, search_context),
                custom_instructions=site.custom_instructions or "",
                brand_voice_context=brand_voice_context,
            )
            analysis.update(evaluate_reply_quality(comment.content, analysis, knowledge_matches))

            # Determine final status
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

            # Update comment in DB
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
            is_external_publish = bool(comment.external_id and comment.external_id.startswith("wp-pending-"))
            comment.publication_state = "pending" if status == "replied" and is_external_publish else ("published" if status == "replied" else "not_applicable")
            comment.reply_sent = comment.publication_state == "published"
            now = datetime.now(timezone.utc).replace(tzinfo=None)
            comment.reply_sent_at = now if comment.reply_sent else None
            comment.processing_time_ms = analysis.get("processing_time_ms")
            comment.processed_at = now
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
                if lead.priority == "high" and site.owner:
                    send_high_priority_lead_notification(site.owner.email, site.name, lead.summary)
            if gap:
                await write_audit_log(db, action="knowledge_gap.detected", site_id=site.id, target_type="knowledge_gap", target_id=gap.id, metadata={"topic": gap.topic, "occurrences": gap.occurrence_count})
            if analysis.get("notify_owner") and site.owner:
                send_automation_owner_notification(
                    site.owner.email,
                    site.name,
                    analysis.get("automation_decision") or "review",
                    analysis.get("automation_reason") or "A comment needs your attention.",
                )

            await db.commit()

            logger.info(
                "Comment %s processed: status=%s spam=%.2f",
                comment_id,
                status,
                spam_score,
            )
            return {
                "comment_id": comment_id,
                "status": status,
                "ai_reply": analysis.get("reply"),
                "spam_score": spam_score,
                "moderation_confidence": moderation_confidence,
                "intent": analysis.get("intent"),
                "intent_confidence": analysis.get("intent_confidence"),
                "reply_confidence": analysis.get("reply_confidence"),
                "reply_safety_state": analysis.get("reply_safety_state"),
                "automation_decision": analysis.get("automation_decision"),
            }

        except Exception as exc:
            await db.rollback()
            logger.exception("Error processing comment %s: %s", comment_id, exc)
            raise task.retry(exc=exc)
