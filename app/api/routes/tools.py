from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.astro_tools import (
    DoshaYogaScanResponse,
    NumerologyRequest,
    NumerologyResponse,
    SadeSatiReportResponse,
)
from app.services import astro_tools_service
from app.services.horoscope_rate_limit import horoscope_rate_limiter

router = APIRouter(prefix="/api/tools", tags=["tools"])


@router.get("/sade-sati/{profile_id}", response_model=SadeSatiReportResponse)
async def get_sade_sati_report(
    profile_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SadeSatiReportResponse:
    """Return Sade Sati/Dhaiya status, 90-year timeline, and live personal transits."""
    await horoscope_rate_limiter.check(f"tools:{current_user.id}")
    return await astro_tools_service.get_sade_sati_report(db, current_user.id, profile_id)


@router.get("/dosha-yoga/{profile_id}", response_model=DoshaYogaScanResponse)
async def get_dosha_yoga_scan(
    profile_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DoshaYogaScanResponse:
    """Scan a saved profile's Vedic birth chart for key Doshas and auspicious Yogas."""
    await horoscope_rate_limiter.check(f"tools:{current_user.id}")
    return await astro_tools_service.get_dosha_yoga_scan(db, current_user.id, profile_id)


@router.post("/numerology", response_model=NumerologyResponse)
async def calculate_numerology(
    payload: NumerologyRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> NumerologyResponse:
    """Calculate Moolank, Bhagyank, Personal Year, Kua, Lo Shu Grid, and Name Check."""
    await horoscope_rate_limiter.check(f"tools:{current_user.id}")
    return await astro_tools_service.get_numerology_report(db, current_user.id, payload)
