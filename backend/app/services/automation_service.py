"""Deterministic, conservative automation policy for analyzed comments."""
from __future__ import annotations

from typing import Any

AUTOMATION_EVALUATION_VERSION = "automation-v1"


def _contains(allowed: list[str] | None, value: str | None) -> bool:
    return bool(allowed) and bool(value) and value in allowed


def evaluate_automation(site: Any, analysis: dict, status: str) -> dict:
    """Apply fixed precedence. Safety rules always win over customer automation preferences."""
    intent = analysis.get("intent")
    sentiment = analysis.get("sentiment")
    reply_state = analysis.get("reply_safety_state")
    knowledge_coverage = analysis.get("knowledge_coverage")
    reply_confidence = float(analysis.get("reply_confidence") or 0)
    mode = site.automation_mode or "manual_only"

    if status == "spam":
        return _decision("ignore", "safety.spam", "Spam is never eligible for an automated reply.")
    if status != "approved":
        return _decision("require_approval", "moderation.not_approved", "The comment is not approved for automated publication.")
    if reply_state == "sensitive_or_escalation_required":
        return _decision("escalate", "safety.sensitive", "Sensitive or escalated comments require human handling.")
    if reply_state == "insufficient_knowledge":
        return _decision("require_approval", "safety.insufficient_knowledge", "Knowledge is insufficient for a safe automated reply.")
    if site.automation_escalate_complaints and intent in {"complaint", "order_issue"} and analysis.get("urgency") == "high":
        return _decision("escalate", "safety.high_risk_complaint", "High-risk complaints are escalated before automation rules.")
    if mode == "manual_only":
        return _decision("suggest_reply", "mode.manual_only", "Manual-only mode never publishes replies automatically.")
    if mode == "suggest_replies":
        return _decision("suggest_reply", "mode.suggest_replies", "Suggestions require human approval before publication.")
    if not site.auto_reply:
        return _decision("require_approval", "setting.auto_reply_disabled", "Auto-reply is disabled for this site.")
    # "Partial" means retrieval found relevant evidence but not enough to give the
    # global quality evaluator a blanket safe-to-publish result. It is distinct
    # from insufficient or unavailable knowledge, both of which are blocked
    # above. In safe-auto mode, the account owner's confidence threshold is the
    # explicit control for this bounded case.
    partial_knowledge_allowed = (
        reply_state == "needs_review"
        and knowledge_coverage == "partial"
        and not analysis.get("unsupported_claims")
    )
    if reply_state != "safe_to_auto_reply" and not partial_knowledge_allowed:
        return _decision("require_approval", "safety.reply_state", "The reply quality evaluation requires review.")
    if reply_confidence < site.automation_confidence_threshold:
        return _decision("require_approval", "threshold.reply_confidence", "Reply confidence is below this site's automation threshold.")
    if not _contains(site.automation_allowed_intents, intent):
        return _decision("require_approval", "allowlist.intent", "This intent is not allowed for automatic replies.")
    if site.automation_allowed_sentiments and not _contains(site.automation_allowed_sentiments, sentiment):
        return _decision("require_approval", "allowlist.sentiment", "This sentiment is not allowed for automatic replies.")
    if not analysis.get("reply"):
        return _decision("mark_for_review", "reply.missing", "No reply was generated for this comment.")
    if partial_knowledge_allowed:
        return _decision(
            "auto_reply",
            "safe_auto_reply.partial_knowledge",
            "Relevant knowledge was found and the reply meets this site's configured confidence threshold.",
        )
    return _decision("auto_reply", "safe_auto_reply", "All safety checks and site automation rules passed.")


def _decision(action: str, rule: str, reason: str) -> dict:
    return {
        "automation_decision": action,
        "automation_rule": rule,
        "automation_reason": reason,
        "automation_evaluation_version": AUTOMATION_EVALUATION_VERSION,
    }


def workflow_for_decision(status: str, analysis: dict) -> str:
    if status == "spam":
        return "dismissed"
    if status == "replied":
        return "auto_answered"
    if analysis.get("automation_decision") == "escalate":
        return "escalated"
    if analysis.get("automation_decision") == "require_approval" or status == "uncertain":
        return "needs_review"
    if analysis.get("reply"):
        return "ai_suggested"
    return "unanswered"
