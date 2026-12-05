from sqlalchemy import String, Boolean, DateTime, Integer, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base
import uuid


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    email: Mapped[str] = mapped_column(String, unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String, nullable=False)
    full_name: Mapped[str] = mapped_column(String, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    auth_version: Mapped[int] = mapped_column(default=0, nullable=False)
    plan: Mapped[str] = mapped_column(String, default="free")  # free, starter, pro, agency
    trial_plan: Mapped[str] = mapped_column(String, nullable=True)
    trial_started_at: Mapped[DateTime] = mapped_column(DateTime, nullable=True)
    trial_ends_at: Mapped[DateTime] = mapped_column(DateTime, nullable=True)
    plan_ends_at: Mapped[DateTime] = mapped_column(DateTime, nullable=True)
    trial_reminder_sent_at: Mapped[DateTime] = mapped_column(DateTime, nullable=True)
    plan_reminder_sent_at: Mapped[DateTime] = mapped_column(DateTime, nullable=True)
    welcome_email_sent_at: Mapped[DateTime] = mapped_column(DateTime, nullable=True)
    manual_comment_handling_seconds: Mapped[int] = mapped_column(Integer, default=180, nullable=False)
    created_at: Mapped[DateTime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[DateTime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())

    sites: Mapped[list["Site"]] = relationship("Site", back_populates="owner", cascade="all, delete-orphan")
