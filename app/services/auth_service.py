from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import UUID, uuid4

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)
from app.models.refresh_token import RefreshToken
from app.models.user import User


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: datetime) -> datetime:
    """Normalize naive SQLite datetimes to UTC for safe comparison."""
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


async def register_user(db: AsyncSession, email: str, password: str) -> User:
    """Create a new user account if the email is not already registered."""
    normalized_email = email.strip().lower()
    existing = await db.scalar(select(User).where(User.email == normalized_email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        email=normalized_email,
        password_hash=hash_password(password),
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


async def issue_token_pair(
    db: AsyncSession,
    user_id: UUID,
    family_id: Optional[UUID] = None,
) -> tuple[str, str, RefreshToken]:
    """Create a short-lived access token and persist a hashed refresh token."""
    settings = get_settings()
    raw_refresh = generate_refresh_token()
    row = RefreshToken(
        user_id=user_id,
        family_id=family_id or uuid4(),
        token_hash=hash_refresh_token(raw_refresh),
        expires_at=_utcnow() + timedelta(days=settings.refresh_token_expire_days),
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    access_token = create_access_token(user_id)
    return access_token, raw_refresh, row


async def authenticate_user(db: AsyncSession, email: str, password: str) -> tuple[str, str]:
    """Validate credentials and return (access_token, raw_refresh_token)."""
    normalized_email = email.strip().lower()
    user = await db.scalar(select(User).where(User.email == normalized_email))
    if user is None or not verify_password(password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    access_token, raw_refresh, _ = await issue_token_pair(db, user.id)
    return access_token, raw_refresh


async def _revoke_family(db: AsyncSession, family_id: UUID, now: datetime) -> None:
    await db.execute(
        update(RefreshToken)
        .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=now)
    )


async def rotate_refresh_token(db: AsyncSession, raw_token: str) -> tuple[str, str]:
    """Validate a refresh token, detect reuse, rotate it, and return a new token pair."""
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing refresh token.",
        )

    now = _utcnow()
    token_hash = hash_refresh_token(raw_token)
    row = await db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token.",
        )

    # Reuse detection: an already-rotated/revoked token was presented again.
    if row.revoked_at is not None:
        await _revoke_family(db, row.family_id, now)
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has been revoked. Please sign in again.",
        )

    if _as_utc(row.expires_at) <= now:
        row.revoked_at = now
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token expired. Please sign in again.",
        )

    user = await db.scalar(select(User).where(User.id == row.user_id))
    if user is None:
        await _revoke_family(db, row.family_id, now)
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User no longer exists.",
        )

    settings = get_settings()
    new_raw_refresh = generate_refresh_token()
    new_row = RefreshToken(
        user_id=user.id,
        family_id=row.family_id,
        token_hash=hash_refresh_token(new_raw_refresh),
        expires_at=now + timedelta(days=settings.refresh_token_expire_days),
    )
    db.add(new_row)
    await db.flush()

    row.revoked_at = now
    row.replaced_by_id = new_row.id
    await db.commit()

    return create_access_token(user.id), new_raw_refresh


async def revoke_refresh_token(db: AsyncSession, raw_token: Optional[str]) -> None:
    """Revoke the refresh token's session family on sign-out."""
    if not raw_token:
        return
    token_hash = hash_refresh_token(raw_token)
    row = await db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
    if row is None:
        return
    await _revoke_family(db, row.family_id, _utcnow())
    await db.commit()
