from datetime import date
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_current_user
from app.models.user import User
from app.schemas.panchang import (
    AuspiciousDatesResponse,
    CalendarSystem,
    DailyPanchangResponse,
    FestivalCategory,
    FestivalsListResponse,
    HinduCalendarResponse,
    MuhuratCategory,
)
from app.services import panchang_service
from app.services.horoscope_rate_limit import horoscope_rate_limiter

router = APIRouter(prefix="/api/panchang", tags=["panchang"])

# Default location: Ahmedabad, Gujarat, India
_DEFAULT_PLACE = "Ahmedabad, Gujarat, India"
_DEFAULT_LAT = 23.0225
_DEFAULT_LON = 72.5714
_DEFAULT_TZ = 5.5


def _resolve_location(
    place_name: Optional[str],
    lat: Optional[float],
    lon: Optional[float],
    tz: Optional[float],
) -> tuple[str, float, float, float]:
    resolved_lat = lat if lat is not None else _DEFAULT_LAT
    resolved_lon = lon if lon is not None else _DEFAULT_LON
    resolved_tz = tz if tz is not None else _DEFAULT_TZ
    resolved_name = place_name.strip() if place_name and place_name.strip() else _DEFAULT_PLACE
    return resolved_name, resolved_lat, resolved_lon, resolved_tz


@router.get("/daily", response_model=DailyPanchangResponse)
async def get_daily_panchang(
    target_date: Optional[date] = Query(default=None, alias="date"),
    place_name: Optional[str] = Query(default=None, max_length=255),
    lat: Optional[float] = Query(default=None, ge=-90.0, le=90.0),
    lon: Optional[float] = Query(default=None, ge=-180.0, le=180.0),
    tz: Optional[float] = Query(default=None, ge=-12.0, le=14.0),
    system: CalendarSystem = Query(default="amanta"),
    ayanamsa: str = Query(default="LAHIRI", min_length=2, max_length=24),
    current_user: User = Depends(get_current_user),
) -> DailyPanchangResponse:
    """Return full Daily Panchang including Tithi, Nakshatra, Yoga, Karana & Choghadiya."""
    user_id: UUID = current_user.id
    await horoscope_rate_limiter.check(f"panchang:{user_id}")
    name, r_lat, r_lon, r_tz = _resolve_location(place_name, lat, lon, tz)
    return await panchang_service.get_daily_panchang(
        target_date=target_date or date.today(),
        place_name=name,
        lat=r_lat,
        lon=r_lon,
        tz=r_tz,
        ayanamsa=ayanamsa,
        calendar_system=system,
    )


@router.get("/calendar", response_model=HinduCalendarResponse)
async def get_hindu_calendar(
    year: int = Query(default_factory=lambda: date.today().year, ge=1950, le=2100),
    month: int = Query(default_factory=lambda: date.today().month, ge=1, le=12),
    place_name: Optional[str] = Query(default=None, max_length=255),
    lat: Optional[float] = Query(default=None, ge=-90.0, le=90.0),
    lon: Optional[float] = Query(default=None, ge=-180.0, le=180.0),
    tz: Optional[float] = Query(default=None, ge=-12.0, le=14.0),
    system: CalendarSystem = Query(default="amanta"),
    ayanamsa: str = Query(default="LAHIRI", min_length=2, max_length=24),
    current_user: User = Depends(get_current_user),
) -> HinduCalendarResponse:
    """Return a monthly Hindu Calendar grid with Tithis, Purnima/Amavasya, and Festivals."""
    await horoscope_rate_limiter.check(f"panchang:{current_user.id}")
    name, r_lat, r_lon, r_tz = _resolve_location(place_name, lat, lon, tz)
    return await panchang_service.get_hindu_calendar(
        year=year,
        month=month,
        place_name=name,
        lat=r_lat,
        lon=r_lon,
        tz=r_tz,
        ayanamsa=ayanamsa,
        calendar_system=system,
    )


@router.get("/festivals", response_model=FestivalsListResponse)
async def get_festivals(
    year: int = Query(default_factory=lambda: date.today().year, ge=1950, le=2100),
    month: Optional[int] = Query(default=None, ge=1, le=12),
    category: Optional[FestivalCategory] = Query(default=None),
    place_name: Optional[str] = Query(default=None, max_length=255),
    lat: Optional[float] = Query(default=None, ge=-90.0, le=90.0),
    lon: Optional[float] = Query(default=None, ge=-180.0, le=180.0),
    tz: Optional[float] = Query(default=None, ge=-12.0, le=14.0),
    system: CalendarSystem = Query(default="amanta"),
    ayanamsa: str = Query(default="LAHIRI", min_length=2, max_length=24),
    current_user: User = Depends(get_current_user),
) -> FestivalsListResponse:
    """Return filterable Festivals, Vrats, and Holidays for a year or month."""
    await horoscope_rate_limiter.check(f"panchang:{current_user.id}")
    name, r_lat, r_lon, r_tz = _resolve_location(place_name, lat, lon, tz)
    return await panchang_service.get_festivals(
        year=year,
        month=month,
        category=category,
        place_name=name,
        lat=r_lat,
        lon=r_lon,
        tz=r_tz,
        ayanamsa=ayanamsa,
        calendar_system=system,
    )


@router.get("/auspicious", response_model=AuspiciousDatesResponse)
async def get_auspicious_dates(
    category: MuhuratCategory = Query(default="marriage"),
    year: int = Query(default_factory=lambda: date.today().year, ge=1950, le=2100),
    month: int = Query(default_factory=lambda: date.today().month, ge=1, le=12),
    place_name: Optional[str] = Query(default=None, max_length=255),
    lat: Optional[float] = Query(default=None, ge=-90.0, le=90.0),
    lon: Optional[float] = Query(default=None, ge=-180.0, le=180.0),
    tz: Optional[float] = Query(default=None, ge=-12.0, le=14.0),
    system: CalendarSystem = Query(default="amanta"),
    ayanamsa: str = Query(default="LAHIRI", min_length=2, max_length=24),
    current_user: User = Depends(get_current_user),
) -> AuspiciousDatesResponse:
    """Return favorable Shubh Muhurat dates and Rahu-Kaal-safe timing windows for a month."""
    await horoscope_rate_limiter.check(f"panchang:{current_user.id}")
    name, r_lat, r_lon, r_tz = _resolve_location(place_name, lat, lon, tz)
    return await panchang_service.get_auspicious_dates(
        category=category,
        year=year,
        month=month,
        place_name=name,
        lat=r_lat,
        lon=r_lon,
        tz=r_tz,
        ayanamsa=ayanamsa,
        calendar_system=system,
    )
