import hashlib
import logging
import secrets
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.deps import get_current_user
from src.config import settings
from src.database import get_db
from src.models.domain import BlacklistedToken, User, Wallet
from src.schemas.auth import (
    AuthResponse,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    MessageResponse,
    RegisterRequest,
    ResetPasswordRequest,
    UpdateProfileRequest,
    UserProfileResponse,
)
from src.services.email_service import send_password_reset_email, send_welcome_email
from src.services.notification_service import send_push_notification

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["auth"])


def _generate_token(user_id: str) -> str:
    return jwt.encode(
        {"user_id": user_id},
        settings.JWT_SECRET,
        algorithm=settings.JWT_ALGORITHM,
    )


def _user_to_dict(user: User) -> dict:
    return {
        "id": str(user.id),
        "email": user.email,
        "name": user.name,
        "role": user.role,
        "created_at": user.created_at.isoformat() if user.created_at else None,
    }


@router.post("/register", status_code=201)
async def register(
    payload: RegisterRequest,
    db: AsyncSession = Depends(get_db),
) -> AuthResponse:
    existing = await db.execute(
        select(User).where(User.email == payload.email)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User already exists with this email",
        )

    hashed = bcrypt.hashpw(
        payload.password.encode("utf-8"), bcrypt.gensalt()
    ).decode("utf-8")

    user = User(
        email=payload.email,
        password=hashed,
        name=payload.name,
        phone=payload.phone,
        role=payload.role,
    )
    db.add(user)
    await db.flush()
    await db.refresh(user)

    wallet = Wallet(user_id=user.id)
    db.add(wallet)
    await db.flush()

    token = _generate_token(str(user.id))

    await send_welcome_email(user.email, user.name)
    await send_push_notification(
        db, user.id,
        "Welcome to EcoTrack!",
        "Thanks for joining! Schedule your first pickup and start earning rewards.",
        type="SYSTEM",
    )

    return AuthResponse(
        message="User registered successfully",
        user=_user_to_dict(user),
        token=token,
    )


@router.post("/login")
async def login(
    payload: LoginRequest,
    db: AsyncSession = Depends(get_db),
) -> AuthResponse:
    result = await db.execute(
        select(User).where(User.email == payload.email)
    )
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )

    if not bcrypt.checkpw(
        payload.password.encode("utf-8"), user.password.encode("utf-8")
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account deactivated",
        )

    token = _generate_token(str(user.id))

    return AuthResponse(
        message="Login successful",
        user={
            "id": str(user.id),
            "email": user.email,
            "name": user.name,
            "phone": user.phone,
            "address": user.address,
            "role": user.role,
            "is_active": user.is_active,
            "email_verified": user.email_verified,
            "created_at": user.created_at.isoformat() if user.created_at else None,
        },
        token=token,
    )


@router.get("/me")
async def get_profile(
    current_user: User = Depends(get_current_user),
) -> UserProfileResponse:
    return UserProfileResponse(
        id=str(current_user.id),
        email=current_user.email,
        name=current_user.name,
        phone=current_user.phone,
        address=current_user.address,
        role=current_user.role,
        is_active=current_user.is_active,
        email_verified=current_user.email_verified,
        created_at=current_user.created_at,
    )


@router.put("/me")
async def update_profile(
    payload: UpdateProfileRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    update_data = payload.model_dump(exclude_unset=True)
    if update_data:
        for field, value in update_data.items():
            setattr(current_user, field, value)
        db.add(current_user)
        await db.flush()

    return MessageResponse(message="Profile updated successfully")


@router.put("/change-password")
async def change_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    if not bcrypt.checkpw(
        payload.current_password.encode("utf-8"),
        current_user.password.encode("utf-8"),
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Current password is incorrect",
        )

    hashed = bcrypt.hashpw(
        payload.new_password.encode("utf-8"), bcrypt.gensalt()
    ).decode("utf-8")
    current_user.password = hashed
    db.add(current_user)
    await db.flush()

    return MessageResponse(message="Password changed successfully")


@router.post("/forgot-password")
async def forgot_password(
    payload: ForgotPasswordRequest,
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    result = await db.execute(
        select(User).where(User.email == payload.email)
    )
    user = result.scalar_one_or_none()
    if user:
        token = secrets.token_urlsafe(32)
        user.password_reset_token = token
        user.password_reset_token_expires_at = datetime.now(timezone.utc) + timedelta(hours=1)
        db.add(user)
        await db.flush()
        reset_link = f"{settings.CORS_ORIGINS.split(',')[0]}/auth/reset-password?token={token}"
        await send_password_reset_email(user.email, user.name, reset_link)

    return MessageResponse(
        message="If an account exists with this email, a password reset link has been sent"
    )


@router.post("/reset-password")
async def reset_password(
    payload: ResetPasswordRequest,
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    result = await db.execute(
        select(User).where(User.password_reset_token == payload.token)
    )
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired reset token",
        )

    if user.password_reset_token_expires_at and user.password_reset_token_expires_at < datetime.now(timezone.utc):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Reset token has expired",
        )

    hashed = bcrypt.hashpw(
        payload.new_password.encode("utf-8"), bcrypt.gensalt()
    ).decode("utf-8")
    user.password = hashed
    user.password_reset_token = None
    user.password_reset_token_expires_at = None
    db.add(user)
    await db.flush()

    return MessageResponse(message="Password reset successfully")


@router.post("/logout")
async def logout(
    credentials: HTTPAuthorizationCredentials = Depends(HTTPBearer(auto_error=False)),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    if credentials is None:
        return MessageResponse(message="Logged out successfully", success=True)

    token_hash = hashlib.sha256(credentials.credentials.encode()).hexdigest()
    existing = await db.execute(
        select(BlacklistedToken).where(BlacklistedToken.token_hash == token_hash)
    )
    if existing.scalar_one_or_none() is None:
        try:
            payload = jwt.decode(
                credentials.credentials,
                settings.JWT_SECRET,
                algorithms=[settings.JWT_ALGORITHM],
            )
        except (jwt.ExpiredSignatureError, jwt.InvalidTokenError):
            payload = {}

        exp = payload.get("exp", datetime.now(timezone.utc).timestamp())
        expires_at = datetime.fromtimestamp(exp, tz=timezone.utc) if isinstance(exp, (int, float)) else datetime.now(timezone.utc) + timedelta(days=7)

        bl = BlacklistedToken(
            token_hash=token_hash,
            expires_at=expires_at,
        )
        db.add(bl)
        await db.flush()

    return MessageResponse(message="Logged out successfully", success=True)
