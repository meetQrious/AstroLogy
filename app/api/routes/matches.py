from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.match import (
    KundaliMatchCreate,
    KundaliMatchListItem,
    KundaliMatchResponse,
)
from app.services import kundali_match_service

router = APIRouter(prefix="/api/matches", tags=["matches"])


@router.post("", response_model=KundaliMatchResponse, status_code=status.HTTP_201_CREATED)
async def create_match(
    payload: KundaliMatchCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> KundaliMatchResponse:
    """Generate Boy & Girl Kundalis, compute Ashtakoota Guna Milan, and save the comparison."""
    return await kundali_match_service.create_match(db, current_user.id, payload)


@router.get("", response_model=List[KundaliMatchListItem])
async def list_matches(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[KundaliMatchListItem]:
    """List saved Kundali comparisons owned by the authenticated user."""
    return await kundali_match_service.list_matches(db, current_user.id)


@router.get("/{match_id}", response_model=KundaliMatchResponse)
async def get_match(
    match_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> KundaliMatchResponse:
    """Retrieve a saved Kundali comparison with both charts and full analysis."""
    return await kundali_match_service.get_match(db, current_user.id, match_id)


@router.post("/{match_id}/refresh", response_model=KundaliMatchResponse)
async def refresh_match(
    match_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> KundaliMatchResponse:
    """Recompute the Ashtakoota report and regenerate AI/built-in compatibility analysis."""
    return await kundali_match_service.refresh_match_analysis(db, current_user.id, match_id)


@router.delete("/{match_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_match(
    match_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Delete a saved Kundali comparison owned by the authenticated user."""
    await kundali_match_service.delete_match(db, current_user.id, match_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
