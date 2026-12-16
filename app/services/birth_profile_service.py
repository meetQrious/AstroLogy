from typing import List
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.birth_profile import BirthProfile
from app.schemas.birth_profile import BirthProfileCreate, BirthProfileUpdate
from app.services import place_service


async def list_birth_profiles(db: AsyncSession, user_id: UUID) -> List[BirthProfile]:
    """Return all birth profiles owned by the user, newest first."""
    result = await db.scalars(
        select(BirthProfile)
        .where(BirthProfile.user_id == user_id)
        .order_by(BirthProfile.updated_at.desc())
    )
    return list(result.all())


async def create_birth_profile(
    db: AsyncSession,
    user_id: UUID,
    payload: BirthProfileCreate,
) -> BirthProfile:
    """Create and persist a new birth profile, auto-resolving coordinates if omitted."""
    place_name = payload.place_name.strip()
    latitude = payload.latitude
    longitude = payload.longitude
    timezone_offset = payload.timezone_offset

    if latitude is None or longitude is None or timezone_offset is None:
        resolved = await place_service.resolve_place_coordinates(
            place_name,
            target_date=payload.birth_date,
            target_time=payload.birth_time,
        )
        if resolved is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=(
                    "Could not resolve coordinates for the birth place. "
                    "Please select a suggested city or provide latitude and longitude."
                ),
            )
        place_name = resolved.place_name
        if latitude is None:
            latitude = resolved.latitude
        if longitude is None:
            longitude = resolved.longitude
        if timezone_offset is None:
            timezone_offset = resolved.timezone_offset

    profile = BirthProfile(
        user_id=user_id,
        name=payload.name.strip(),
        birth_date=payload.birth_date,
        birth_time=payload.birth_time,
        place_name=place_name,
        latitude=latitude,
        longitude=longitude,
        timezone_offset=timezone_offset,
        ayanamsa=payload.ayanamsa.strip().upper(),
        notes=payload.notes.strip() if payload.notes else None,
    )
    db.add(profile)
    await db.commit()
    await db.refresh(profile)
    return profile


async def get_birth_profile(
    db: AsyncSession,
    user_id: UUID,
    profile_id: UUID,
) -> BirthProfile:
    """Fetch a single birth profile owned by the user or raise 404."""
    profile = await db.scalar(
        select(BirthProfile).where(
            BirthProfile.id == profile_id,
            BirthProfile.user_id == user_id,
        )
    )
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Birth profile not found.",
        )
    return profile


async def update_birth_profile(
    db: AsyncSession,
    user_id: UUID,
    profile_id: UUID,
    payload: BirthProfileUpdate,
) -> BirthProfile:
    """Update fields on an existing birth profile owned by the user."""
    profile = await get_birth_profile(db, user_id, profile_id)
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        if isinstance(value, str):
            value = value.strip()
            if field == "ayanamsa":
                value = value.upper()
        setattr(profile, field, value)

    await db.commit()
    await db.refresh(profile)
    return profile


async def delete_birth_profile(
    db: AsyncSession,
    user_id: UUID,
    profile_id: UUID,
) -> None:
    """Delete a birth profile owned by the user."""
    profile = await get_birth_profile(db, user_id, profile_id)
    await db.delete(profile)
    await db.commit()
