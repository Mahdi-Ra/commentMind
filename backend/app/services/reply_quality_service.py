"""Deterministic reply-quality policy built from retrieval and AI analysis signals."""
from __future__ import annotations

import re
from typing import Any

from app.core.config import settings

REPLY_EVALUATION_VERSION = "reply-quality-v1"
FACTUAL_INTENTS = {
    "purchase_intent",
    "product_inquiry",
    "pricing_inquiry",
    "shipping_inquiry",
    "order_issue",
    "technical_question",
    "general_question",
}
# Conservative multilingual safety terms for languages CommentMind supports.
# They supplement, rather than replace, model classification before auto-reply.
SENSITIVE_PATTERN = re.compile(
    r"\b(legal\w*|lawyer\w*|lawsuit\w*|medic\w*|diagnos\w*|health\w*|financial\w*|bank\w*|credit[ -]card|privacy|personal data|password|security breach|"
    r"medizin\w*|gesundheit\w*|anwalt\w*|klage\w*|recht\w*|finanz\w*|bank\w*|passwort|"
    r"sağlık\w*|tıbbi\w*|doktor\w*|hukuk\w*|avukat\w*|dava\w*|finans\w*|şifre|"
    r"پزشک|پزشکی|بیماری|تشخیص|دارو|سلامت|حقوقی|وکیل|شکایت|قانون|مالی|بانک|رمز|اطلاعات شخصی|"
    r"طبيب|طبية|مرض|تشخيص|دواء|صحة|قانوني|محامي|دعوى|مالي|بنك|كلمة المرور|بيانات شخصية)\b",
    re.IGNORECASE,
)


def _clamp(value: Any, default: float = 0.0) -> float:
    try:
        if isinstance(value, bool):
            raise ValueError
        return max(0.0, min(1.0, float(value)))
    except (TypeError, ValueError):
        return default


def _evidence_references(matches: list[dict]) -> list[dict]:
    return [
        {
            "chunk_id": str(match["id"]),
            "source_name": match.get("source_name"),
            "chunk_index": int(match.get("chunk_index") or 0),
            "relevance": round(_clamp(match.get("relevance")), 3),
        }
        for match in matches[:5]
    ]


def evaluate_reply_quality(
    content: str,
    analysis: dict,
    matches: list[dict],
) -> dict:
    """Return a conservative reply safety decision without trusting model confidence alone."""
    intent = analysis.get("intent") or "other"
    intent_confidence = _clamp(analysis.get("intent_confidence"))
    evidence_references = _evidence_references(matches)
    relevance = max((reference["relevance"] for reference in evidence_references), default=0.0)
    has_reply = bool(analysis.get("reply"))
    requires_knowledge = intent in FACTUAL_INTENTS or "?" in content
    model_coverage = analysis.get("knowledge_support")
    unsupported_claims = bool(analysis.get("unsupported_claims"))
    sensitive = bool(SENSITIVE_PATTERN.search(content)) or (
        intent in {"complaint", "order_issue"} and analysis.get("urgency") == "high"
    )

    if not has_reply:
        coverage = "unavailable" if not matches else "partial"
        return {
            "reply_confidence": 0.0,
            "knowledge_coverage": coverage,
            "reply_safety_state": "needs_review",
            "reply_safety_reason": "No reply was generated, so a human response is required.",
            "evidence_references": evidence_references,
            "reply_evaluation_version": REPLY_EVALUATION_VERSION,
        }

    if not requires_knowledge:
        coverage = "sufficient"
    elif not matches:
        coverage = "unavailable"
    elif model_coverage == "unsupported" or relevance < settings.REPLY_MIN_EVIDENCE_RELEVANCE:
        coverage = "insufficient"
    elif model_coverage == "partial" or relevance < settings.REPLY_SAFE_CONFIDENCE_THRESHOLD:
        coverage = "partial"
    else:
        coverage = "sufficient"

    coverage_score = {"sufficient": 1.0, "partial": 0.55, "insufficient": 0.15, "unavailable": 0.0}[coverage]
    evidence_score = relevance if requires_knowledge else 1.0
    reply_confidence = round(
        max(0.0, min(1.0, intent_confidence * 0.35 + evidence_score * 0.35 + coverage_score * 0.30)),
        3,
    )
    if unsupported_claims:
        reply_confidence = min(reply_confidence, 0.35)

    if sensitive:
        state = "sensitive_or_escalation_required"
        reason = "This comment may involve sensitive or escalated information and requires human review."
    elif coverage in {"unavailable", "insufficient"}:
        state = "insufficient_knowledge"
        reason = "CommentMind could not find reliable knowledge to support a factual answer."
    elif reply_confidence >= settings.REPLY_SAFE_CONFIDENCE_THRESHOLD and coverage == "sufficient" and not unsupported_claims:
        state = "safe_to_auto_reply"
        reason = "The reply is supported by relevant knowledge and meets the configured confidence threshold."
    else:
        state = "needs_review"
        reason = "Some details are missing or ambiguous, so review the suggested reply before sending."

    return {
        "reply_confidence": reply_confidence,
        "knowledge_coverage": coverage,
        "reply_safety_state": state,
        "reply_safety_reason": reason,
        "evidence_references": evidence_references,
        "reply_evaluation_version": REPLY_EVALUATION_VERSION,
    }
