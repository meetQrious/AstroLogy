from typing import List, Literal, cast
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.birth_profile import BirthProfile
from app.models.kundali_session import KundaliChatMessage, KundaliSession
from app.schemas.kundali import (
    KundaliChartData,
    KundaliMessageResponse,
    KundaliSessionResponse,
    KundaliSummary,
    PastEventFeedbackItem,
    RealMilestoneItem,
)
from app.services import birth_profile_service, kundali_service, rectification_service


def _to_response(session: KundaliSession, profile: BirthProfile) -> KundaliSessionResponse:
    chart = KundaliChartData.model_validate(session.chart_json)
    summary = KundaliSummary.model_validate(session.summary_json)
    messages = [
        KundaliMessageResponse(
            id=m.id,
            role=cast(Literal["assistant", "user", "system"], m.role),
            content=m.content,
            chart_iteration=m.chart_iteration,
            time_shift_minutes=m.time_shift_minutes,
            follow_up_questions=list(m.follow_up_questions_json or []),
            created_at=m.created_at,
        )
        for m in session.messages
    ]
    return KundaliSessionResponse(
        id=session.id,
        profile_id=profile.id,
        profile_name=profile.name,
        status=cast(Literal["draft", "rectifying", "confirmed"], session.status),
        iteration=session.iteration,
        uncertainty_minutes=session.uncertainty_minutes,
        original_birth_date=profile.birth_date,
        original_birth_time=profile.birth_time,
        current_birth_date=session.current_birth_date,
        current_birth_time=session.current_birth_time,
        total_shift_minutes=session.total_shift_minutes,
        chart=chart,
        summary=summary,
        messages=messages,
        created_at=session.created_at,
        updated_at=session.updated_at,
    )


async def _get_owned_session(
    db: AsyncSession,
    user_id: UUID,
    session_id: UUID,
) -> KundaliSession:
    session = await db.scalar(
        select(KundaliSession)
        .execution_options(populate_existing=True)
        .options(
            selectinload(KundaliSession.messages),
            selectinload(KundaliSession.birth_profile),
        )
        .where(
            KundaliSession.id == session_id,
            KundaliSession.user_id == user_id,
        )
    )
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Kundali session not found.",
        )
    return session


async def create_or_get_latest_session(
    db: AsyncSession,
    user_id: UUID,
    profile_id: UUID,
    uncertainty_minutes: int = 30,
) -> KundaliSessionResponse:
    """Create a fresh Kundali session for a birth profile and generate its initial summary."""
    profile = await birth_profile_service.get_birth_profile(db, user_id, profile_id)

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

    session = KundaliSession(
        user_id=user_id,
        birth_profile_id=profile.id,
        status="rectifying",
        iteration=1,
        uncertainty_minutes=uncertainty_minutes,
        current_birth_date=profile.birth_date,
        current_birth_time=profile.birth_time,
        total_shift_minutes=0,
        chart_json=chart.model_dump(mode="json"),
        summary_json=summary.model_dump(mode="json"),
    )
    db.add(session)
    await db.flush()

    opening = KundaliChatMessage(
        session_id=session.id,
        role="assistant",
        content=(
            f"I have prepared {profile.name}'s initial Kundali ({chart.lagna.rashi_name} Lagna, "
            f"Navamsa {chart.lagna.navamsa_rashi_name}) and summarized the key themes and "
            f"past Dasha windows.\n\n"
            f"Please review the summary: does it match your real-life past events, is it only "
            f"half right, or does something feel off? Tell me what didn't match so I can ask "
            f"rectification questions and refine the chart."
        ),
        chart_iteration=1,
        time_shift_minutes=0,
        follow_up_questions_json=[
            "Tell me about my profession based on this Kundali",
            "What does this Kundali say about marriage?",
            "The summary is not right — past events don't match",
            "It is half right — some events match, some don't",
        ],
    )
    db.add(opening)
    await db.commit()

    refreshed = await _get_owned_session(db, user_id, session.id)
    return _to_response(refreshed, refreshed.birth_profile)


