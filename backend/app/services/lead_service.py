"""Deterministic lead qualification from existing comment analysis."""
from __future__ import annotations

from app.models.comment import Comment
from app.models.lead import Lead
from app.models.site import Site

LEAD_EVALUATION_VERSION = "lead-v1"
LEAD_INTENTS = {"purchase_intent", "pricing_inquiry", "product_inquiry", "contact_request"}


def evaluate_lead(comment: Comment, analysis: dict) -> dict | None:
    text = (comment.content or "").lower()
    intent = analysis.get("intent") or comment.intent
    if intent not in LEAD_INTENTS and not any(term in text for term in ("quote", "wholesale", "bulk", "salesperson")):
        return None
    if any(term in text for term in ("wholesale", "bulk", "distributor")):
        lead_type = "wholesale"
    elif any(term in text for term in ("quote", "quotation", "proposal")):
        lead_type = "quotation_request"
    elif intent == "pricing_inquiry":
        lead_type = "pricing_interest"
    elif intent == "contact_request" or any(term in text for term in ("call me", "contact me", "salesperson")):
        lead_type = "contact_request"
    elif intent == "purchase_intent":
        lead_type = "purchase"
    else:
        lead_type = "product_interest"

    high = lead_type in {"purchase", "quotation_request", "wholesale"} or any(term in text for term in ("asap", "urgent", "today"))
    priority = "high" if high else "medium" if intent in LEAD_INTENTS else "low"
    extracted = analysis.get("lead_extracted") if isinstance(analysis.get("lead_extracted"), dict) else {}
    extracted = {key: value for key, value in extracted.items() if value not in (None, "", [], {})}
    summary = analysis.get("lead_summary") if isinstance(analysis.get("lead_summary"), str) else comment.content[:240]
    action = analysis.get("lead_recommended_action") if isinstance(analysis.get("lead_recommended_action"), str) else "Reply promptly and clarify the visitor's requirements."
    return {"lead_type": lead_type, "priority": priority, "summary": summary[:500], "extracted_data": extracted, "recommended_action": action[:500], "evaluation_version": LEAD_EVALUATION_VERSION}


async def create_lead_if_needed(db, site: Site, comment: Comment, analysis: dict) -> Lead | None:
    data = evaluate_lead(comment, analysis)
    if not data:
        return None
    from sqlalchemy import select
    existing = (await db.execute(select(Lead).where(Lead.comment_id == comment.id))).scalar_one_or_none()
    if existing:
        return existing
    lead = Lead(site_id=site.id, comment_id=comment.id, owner_id=site.owner_id, **{key: data[key] for key in ("lead_type", "priority", "summary", "extracted_data", "recommended_action")})
    db.add(lead)
    await db.flush()
    return lead
