from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.birth_profile import (
    BirthProfileCreate,
    BirthProfileResponse,
    BirthProfileUpdate,
)
from app.services import birth_profile_service

router = APIRouter(prefix="/api/profiles", tags=["birth-profiles"])


@router.get("", response_model=List[BirthProfileResponse])
async def list_profiles(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[BirthProfileResponse]:
    """List all birth profiles belonging to the authenticated user."""
    return await birth_profile_service.list_birth_profiles(db, current_user.id)


@router.post("", response_model=BirthProfileResponse, status_code=status.HTTP_201_CREATED)
async def create_profile(
    payload: BirthProfileCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> BirthProfileResponse:
    """Create a new natal birth profile for the authenticated user."""
    return await birth_profile_service.create_birth_profile(db, current_user.id, payload)


@router.get("/{profile_id}", response_model=BirthProfileResponse)
async def get_profile(
    profile_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> BirthProfileResponse:
    """Get a single birth profile owned by the authenticated user."""
    return await birth_profile_service.get_birth_profile(db, current_user.id, profile_id)


@router.patch("/{profile_id}", response_model=BirthProfileResponse)
async def update_profile(
    profile_id: UUID,
    payload: BirthProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> BirthProfileResponse:
    """Update an existing birth profile owned by the authenticated user."""
    return await birth_profile_service.update_birth_profile(
        db, current_user.id, profile_id, payload
    )


@router.delete("/{profile_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_profile(
    profile_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Delete a birth profile owned by the authenticated user."""
    await birth_profile_service.delete_birth_profile(db, current_user.id, profile_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
