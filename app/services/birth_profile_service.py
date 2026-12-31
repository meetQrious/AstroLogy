from datetime import date, time
from typing import List, Optional
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.birth_profile import BirthProfile
from app.models.kundali_session import KundaliChatMessage, KundaliSession
from app.schemas.birth_profile import BirthProfileCreate, BirthProfileUpdate
from app.services import kundali_service, place_service, rectification_service


async def _resolve_place_fields(
    place_name: str,
    target_date: date,
    target_time: time,
    latitude: Optional[float],
    longitude: Optional[float],
    timezone_offset: Optional[float],
) -> tuple[str, float, float, float]:
    """Resolve missing coordinates or timezone from place name & birth timestamp."""
    clean_place = place_name.strip()
    if latitude is None or longitude is None or timezone_offset is None:
        resolved = await place_service.resolve_place_coordinates(
            clean_place,
            target_date=target_date,
            target_time=target_time,
        )
        if resolved is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=(
                    "Could not resolve coordinates for the birth place. "
                    "Please select a suggested city or provide latitude and longitude."
                ),
            )
        clean_place = resolved.place_name
        if latitude is None:
            latitude = resolved.latitude
        if longitude is None:
            longitude = resolved.longitude
        if timezone_offset is None:
            timezone_offset = resolved.timezone_offset

    return clean_place, latitude, longitude, timezone_offset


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
    place_name, latitude, longitude, timezone_offset = await _resolve_place_fields(
        place_name=payload.place_name,
        target_date=payload.birth_date,
        target_time=payload.birth_time,
        latitude=payload.latitude,
        longitude=payload.longitude,
        timezone_offset=payload.timezone_offset,
    )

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


async def _sync_profile_sessions(db: AsyncSession, profile: BirthProfile) -> None:
    """Recalculate existing Kundali sessions when a profile's birth details are edited."""
    sessions = list(
        (
            await db.scalars(
                select(KundaliSession).where(KundaliSession.birth_profile_id == profile.id)
            )
        ).all()
    )
    if not sessions:
        return

    chart = kundali_service.calculate_kundali(
        birth_date=profile.birth_date,
        birth_time=profile.birth_time,
        place_name=profile.place_name,
        latitude=profile.latitude,
        longitude=profile.longitude,
        timezone_offset=profile.timezone_offset,
        ayanamsa=profile.ayanamsa,
    )
    summary = await rectification_service.generate_kundali_summary(profile.name, chart)
    chart_payload = chart.model_dump(mode="json")
    summary_payload = summary.model_dump(mode="json")

    for sess in sessions:
        sess.status = "rectifying"
        sess.iteration += 1
        sess.current_birth_date = profile.birth_date
        sess.current_birth_time = profile.birth_time
        sess.total_shift_minutes = 0
        sess.chart_json = chart_payload
        sess.summary_json = summary_payload
        db.add(
            KundaliChatMessage(
                session_id=sess.id,
                role="assistant",
                content=(
                    f"Updated birth details for {profile.name} to "
                    f"{profile.birth_date.strftime('%d-%m-%Y')} "
                    f"{profile.birth_time.strftime('%H:%M')} in {profile.place_name} "
                    f"and recalculated your Kundali ({chart.lagna.rashi_name} Lagna, "
                    f"D9 {chart.lagna.navamsa_rashi_name})."
                ),
                chart_iteration=sess.iteration,
                time_shift_minutes=0,
                follow_up_questions_json=[
                    "Tell me about my profession based on this Kundali",
                    "What does this Kundali say about marriage?",
                    "Do the updated past events match now?",
                ],
            )
        )


async def update_birth_profile(
    db: AsyncSession,
    user_id: UUID,
    profile_id: UUID,
    payload: BirthProfileUpdate,
) -> BirthProfile:
    """Update fields on an existing birth profile, re-resolve place, and sync sessions."""
    profile = await get_birth_profile(db, user_id, profile_id)
    updates = payload.model_dump(exclude_unset=True)

    chart_fields = {
        "name",
        "birth_date",
        "birth_time",
        "place_name",
        "latitude",
        "longitude",
        "timezone_offset",
        "ayanamsa",
    }
    previous_snapshot = {field: getattr(profile, field) for field in chart_fields}

    for field, value in updates.items():
        if value is None and field != "notes":
            continue
        if isinstance(value, str):
            value = value.strip()
            if field == "ayanamsa":
                value = value.upper()
            elif field == "notes" and not value:
                value = None
        setattr(profile, field, value)

    place_changed = profile.place_name != previous_snapshot["place_name"]
    datetime_changed = (
        profile.birth_date != previous_snapshot["birth_date"]
        or profile.birth_time != previous_snapshot["birth_time"]
    )

    if place_changed or (datetime_changed and "timezone_offset" not in updates):
        lat = (
            updates["latitude"]
            if updates.get("latitude") is not None
            else (None if place_changed else profile.latitude)
        )
        lon = (
            updates["longitude"]
            if updates.get("longitude") is not None
            else (None if place_changed else profile.longitude)
        )
        tz = updates.get("timezone_offset")
        resolved_place, lat, lon, tz = await _resolve_place_fields(
            place_name=profile.place_name,
            target_date=profile.birth_date,
            target_time=profile.birth_time,
            latitude=lat,
            longitude=lon,
            timezone_offset=tz,
        )
        profile.place_name = resolved_place
        profile.latitude = lat
        profile.longitude = lon
        profile.timezone_offset = tz

    chart_changed = any(
        getattr(profile, field) != previous_snapshot[field] for field in chart_fields
    )
    if chart_changed:
        await _sync_profile_sessions(db, profile)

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