async def list_profile_sessions(
    db: AsyncSession,
    user_id: UUID,
    profile_id: UUID,
) -> List[KundaliSessionResponse]:
    """List all Kundali sessions for a birth profile owned by the user."""
    profile = await birth_profile_service.get_birth_profile(db, user_id, profile_id)
    result = await db.scalars(
        select(KundaliSession)
        .execution_options(populate_existing=True)
        .options(selectinload(KundaliSession.messages))
        .where(
            KundaliSession.birth_profile_id == profile.id,
            KundaliSession.user_id == user_id,
        )
        .order_by(KundaliSession.updated_at.desc())
    )
    return [_to_response(s, profile) for s in result.all()]


async def get_session(
    db: AsyncSession,
    user_id: UUID,
    session_id: UUID,
) -> KundaliSessionResponse:
    session = await _get_owned_session(db, user_id, session_id)
    return _to_response(session, session.birth_profile)


async def _recompute_session(
    session: KundaliSession,
    shift_minutes: int,
    feedback_notes: list[str] | None = None,
) -> tuple[KundaliChartData, KundaliSummary]:
    profile = session.birth_profile
    new_date, new_time = kundali_service.apply_time_shift(
        session.current_birth_date,
        session.current_birth_time,
        shift_minutes,
    )
    new_chart = kundali_service.calculate_kundali(
        birth_date=new_date,
        birth_time=new_time,
        place_name=profile.place_name,
        latitude=profile.latitude,
        longitude=profile.longitude,
        timezone_offset=profile.timezone_offset,
        ayanamsa=profile.ayanamsa,
    )
    new_summary = await rectification_service.generate_kundali_summary(
        profile.name,
        new_chart,
        feedback_notes=feedback_notes,
    )

    session.current_birth_date = new_date
    session.current_birth_time = new_time
    session.total_shift_minutes += shift_minutes
    session.iteration += 1
    session.status = "rectifying"
    session.chart_json = new_chart.model_dump(mode="json")
    session.summary_json = new_summary.model_dump(mode="json")
    return new_chart, new_summary


async def process_chat_turn(
    db: AsyncSession,
    user_id: UUID,
    session_id: UUID,
    message_text: str,
) -> KundaliSessionResponse:
    """Append user feedback, run AI rectification, and recompute Kundali if time shifted."""
    session = await _get_owned_session(db, user_id, session_id)
    profile = session.birth_profile

    current_chart = KundaliChartData.model_validate(session.chart_json)
    current_summary = KundaliSummary.model_validate(session.summary_json)

    user_msg = KundaliChatMessage(
        session_id=session.id,
        role="user",
        content=message_text.strip(),
        chart_iteration=session.iteration,
        time_shift_minutes=0,
        follow_up_questions_json=[],
    )
    db.add(user_msg)
    await db.flush()

    history = [
        {"role": m.role, "content": m.content}
        for m in session.messages
    ] + [{"role": "user", "content": message_text.strip()}]

    tried_shifts = [m.time_shift_minutes for m in session.messages if m.time_shift_minutes != 0]

    decision = await rectification_service.analyze_rectification_turn(
        profile_name=profile.name,
        chart=current_chart,
        summary=current_summary,
        uncertainty_minutes=session.uncertainty_minutes,
        total_shift_minutes=session.total_shift_minutes,
        history=history,
        user_message=message_text.strip(),
        tried_shifts=tried_shifts,
    )

    shift = decision.proposed_time_shift_minutes
    if shift != 0:
        await _recompute_session(session, shift)

    assistant_msg = KundaliChatMessage(
        session_id=session.id,
        role="assistant",
        content=decision.assistant_reply,
        chart_iteration=session.iteration,
        time_shift_minutes=shift,
        follow_up_questions_json=decision.follow_up_questions,
    )
    db.add(assistant_msg)
    await db.commit()

    refreshed = await _get_owned_session(db, user_id, session.id)
    return _to_response(refreshed, refreshed.birth_profile)


