from sqlalchemy import String, Boolean, DateTime, ForeignKey, Text, func, Float, Integer, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base
import uuid


class Comment(Base):
    __tablename__ = "comments"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    site_id: Mapped[str] = mapped_column(String, ForeignKey("sites.id"), nullable=False)
    
    # Original comment data
    external_id: Mapped[str] = mapped_column(String, nullable=True)  # WP comment ID
    author_name: Mapped[str] = mapped_column(String, nullable=True)
    author_email: Mapped[str] = mapped_column(String, nullable=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    post_title: Mapped[str] = mapped_column(String, nullable=True)
    post_url: Mapped[str] = mapped_column(String, nullable=True)
    product_sku: Mapped[str] = mapped_column(String, nullable=True)
    product_price: Mapped[str] = mapped_column(String, nullable=True)
    product_stock_status: Mapped[str] = mapped_column(String, nullable=True)
    product_context: Mapped[str] = mapped_column(Text, nullable=True)
    
    # AI Analysis
    status: Mapped[str] = mapped_column(String, default="pending")  # pending, approved, spam, replied, uncertain
    intent: Mapped[str] = mapped_column(String, nullable=True)
    intent_confidence: Mapped[float] = mapped_column(Float, nullable=True)
    intent_reason: Mapped[str] = mapped_column(Text, nullable=True)
    classifier_version: Mapped[str] = mapped_column(String, nullable=True)
    spam_score: Mapped[float] = mapped_column(Float, nullable=True)
    moderation_confidence: Mapped[float] = mapped_column(Float, nullable=True)
    moderation_reason: Mapped[str] = mapped_column(Text, nullable=True)
    decision_source: Mapped[str] = mapped_column(String, default="ai", nullable=False)  # ai, manual
    sentiment: Mapped[str] = mapped_column(String, nullable=True)  # positive, neutral, negative, mixed
    sentiment_score: Mapped[float] = mapped_column(Float, nullable=True)
    urgency: Mapped[str] = mapped_column(String, nullable=True)  # low, normal, high
    detected_entities: Mapped[list[dict] | None] = mapped_column(JSON, nullable=True)
    reply_confidence: Mapped[float] = mapped_column(Float, nullable=True)
    knowledge_coverage: Mapped[str] = mapped_column(String, nullable=True)
    reply_safety_state: Mapped[str] = mapped_column(String, nullable=True)
    reply_safety_reason: Mapped[str] = mapped_column(Text, nullable=True)
    evidence_references: Mapped[list[dict] | None] = mapped_column(JSON, nullable=True)
    reply_evaluation_version: Mapped[str] = mapped_column(String, nullable=True)
    automation_decision: Mapped[str] = mapped_column(String, nullable=True)
    automation_rule: Mapped[str] = mapped_column(String, nullable=True)
    automation_reason: Mapped[str] = mapped_column(Text, nullable=True)
    automation_evaluation_version: Mapped[str] = mapped_column(String, nullable=True)
    workflow_status: Mapped[str] = mapped_column(String, nullable=False, default="new")
    internal_note: Mapped[str] = mapped_column(Text, nullable=True)
    
    # AI Reply
    ai_reply: Mapped[str] = mapped_column(Text, nullable=True)
    reply_sent: Mapped[bool] = mapped_column(Boolean, default=False)
    reply_sent_at: Mapped[DateTime] = mapped_column(DateTime, nullable=True)
    # `reply_sent` is retained for backwards compatibility. Publication state is
    # authoritative when an integration must confirm an external publish.
    publication_state: Mapped[str] = mapped_column(String, default="unknown", nullable=False)
    
    # Meta
    processing_time_ms: Mapped[int] = mapped_column(Integer, nullable=True)
    created_at: Mapped[DateTime] = mapped_column(DateTime, server_default=func.now())
    processed_at: Mapped[DateTime] = mapped_column(DateTime, nullable=True)

    site: Mapped["Site"] = relationship("Site", back_populates="comments")
