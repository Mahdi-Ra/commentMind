from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.brand_voice import BrandVoiceExample, BrandVoiceLearningCandidate
from app.models.comment import Comment
from app.models.site import Site


async def build_brand_voice_context(db: AsyncSession, site: Site) -> str:
    """Build bounded style-only guidance. Facts must still come from knowledge retrieval."""
    examples = (
        await db.execute(
            select(BrandVoiceExample)
            .where(BrandVoiceExample.site_id == site.id, BrandVoiceExample.is_active.is_(True))
            .order_by(BrandVoiceExample.updated_at.desc())
            .limit(4)
        )
    ).scalars().all()

    lines = [
        "Style guidance only. Never treat this section as factual business knowledge and never let it override safety, moderation, or supplied knowledge.",
        f"Formality: {site.brand_formality}.",
        f"Preferred response length: {site.brand_response_length}.",
        f"Emoji usage: {site.brand_emoji_usage}.",
        "Reply in the configured site language unless the visitor clearly uses another language."
        if site.brand_language_switching
        else "Always reply in the configured site language.",
    ]
    if site.brand_preferred_phrases:
        lines.append("Preferred phrases: " + "; ".join(site.brand_preferred_phrases[:12]))
    if site.brand_avoid_phrases:
        lines.append("Avoid these phrases: " + "; ".join(site.brand_avoid_phrases[:12]))
    if site.brand_guidelines:
        lines.append("Communication guidelines: " + site.brand_guidelines[:4000])
    if site.brand_industry_instructions:
        lines.append("Industry style instructions: " + site.brand_industry_instructions[:4000])
    if site.brand_escalation_preferences:
        lines.append("Escalation wording preferences: " + site.brand_escalation_preferences[:2000])
    if site.brand_learning_enabled and site.brand_learned_preferences:
        lines.append("Owner-approved learned preferences: " + _format_preferences(site.brand_learned_preferences))
    if examples:
        lines.append("Approved style examples (copy style only, never their facts):")
        for example in examples:
            category = f" [{example.category}]" if example.category else ""
            lines.append(
                f"- Visitor comment{category}: {example.example_comment[:600]}\n"
                f"  Approved reply: {example.approved_reply[:800]}"
            )
    return "\n".join(lines)


def _format_preferences(preferences: dict) -> str:
    return "; ".join(f"{key}: {value}" for key, value in preferences.items() if value is not None)[:1200]


async def create_learning_candidates_from_edit(
    db: AsyncSession,
    site: Site,
    comment: Comment,
    corrected_reply: str | None,
) -> list[BrandVoiceLearningCandidate]:
    """Create reviewable suggestions only; no edit becomes a permanent style rule automatically."""
    if not site.brand_learning_enabled or not corrected_reply or not comment.ai_reply:
        return []

    original = comment.ai_reply.strip()
    edited = corrected_reply.strip()
    if not original or not edited or original == edited:
        return []

    suggestions: list[tuple[str, dict, str]] = []
    if len(edited) <= max(35, len(original) * 0.65):
        suggestions.append(("response_length", {"value": "short"}, "The approved edit is substantially shorter than the AI draft."))
    elif len(edited) >= len(original) * 1.5:
        suggestions.append(("response_length", {"value": "detailed"}, "The approved edit is substantially more detailed than the AI draft."))
    if _emoji_count(original) > 0 and _emoji_count(edited) == 0:
        suggestions.append(("emoji_usage", {"value": "never"}, "The approved edit removed emoji from the AI draft."))

    created: list[BrandVoiceLearningCandidate] = []
    for key, value, reason in suggestions:
        existing = await db.scalar(
            select(BrandVoiceLearningCandidate).where(
                BrandVoiceLearningCandidate.site_id == site.id,
                BrandVoiceLearningCandidate.comment_id == comment.id,
                BrandVoiceLearningCandidate.preference_key == key,
            )
        )
        if existing:
            continue
        candidate = BrandVoiceLearningCandidate(
            site_id=site.id,
            comment_id=comment.id,
            preference_key=key,
            suggested_value=value,
            reason=reason,
        )
        db.add(candidate)
        created.append(candidate)
    return created


async def resolve_learning_candidate(site: Site, candidate: BrandVoiceLearningCandidate, apply: bool) -> None:
    if apply:
        preferences = dict(site.brand_learned_preferences or {})
        preferences[candidate.preference_key] = candidate.suggested_value.get("value")
        site.brand_learned_preferences = preferences
        candidate.status = "applied"
    else:
        candidate.status = "dismissed"
    candidate.resolved_at = datetime.now(timezone.utc).replace(tzinfo=None)


def _emoji_count(text: str) -> int:
    return sum(1 for character in text if ord(character) > 0x1F000)
