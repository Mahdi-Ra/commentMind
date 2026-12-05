from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class SiteCreate(BaseModel):
    name: str
    domain: str
    tone: str = "friendly"
    language: str = "en"
    custom_instructions: Optional[str] = Field(None, max_length=4000)
    brand_formality: str = Field("balanced", pattern="^(casual|balanced|formal)$")
    brand_response_length: str = Field("short", pattern="^(short|medium|detailed)$")
    brand_emoji_usage: str = Field("sparingly", pattern="^(never|sparingly|freely)$")
    brand_language_switching: bool = False
    brand_preferred_phrases: list[str] = Field(default_factory=list)
    brand_avoid_phrases: list[str] = Field(default_factory=list)
    brand_guidelines: Optional[str] = None
    brand_industry_instructions: Optional[str] = None
    brand_escalation_preferences: Optional[str] = None
    brand_learning_enabled: bool = False
    auto_reply: bool = True
    auto_approve: bool = True
    auto_spam: bool = True
    automation_mode: str = "manual_only"
    automation_confidence_threshold: float = Field(0.90, ge=0.5, le=1)
    automation_allowed_intents: list[str] = Field(default_factory=list)
    automation_allowed_sentiments: list[str] = Field(default_factory=list)
    automation_escalate_complaints: bool = True
    automation_notify_owner: bool = False


class SiteUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=120)
    domain: Optional[str] = Field(None, min_length=1, max_length=255)
    tone: Optional[str] = None
    language: Optional[str] = None
    custom_instructions: Optional[str] = Field(None, max_length=4000)
    brand_formality: Optional[str] = Field(None, pattern="^(casual|balanced|formal)$")
    brand_response_length: Optional[str] = Field(None, pattern="^(short|medium|detailed)$")
    brand_emoji_usage: Optional[str] = Field(None, pattern="^(never|sparingly|freely)$")
    brand_language_switching: Optional[bool] = None
    brand_preferred_phrases: Optional[list[str]] = None
    brand_avoid_phrases: Optional[list[str]] = None
    brand_guidelines: Optional[str] = Field(None, max_length=4000)
    brand_industry_instructions: Optional[str] = Field(None, max_length=4000)
    brand_escalation_preferences: Optional[str] = Field(None, max_length=2000)
    brand_learning_enabled: Optional[bool] = None
    auto_reply: Optional[bool] = None
    auto_approve: Optional[bool] = None
    auto_spam: Optional[bool] = None
    spam_threshold: Optional[float] = None
    approve_threshold: Optional[float] = None
    automation_mode: Optional[str] = Field(None, pattern="^(manual_only|suggest_replies|safe_auto_reply)$")
    automation_confidence_threshold: Optional[float] = Field(None, ge=0.5, le=1)
    automation_allowed_intents: Optional[list[str]] = None
    automation_allowed_sentiments: Optional[list[str]] = None
    automation_escalate_complaints: Optional[bool] = None
    automation_notify_owner: Optional[bool] = None


class SiteOut(BaseModel):
    id: str
    name: str
    domain: str
    tone: str
    language: str
    custom_instructions: Optional[str]
    brand_formality: str
    brand_response_length: str
    brand_emoji_usage: str
    brand_language_switching: bool
    brand_preferred_phrases: list[str] | None
    brand_avoid_phrases: list[str] | None
    brand_guidelines: Optional[str]
    brand_industry_instructions: Optional[str]
    brand_escalation_preferences: Optional[str]
    brand_learning_enabled: bool
    brand_learned_preferences: dict | None
    auto_reply: bool
    auto_approve: bool
    auto_spam: bool
    spam_threshold: float
    approve_threshold: float
    automation_mode: str
    automation_confidence_threshold: float
    automation_allowed_intents: list[str] | None
    automation_allowed_sentiments: list[str] | None
    automation_escalate_complaints: bool
    automation_notify_owner: bool
    is_active: bool
    last_connected_at: Optional[datetime] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class SiteWithKey(SiteOut):
    api_key: str  # Only shown on creation
    widget_key: str  # Only shown on creation; safe to use in the browser widget
