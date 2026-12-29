from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.db.session import get_db
from app.models.user import User
from app.schemas.horoscope import (
    CacheBackendStatus,
    HoroscopeOverviewResponse,
    HoroscopePeriod,
    HoroscopePrewarmResponse,
    HoroscopeResponse,
    HoroscopeStatsResponse,
)
from app.services import horoscope_service
from app.services.horoscope_cache_backend import shared_cache
from app.services.horoscope_rate_limit import horoscope_rate_limiter
from app.services.horoscope_warmer import horoscope_prewarmer

router = APIRouter(prefix="/api/horoscope", tags=["horoscope"])


async def _enforce_rate_limit(user_id: UUID) -> None:
    try:
        await horoscope_rate_limiter.check(str(user_id))
    except HTTPException:
        horoscope_service.record_rate_limited()
        raise


@router.get("/stats", response_model=HoroscopeStatsResponse)
async def get_horoscope_stats(
    _current_user: User = Depends(get_current_user),
) -> HoroscopeStatsResponse:
    """Return cache hit rate, AI/fallback counters, rate-limit count, and prewarm status."""
    snapshot = horoscope_service.get_metrics_snapshot()
    return HoroscopeStatsResponse(
        memory_hits=int(snapshot["memory_hits"]),
        redis_hits=int(snapshot["redis_hits"]),
        db_hits=int(snapshot["db_hits"]),
        cache_misses=int(snapshot["cache_misses"]),
        cache_hit_rate_pct=float(snapshot["cache_hit_rate_pct"]),
        gemini_generations=int(snapshot["gemini_generations"]),
        builtin_generations=int(snapshot["builtin_generations"]),
        fallback_count=int(snapshot["fallback_count"]),
        rate_limited_count=int(snapshot["rate_limited_count"]),
        memory_cache_size=int(snapshot["memory_cache_size"]),
        rate_limit_per_minute=get_settings().horoscope_rate_limit_per_minute,
        cache_backend=CacheBackendStatus.model_validate(shared_cache.status()),
        prewarm=horoscope_prewarmer.status(),
    )


@router.post("/prewarm", response_model=HoroscopePrewarmResponse)
async def trigger_horoscope_prewarm(
    current_user: User = Depends(get_current_user),
) -> HoroscopePrewarmResponse:
    """Trigger a gentle non-blocking background prewarm of uncached signs."""
    await _enforce_rate_limit(current_user.id)
    result = horoscope_prewarmer.trigger_background_run()
    messages = {
        "started": "Background pre-warming started for uncached horoscope signs.",
        "already_running": "Pre-warming is already running in the background.",
        "disabled": "Horoscope pre-warming is disabled by configuration.",
    }
    return HoroscopePrewarmResponse(
        status=result,  # type: ignore[arg-type]
        message=messages[result],
    )


@router.get("/overview", response_model=HoroscopeOverviewResponse)
async def get_horoscope_overview(
    period: HoroscopePeriod = Query(default="daily"),
    date_offset: int = Query(default=0, ge=-1, le=1),
    ayanamsa: str = Query(default="LAHIRI", min_length=2, max_length=24),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> HoroscopeOverviewResponse:
    """Return fast overview cards for all 12 zodiac signs (single DB query, zero AI fan-out)."""
    await _enforce_rate_limit(current_user.id)
    return await horoscope_service.get_all_signs_overview(
        db=db,
        period_type=period,
        date_offset=date_offset,
        ayanamsa=ayanamsa,
    )


@router.get("/{period}", response_model=HoroscopeResponse)
async def get_horoscope_for_sign(
    period: HoroscopePeriod,
    sign: Optional[int] = Query(default=None, ge=0, le=11),
    profile_id: Optional[UUID] = Query(default=None),
    date_offset: int = Query(default=0, ge=-1, le=1),
    ayanamsa: str = Query(default="LAHIRI", min_length=2, max_length=24),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> HoroscopeResponse:
    """Return cached or freshly generated horoscope for one zodiac sign or saved profile."""
    await _enforce_rate_limit(current_user.id)
    if profile_id is not None:
        rashi_index = await horoscope_service.resolve_profile_moon_sign(
            db, current_user.id, profile_id
        )
    elif sign is not None:
        rashi_index = sign
    else:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Provide either 'sign' (0..11) or 'profile_id'.",
        )

    return await horoscope_service.get_horoscope(
        db=db,
        rashi_index=rashi_index,
        period_type=period,
        date_offset=date_offset,
        ayanamsa=ayanamsa,
    )
