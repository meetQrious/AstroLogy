from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.kundali import (
    KundaliChatRequest,
    KundaliMatchMilestonesRequest,
    KundaliSessionCreate,
    KundaliSessionResponse,
    KundaliShiftRequest,
    KundaliVerifyEventsRequest,
)
from app.services import kundali_session_service

router = APIRouter(prefix="/api/kundali", tags=["kundali"])


@router.post(
    "/sessions",
    response_model=KundaliSessionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_session(
    payload: KundaliSessionCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> KundaliSessionResponse:
    """Generate an initial Kundali chart, summary, and rectification session."""
    return await kundali_session_service.create_or_get_latest_session(
        db,
        current_user.id,
        payload.profile_id,
        uncertainty_minutes=payload.uncertainty_minutes,
    )


@router.get("/profiles/{profile_id}/sessions", response_model=List[KundaliSessionResponse])
async def list_sessions_for_profile(
    profile_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[KundaliSessionResponse]:
    """List Kundali sessions belonging to a birth profile."""
    return await kundali_session_service.list_profile_sessions(db, current_user.id, profile_id)


@router.get("/sessions/{session_id}", response_model=KundaliSessionResponse)
async def get_session(
    session_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> KundaliSessionResponse:
    """Retrieve a Kundali session with chart, summary, and chat history."""
    return await kundali_session_service.get_session(db, current_user.id, session_id)


@router.post("/sessions/{session_id}/chat", response_model=KundaliSessionResponse)
async def chat_rectification(
    session_id: UUID,
    payload: KundaliChatRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> KundaliSessionResponse:
    """Submit user feedback on the Kundali summary and get AI questions / chart updates."""
    return await kundali_session_service.process_chat_turn(
        db,
        current_user.id,
        session_id,
        payload.message,
    )


@router.post("/sessions/{session_id}/shift", response_model=KundaliSessionResponse)
async def shift_session_time(
    session_id: UUID,
    payload: KundaliShiftRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> KundaliSessionResponse:
    """Manually shift birth time and recompute the Kundali chart and summary."""
    return await kundali_session_service.apply_manual_shift(
        db,
        current_user.id,
        session_id,
        shift_minutes=payload.shift_minutes,
        reason=payload.reason,
    )


@router.post("/sessions/{session_id}/confirm", response_model=KundaliSessionResponse)
async def confirm_session(
    session_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> KundaliSessionResponse:
    """Confirm satisfaction with the rectified Kundali and persist the adjusted time."""
    return await kundali_session_service.confirm_session(db, current_user.id, session_id)


@router.post("/sessions/{session_id}/refresh", response_model=KundaliSessionResponse)
async def refresh_session(
    session_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> KundaliSessionResponse:
    """Recompute chart and summary for an existing session."""
    return await kundali_session_service.refresh_session_summary(db, current_user.id, session_id)


@router.post("/sessions/{session_id}/verify-events", response_model=KundaliSessionResponse)
async def verify_past_events(
    session_id: UUID,
    payload: KundaliVerifyEventsRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> KundaliSessionResponse:
    """Verify individual past events with user notes, rectify time, and regenerate events."""
    return await kundali_session_service.verify_events_and_rectify(
        db,
        current_user.id,
        session_id,
        payload.events,
    )


@router.post(
    "/sessions/{session_id}/match-milestones",
    response_model=KundaliSessionResponse,
)
async def match_real_milestones(
    session_id: UUID,
    payload: KundaliMatchMilestonesRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> KundaliSessionResponse:
    """Match user's real dated milestones against Dasha, Pratyantardasha, D9, and Gochar."""
    return await kundali_session_service.match_milestones_and_rectify(
        db,
        current_user.id,
        session_id,
        payload.milestones,
    )