async def apply_manual_shift(
    db: AsyncSession,
    user_id: UUID,
    session_id: UUID,
    shift_minutes: int,
    reason: str | None = None,
) -> KundaliSessionResponse:
    """Manually shift birth time by N minutes and regenerate chart + summary."""
    session = await _get_owned_session(db, user_id, session_id)
    if shift_minutes == 0:
        return _to_response(session, session.birth_profile)

    new_chart, _ = await _recompute_session(session, shift_minutes)
    note_suffix = f" ({reason.strip()})" if reason and reason.strip() else ""
    msg = KundaliChatMessage(
        session_id=session.id,
        role="assistant",
        content=(
            f"Applied manual birth-time adjustment of {shift_minutes:+d} minutes{note_suffix}. "
            f"Updated time is {new_chart.calculated_time.strftime('%H:%M')} "
            f"({new_chart.lagna.rashi_name} Lagna, Navamsa {new_chart.lagna.navamsa_rashi_name}). "
            f"Do the updated traits and past event windows match better?"
        ),
        chart_iteration=session.iteration,
        time_shift_minutes=shift_minutes,
        follow_up_questions_json=[
            "Yes, this matches much better now",
            "Still half right — let's adjust again",
        ],
    )
    db.add(msg)
    await db.commit()

    refreshed = await _get_owned_session(db, user_id, session.id)
    return _to_response(refreshed, refreshed.birth_profile)


async def confirm_session(
    db: AsyncSession,
    user_id: UUID,
    session_id: UUID,
) -> KundaliSessionResponse:
    """Mark the Kundali session confirmed and save rectified birth date/time to the profile."""
    session = await _get_owned_session(db, user_id, session_id)
    profile = session.birth_profile

    profile.birth_date = session.current_birth_date
    profile.birth_time = session.current_birth_time
    if session.total_shift_minutes != 0:
        rect_note = (
            f"Rectified by {session.total_shift_minutes:+d} min "
            f"to {session.current_birth_time.strftime('%H:%M')}."
        )
        profile.notes = f"{profile.notes}\n{rect_note}".strip() if profile.notes else rect_note

    session.status = "confirmed"
    confirm_msg = KundaliChatMessage(
        session_id=session.id,
        role="assistant",
        content=(
            f"Confirmed! Saved {profile.name}'s Kundali at "
            f"{session.current_birth_date.strftime('%d-%m-%Y')} "
            f"{session.current_birth_time.strftime('%H:%M')} "
            f"(total shift {session.total_shift_minutes:+d} min)."
        ),
        chart_iteration=session.iteration,
        time_shift_minutes=0,
        follow_up_questions_json=[],
    )
    db.add(confirm_msg)
    await db.commit()

    refreshed = await _get_owned_session(db, user_id, session.id)
    return _to_response(refreshed, refreshed.birth_profile)


async def refresh_session_summary(
    db: AsyncSession,
    user_id: UUID,
    session_id: UUID,
) -> KundaliSessionResponse:
    """Recompute chart and summary for a session's current birth date/time."""
    session = await _get_owned_session(db, user_id, session_id)
    profile = session.birth_profile
    new_chart = kundali_service.calculate_kundali(
        birth_date=session.current_birth_date,
        birth_time=session.current_birth_time,
        place_name=profile.place_name,
        latitude=profile.latitude,
        longitude=profile.longitude,
        timezone_offset=profile.timezone_offset,
        ayanamsa=profile.ayanamsa,
    )
    new_summary = await rectification_service.generate_kundali_summary(profile.name, new_chart)
    session.chart_json = new_chart.model_dump(mode="json")
    session.summary_json = new_summary.model_dump(mode="json")
    await db.commit()

    refreshed = await _get_owned_session(db, user_id, session.id)
    return _to_response(refreshed, refreshed.birth_profile)


