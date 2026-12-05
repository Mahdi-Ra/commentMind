from sqlalchemy import String, Boolean, DateTime, ForeignKey, Text, func, Float, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base
import uuid


class Site(Base):
    __tablename__ = "sites"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    owner_id: Mapped[str] = mapped_column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)

    name: Mapped[str] = mapped_column(String, nullable=False)
    domain: Mapped[str] = mapped_column(String, nullable=False)
    api_key_hash: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    widget_key_hash: Mapped[str | None] = mapped_column(String, unique=True, nullable=True)

    # AI Settings
    tone: Mapped[str] = mapped_column(String, default="friendly")  # formal, friendly, professional
    language: Mapped[str] = mapped_column(String, default="en")
    custom_instructions: Mapped[str] = mapped_column(Text, nullable=True)

    # Brand voice is style guidance only. It is intentionally kept separate from factual knowledge.
    brand_formality: Mapped[str] = mapped_column(String, default="balanced", nullable=False)
    brand_response_length: Mapped[str] = mapped_column(String, default="short", nullable=False)
    brand_emoji_usage: Mapped[str] = mapped_column(String, default="sparingly", nullable=False)
    brand_language_switching: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    brand_preferred_phrases: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    brand_avoid_phrases: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    brand_guidelines: Mapped[str] = mapped_column(Text, nullable=True)
    brand_industry_instructions: Mapped[str] = mapped_column(Text, nullable=True)
    brand_escalation_preferences: Mapped[str] = mapped_column(Text, nullable=True)
    brand_learning_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    brand_learned_preferences: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    # Moderation Settings
    auto_reply: Mapped[bool] = mapped_column(Boolean, default=True)
    auto_approve: Mapped[bool] = mapped_column(Boolean, default=True)
    auto_spam: Mapped[bool] = mapped_column(Boolean, default=True)
    spam_threshold: Mapped[float] = mapped_column(Float, default=0.85)
    approve_threshold: Mapped[float] = mapped_column(Float, default=0.90)

    # Reply automation defaults to manual review. Safe auto-reply requires an explicit opt-in.
    automation_mode: Mapped[str] = mapped_column(String, default="manual_only", nullable=False)
    automation_confidence_threshold: Mapped[float] = mapped_column(Float, default=0.90, nullable=False)
    automation_allowed_intents: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    automation_allowed_sentiments: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    automation_escalate_complaints: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    automation_notify_owner: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    last_connected_at: Mapped[DateTime] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[DateTime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[DateTime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())

    owner: Mapped["User"] = relationship("User", back_populates="sites", lazy="selectin")
    comments: Mapped[list["Comment"]] = relationship("Comment", back_populates="site", cascade="all, delete-orphan")
    knowledge_chunks: Mapped[list["KnowledgeChunk"]] = relationship("KnowledgeChunk", back_populates="site", cascade="all, delete-orphan")
    brand_voice_examples: Mapped[list["BrandVoiceExample"]] = relationship("BrandVoiceExample", back_populates="site", cascade="all, delete-orphan")
    brand_voice_learning_candidates: Mapped[list["BrandVoiceLearningCandidate"]] = relationship("BrandVoiceLearningCandidate", back_populates="site", cascade="all, delete-orphan")
