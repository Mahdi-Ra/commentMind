"""Deterministic grouping of repeated low-coverage questions into knowledge gaps."""
from __future__ import annotations

from sqlalchemy import select

from app.models.comment import Comment
from app.models.knowledge_gap import KnowledgeGap
from app.models.site import Site

TOPICS = {
    "international_shipping": ("International shipping", ("international", "germany", "shipping", "deliver abroad", "ارسال بین المللی", "ارسال بین‌المللی", "شحن دولي", "uluslararası kargo", "internationaler versand")),
    "delivery_times": ("Delivery times", ("delivery", "shipping", "arrive", "how long", "زمان ارسال", "کی میرسه", "مدة التوصيل", "teslimat süresi", "lieferzeit")),
    "return_policy": ("Return policy", ("return", "refund", "exchange", "مرجوع", "بازگشت", "استرداد", "إرجاع", "iade", "rückgabe")),
    "warranty": ("Warranty", ("warranty", "guarantee", "گارانتی", "ضمانت", "ضمان", "garanti", "garantie")),
    "compatibility": ("Product compatibility", ("compatible", "compatibility", "work with", "macos", "windows", "سازگار", "کار میکند", "متوافق", "uyumlu", "kompatibel")),
    "payment_methods": ("Payment methods", ("payment", "paypal", "card", "crypto", "پرداخت", "کارت", "دفع", "بطاقة", "ödeme", "kart", "zahlung")),
    "availability": ("Availability", ("available", "stock", "sold out", "back in stock", "موجود", "ناموجود", "مخزون", "متوفر", "stok", "verfügbar")),
    "installation": ("Installation", ("install", "setup", "configure", "نصب", "راه اندازی", "إعداد", "kurulum", "einrichtung")),
    "pricing": ("Pricing", ("price", "cost", "discount", "quote", "قیمت", "هزینه", "تخفیف", "سعر", "تكلفة", "fiyat", "preis")),
}


def classify_topic(comment: Comment) -> tuple[str, str]:
    text = (comment.content or "").lower()
    for key, (label, terms) in TOPICS.items():
        if any(term in text for term in terms):
            return key, label
    return "general_customer_question", "General customer question"


def gap_priority(comment: Comment, count: int) -> str:
    if comment.intent in {"purchase_intent", "pricing_inquiry"} or count >= 5:
        return "high"
    if count >= 3 or comment.knowledge_coverage == "insufficient":
        return "medium"
    return "low"


async def record_knowledge_gap(db, site: Site, comment: Comment) -> KnowledgeGap | None:
    if comment.knowledge_coverage not in {"partial", "insufficient", "unavailable"}:
        return None
    topic, description = classify_topic(comment)
    existing = (await db.execute(select(KnowledgeGap).where(KnowledgeGap.site_id == site.id, KnowledgeGap.topic == topic))).scalar_one_or_none()
    if existing:
        comment_ids = list(existing.related_comment_ids or [])
        if comment.id in comment_ids:
            return existing
        comment_ids = (comment_ids + [comment.id])[-20:]
        examples = list(existing.example_questions or [])
        if comment.content not in examples:
            examples = (examples + [comment.content[:300]])[-5:]
        existing.related_comment_ids = comment_ids
        existing.example_questions = examples
        existing.occurrence_count += 1
        existing.knowledge_coverage = "insufficient" if comment.knowledge_coverage in {"insufficient", "unavailable"} else existing.knowledge_coverage
        existing.priority = gap_priority(comment, existing.occurrence_count)
        return existing

    # One occurrence is observed but not promoted to a gap record yet.
    related = (await db.execute(select(Comment).where(Comment.site_id == site.id, Comment.knowledge_coverage.in_(["partial", "insufficient", "unavailable"])).order_by(Comment.created_at.desc()).limit(50))).scalars().all()
    same_topic = [item for item in related if classify_topic(item)[0] == topic]
    if len(same_topic) < 2:
        return None
    examples = [item.content[:300] for item in same_topic[:5]]
    gap = KnowledgeGap(
        site_id=site.id, owner_id=site.owner_id, topic=topic, description=description,
        example_questions=examples, related_comment_ids=[item.id for item in same_topic[:20]],
        occurrence_count=len(same_topic), knowledge_coverage=comment.knowledge_coverage,
        priority=gap_priority(comment, len(same_topic)), status="open",
        suggested_knowledge=f"Add a clear, owner-reviewed answer for: {description}. Include the exact policy or product details needed to answer these questions.\n\nOwner clarification needed: provide the factual information before publishing this knowledge.",
    )
    db.add(gap)
    await db.flush()
    return gap