async def verify_events_and_rectify(
    db: AsyncSession,
    user_id: UUID,
    session_id: UUID,
    events: List[PastEventFeedbackItem],
) -> KundaliSessionResponse:
    """Apply per-event verification & user notes to rectify time and regenerate past events."""
    session = await _get_owned_session(db, user_id, session_id)
    profile = session.birth_profile
    current_chart = KundaliChartData.model_validate(session.chart_json)
    tried_shifts = [m.time_shift_minutes for m in session.messages if m.time_shift_minutes != 0]

    summary_parts: List[str] = []
    feedback_notes: List[str] = []
    for ev in events:
        status_label = (
            "Correct"
            if ev.status == "correct"
            else "Half Right"
            if ev.status == "partial"
            else "Incorrect"
        )
        note_part = (
            f" — Note: {ev.user_note.strip()}"
            if ev.user_note and ev.user_note.strip()
            else ""
        )
        line = f"{ev.period}: {status_label}{note_part}"
        summary_parts.append(line)
        feedback_notes.append(line)

    user_msg = KundaliChatMessage(
        session_id=session.id,
        role="user",
        content="Past event verification:\n• " + "\n• ".join(summary_parts),
        chart_iteration=session.iteration,
        time_shift_minutes=0,
        follow_up_questions_json=[],
    )
    db.add(user_msg)
    await db.flush()

    decision = await rectification_service.analyze_past_events_feedback(
        profile_name=profile.name,
        chart=current_chart,
        uncertainty_minutes=session.uncertainty_minutes,
        total_shift_minutes=session.total_shift_minutes,
        tried_shifts=tried_shifts,
        events=events,
    )

    shift = decision.proposed_time_shift_minutes
    if shift != 0:
        await _recompute_session(session, shift, feedback_notes=feedback_notes)

    assistant_msg = KundaliChatMessage(
        session_id=session.id,
        role="assistant",
        content=decision.assistant_reply,
        chart_iteration=session.iteration,
        time_shift_minutes=shift,
        follow_up_questions_json=decision.follow_up_questions,
    )
    db.add(assistant_msg)
    await db.commit()

    refreshed = await _get_owned_session(db, user_id, session.id)
    return _to_response(refreshed, refreshed.birth_profile)


async def match_milestones_and_rectify(
    db: AsyncSession,
    user_id: UUID,
    session_id: UUID,
    milestones: List[RealMilestoneItem],
) -> KundaliSessionResponse:
    """Anchor rectification and Past Events directly onto the user's real dated milestones."""
    session = await _get_owned_session(db, user_id, session_id)
    profile = session.birth_profile
    current_chart = KundaliChartData.model_validate(session.chart_json)
    tried_shifts = [m.time_shift_minutes for m in session.messages if m.time_shift_minutes != 0]

    lines = [
        f"{m.year_or_date} ({m.topic})" + (f" — {m.note.strip()}" if m.note.strip() else "")
        for m in milestones
    ]
    user_msg = KundaliChatMessage(
        session_id=session.id,
        role="user",
        content="Real life milestones to match:\n• " + "\n• ".join(lines),
        chart_iteration=session.iteration,
        time_shift_minutes=0,
        follow_up_questions_json=[],
    )
    db.add(user_msg)
    await db.flush()

    decision, feedback_notes = rectification_service.analyze_real_milestones(
        profile_name=profile.name,
        chart=current_chart,
        total_shift_minutes=session.total_shift_minutes,
        tried_shifts=tried_shifts,
        milestones=milestones,
    )

    shift = decision.proposed_time_shift_minutes
    if shift != 0:
        await _recompute_session(session, shift, feedback_notes=feedback_notes)
    else:
        summary = await rectification_service.generate_kundali_summary(
            profile.name,
            current_chart,
            feedback_notes=feedback_notes,
        )
        session.summary_json = summary.model_dump(mode="json")

    assistant_msg = KundaliChatMessage(
        session_id=session.id,
        role="assistant",
        content=decision.assistant_reply,
        chart_iteration=session.iteration,
        time_shift_minutes=shift,
        follow_up_questions_json=decision.follow_up_questions,
    )
    db.add(assistant_msg)
    await db.commit()

    refreshed = await _get_owned_session(db, user_id, session.id)
    return _to_response(refreshed, refreshed.birth_profile)
