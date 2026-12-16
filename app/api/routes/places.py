from datetime import date, time
from typing import List, Optional

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_current_user
from app.models.user import User
from app.schemas.kundali import PlaceCandidate
from app.services import place_service

router = APIRouter(prefix="/api/places", tags=["places"])


@router.get("/search", response_model=List[PlaceCandidate])
async def search_places(
    q: str = Query(..., min_length=2, max_length=120),
    birth_date: Optional[date] = Query(default=None),
    birth_time: Optional[time] = Query(default=None),
    _current_user: User = Depends(get_current_user),
) -> List[PlaceCandidate]:
    """Search birth places and resolve coordinates and UTC offset."""
    return await place_service.search_places(q, target_date=birth_date, target_time=birth_time)
