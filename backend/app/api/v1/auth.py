from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

import hashlib

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import func, select
from app.core.database import get_db
from app.core.config import settings
from app.core.security import decode_token, get_password_hash, verify_password, create_access_token
from app.core.plans import plan_info
from app.models.user import User
from app.services.email_service import (
    send_admin_signup_notification,
    send_password_reset_email,
    send_verification_email,
)
from app.schemas.auth import (
    PasswordResetConfirm,
    EmailVerificationConfirm,
    PasswordResetRequest,
    PasswordResetResponse,
    UserRegister,
    UserLogin,
    Token,
    UserOut,
    UserProfileUpdate,
    UserPasswordChange,
    OnboardingStatus,
)
from app.api.v1.deps import get_current_user, is_platform_admin
from app.core.rate_limit import check_rate_limit

router = APIRouter(prefix="/auth", tags=["Auth"])


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _email_key(email: str) -> str:
    return hashlib.sha256(email.strip().lower().encode()).hexdigest()[:24]


def _user_out(user: User) -> UserOut:
    """Build UserOut with plan limits attached."""
    info = plan_info(user.plan)
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    trial_days_left = None
    if user.trial_ends_at and user.trial_ends_at > now:
        delta = user.trial_ends_at - now
        trial_days_left = max(1, delta.days + (1 if delta.seconds else 0))
    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        plan=user.plan,
        is_active=user.is_active,
        is_verified=user.is_verified,
        is_admin=is_platform_admin(user),
        plan_display_name=info["display_name"],
        plan_max_sites=info["max_sites"],
        plan_max_comments_month=info["max_comments_month"],
        trial_plan=user.trial_plan,
        trial_ends_at=user.trial_ends_at,
        trial_days_left=trial_days_left,
        plan_ends_at=user.plan_ends_at,
        manual_comment_handling_seconds=user.manual_comment_handling_seconds,
    )


