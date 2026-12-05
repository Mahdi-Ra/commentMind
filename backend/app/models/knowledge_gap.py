from sqlalchemy import DateTime, ForeignKey, Integer, JSON, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column
from app.core.database import Base
import uuid


class KnowledgeGap(Base):
    __tablename__ = "knowledge_gaps"
    __table_args__ = (UniqueConstraint("site_id", "topic", name="uq_knowledge_gap_site_topic"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    site_id: Mapped[str] = mapped_column(String, ForeignKey("sites.id", ondelete="CASCADE"), nullable=False)
    owner_id: Mapped[str] = mapped_column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    topic: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    example_questions: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    related_comment_ids: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    occurrence_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    knowledge_coverage: Mapped[str] = mapped_column(String, nullable=False)
    priority: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False, default="open")
    suggested_knowledge: Mapped[str] = mapped_column(Text, nullable=True)
    first_detected_at: Mapped[DateTime] = mapped_column(DateTime, server_default=func.now())
    last_detected_at: Mapped[DateTime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())
    resolved_at: Mapped[DateTime] = mapped_column(DateTime, nullable=True)
