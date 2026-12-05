import uuid

from sqlalchemy import Boolean, DateTime, ForeignKey, JSON, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class BrandVoiceExample(Base):
    __tablename__ = "brand_voice_examples"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    site_id: Mapped[str] = mapped_column(String, ForeignKey("sites.id", ondelete="CASCADE"), nullable=False, index=True)
    example_comment: Mapped[str] = mapped_column(Text, nullable=False)
    approved_reply: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str | None] = mapped_column(String, nullable=True)
    language: Mapped[str] = mapped_column(String, default="en", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[DateTime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[DateTime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())

    site: Mapped["Site"] = relationship("Site", back_populates="brand_voice_examples")


class BrandVoiceLearningCandidate(Base):
    __tablename__ = "brand_voice_learning_candidates"
    __table_args__ = (
        UniqueConstraint("site_id", "comment_id", "preference_key", name="uq_brand_voice_candidate_source"),
    )

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    site_id: Mapped[str] = mapped_column(String, ForeignKey("sites.id", ondelete="CASCADE"), nullable=False, index=True)
    comment_id: Mapped[str] = mapped_column(String, ForeignKey("comments.id", ondelete="CASCADE"), nullable=False)
    preference_key: Mapped[str] = mapped_column(String, nullable=False)
    suggested_value: Mapped[dict] = mapped_column(JSON, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String, default="pending", nullable=False)
    created_at: Mapped[DateTime] = mapped_column(DateTime, server_default=func.now())
    resolved_at: Mapped[DateTime | None] = mapped_column(DateTime, nullable=True)

    site: Mapped["Site"] = relationship("Site", back_populates="brand_voice_learning_candidates")