@router.post("/register", response_model=Token)
async def register(
    payload: UserRegister,
    background_tasks: BackgroundTasks,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    await check_rate_limit(
        f"register:{_client_ip(request)}", limit=settings.AUTH_REGISTER_LIMIT_PER_HOUR, window_seconds=3600,
        message="Too many sign-up attempts. Please try again later.",
    )
    result = await db.execute(select(User).where(User.email == payload.email))
    if result.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Email already registered")

    user = User(
        email=payload.email,
        hashed_password=get_password_hash(payload.password),
        full_name=payload.full_name,
    )
    db.add(user)
    await db.flush()

    verification_token = create_access_token(
        {"sub": user.id, "purpose": "email_verification"},
        expires_delta=timedelta(hours=24),
    )
    verification_url = f"{settings.FRONTEND_BASE_URL}/auth?{urlencode({'verify_token': verification_token})}"
    background_tasks.add_task(send_verification_email, user.email, verification_url)
    background_tasks.add_task(send_admin_signup_notification, user.email, user.full_name)

    token = create_access_token({"sub": user.id, "av": user.auth_version})
    return Token(access_token=token)


@router.post("/login", response_model=Token)
async def login(payload: UserLogin, request: Request, db: AsyncSession = Depends(get_db)):
    await check_rate_limit(
        f"login:{_client_ip(request)}:{_email_key(payload.email)}", limit=settings.AUTH_LOGIN_LIMIT_PER_15_MINUTES, window_seconds=900,
        message="Too many sign-in attempts. Please try again in 15 minutes.",
    )
    result = await db.execute(select(User).where(User.email == payload.email))
    user = result.scalar_one_or_none()

    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    token = create_access_token({"sub": user.id, "av": user.auth_version})
    return Token(access_token=token)


@router.post("/forgot-password", response_model=PasswordResetResponse)
async def forgot_password(
    payload: PasswordResetRequest,
    background_tasks: BackgroundTasks,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    await check_rate_limit(
        f"reset:{_client_ip(request)}:{_email_key(payload.email)}", limit=settings.AUTH_PASSWORD_RESET_LIMIT_PER_HOUR, window_seconds=3600,
        message="Too many password reset requests. Please try again later.",
    )
    result = await db.execute(select(User).where(User.email == payload.email))
    user = result.scalar_one_or_none()

    if user:
        token = create_access_token(
            {"sub": user.id, "purpose": "password_reset"},
            expires_delta=timedelta(minutes=30),
        )
        reset_url = f"{settings.FRONTEND_BASE_URL}/auth?{urlencode({'reset_token': token})}"
        background_tasks.add_task(send_password_reset_email, user.email, reset_url)

    return PasswordResetResponse(
        message="If an account exists for that email, a reset link has been sent."
    )


@router.post("/verify-email", response_model=PasswordResetResponse)
async def verify_email(payload: EmailVerificationConfirm, db: AsyncSession = Depends(get_db)):
    data = decode_token(payload.token)
    if not data or data.get("purpose") != "email_verification" or not data.get("sub"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired verification link")

    result = await db.execute(select(User).where(User.id == data["sub"]))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired verification link")

    user.is_verified = True
    await db.flush()
    return PasswordResetResponse(message="Your email address has been verified.")


@router.post("/resend-verification", response_model=PasswordResetResponse)
async def resend_verification(
    background_tasks: BackgroundTasks,
    request: Request,
    current_user: User = Depends(get_current_user),
):
    await check_rate_limit(
        f"verification:{current_user.id}", limit=settings.AUTH_VERIFICATION_RESEND_LIMIT_PER_HOUR, window_seconds=3600,
        message="Too many verification emails requested. Please try again later.",
    )
    if not current_user.is_verified:
        verification_token = create_access_token(
            {"sub": current_user.id, "purpose": "email_verification"},
            expires_delta=timedelta(hours=24),
        )
        verification_url = f"{settings.FRONTEND_BASE_URL}/auth?{urlencode({'verify_token': verification_token})}"
        background_tasks.add_task(send_verification_email, current_user.email, verification_url)

    return PasswordResetResponse(message="If your email is not yet verified, a verification link has been sent.")


@router.post("/reset-password", status_code=204)
async def reset_password(payload: PasswordResetConfirm, db: AsyncSession = Depends(get_db)):
    data = decode_token(payload.token)
    if not data or data.get("purpose") != "password_reset" or not data.get("sub"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired reset link")

    result = await db.execute(select(User).where(User.id == data["sub"]))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired reset link")

    if verify_password(payload.new_password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must be different from the current password",
        )

    user.hashed_password = get_password_hash(payload.new_password)
    user.auth_version += 1


@router.get("/me", response_model=UserOut)
async def me(current_user: User = Depends(get_current_user)):
    return _user_out(current_user)


@router.get("/onboarding", response_model=OnboardingStatus)
async def onboarding_status(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    from app.models.comment import Comment
    from app.models.knowledge import KnowledgeChunk
    from app.models.site import Site

    sites = list((await db.execute(select(Site).where(Site.owner_id == current_user.id))).scalars().all())
    site_ids = [site.id for site in sites]
    if not site_ids:
        return OnboardingStatus(has_site=False, has_knowledge=False, has_connection=False, has_processed_comment=False)
    knowledge_count = await db.scalar(select(func.count()).select_from(KnowledgeChunk).where(KnowledgeChunk.site_id.in_(site_ids))) or 0
    processed_count = await db.scalar(select(func.count()).select_from(Comment).where(Comment.site_id.in_(site_ids), Comment.processed_at.is_not(None))) or 0
    return OnboardingStatus(
        has_site=True,
        has_knowledge=knowledge_count > 0,
        has_connection=any(site.last_connected_at for site in sites),
        has_processed_comment=processed_count > 0,
    )


@router.patch("/me", response_model=UserOut)
async def update_me(
    payload: UserProfileUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if payload.full_name is not None:
        name = payload.full_name.strip()
        current_user.full_name = name if name else None
    if payload.manual_comment_handling_seconds is not None:
        current_user.manual_comment_handling_seconds = payload.manual_comment_handling_seconds
    await db.flush()
    return _user_out(current_user)


@router.post("/change-password", status_code=204)
async def change_password(
    payload: UserPasswordChange,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if not verify_password(payload.current_password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect",
        )
    if verify_password(payload.new_password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must be different from the current password",
        )
    current_user.hashed_password = get_password_hash(payload.new_password)
    current_user.auth_version += 1
    await db.flush()
