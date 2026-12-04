from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # App
    APP_NAME: str = "CommentMind AI"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    SECRET_KEY: str = "change-me-in-production"
    PUBLIC_BASE_URL: str = "http://localhost:8000"
    FRONTEND_BASE_URL: str = "http://localhost:3000"

    # Database
    ASYNC_DATABASE_URL: str = "postgresql+asyncpg://commentmind:commentmind@db:5432/commentmind"
    DATABASE_URL_SYNC: str = "postgresql://commentmind:commentmind@db:5432/commentmind"

    # Redis
    REDIS_URL: str = "redis://redis:6379/0"

    # OpenAI
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o"

    # JWT
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 days
    ALGORITHM: str = "HS256"

    # Spam thresholds
    SPAM_CONFIDENCE_THRESHOLD: float = 0.85
    AUTO_APPROVE_THRESHOLD: float = 0.90
    REPLY_SAFE_CONFIDENCE_THRESHOLD: float = 0.86
    REPLY_REVIEW_CONFIDENCE_THRESHOLD: float = 0.55
    REPLY_MIN_EVIDENCE_RELEVANCE: float = 0.62

    # Widget
    WIDGET_RATE_LIMIT_PER_MINUTE: int = 30
    WIDGET_ALLOW_LOCALHOST_ORIGINS: bool = True

    # Crypto checkout
    USDT_TRC20_ADDRESS: str = ""
    TRX_ADDRESS: str = ""
    PAYMENT_ADMIN_EMAILS: str = ""
    ADMIN_EMAILS: str = ""

    # Google Search Console (optional, read-only OAuth connection)
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GOOGLE_OAUTH_REDIRECT_URI: str = ""

    # Shopify public app (optional until the Shopify integration is configured)
    SHOPIFY_CLIENT_ID: str = ""
    SHOPIFY_CLIENT_SECRET: str = ""
    SHOPIFY_OAUTH_REDIRECT_URI: str = ""
    SHOPIFY_API_VERSION: str = "2026-01"

    # SMTP for transactional account emails
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = ""
    SMTP_FROM_NAME: str = "CommentMind"
    SMTP_USE_TLS: bool = True

    # Account protection limits
    AUTH_LOGIN_LIMIT_PER_15_MINUTES: int = 10
    AUTH_REGISTER_LIMIT_PER_HOUR: int = 5
    AUTH_PASSWORD_RESET_LIMIT_PER_HOUR: int = 3
    AUTH_VERIFICATION_RESEND_LIMIT_PER_HOUR: int = 3

    # Account lifecycle
    SUPPORT_EMAIL: str = "hello@commentmind.website"
    TRIAL_REMINDER_DAYS: int = 2
    PLAN_RENEWAL_REMINDER_DAYS: int = 7

    class Config:
        env_file = ".env"


settings = Settings()
