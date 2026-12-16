from datetime import date, datetime, time, timezone
from typing import TYPE_CHECKING, Any, Dict, List
from uuid import UUID, uuid4

from sqlalchemy import JSON, Date, DateTime, ForeignKey, Integer, String, Text, Time, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.birth_profile import BirthProfile


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class KundaliSession(Base):
    """Interactive Kundali generation and birth-time rectification session."""

    __tablename__ = "kundali_sessions"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    birth_profile_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("birth_profiles.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="rectifying")
    iteration: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    uncertainty_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    current_birth_date: Mapped[date] = mapped_column(Date, nullable=False)
    current_birth_time: Mapped[time] = mapped_column(Time, nullable=False)
    total_shift_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    chart_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    summary_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    birth_profile: Mapped["BirthProfile"] = relationship(back_populates="kundali_sessions")
    messages: Mapped[List["KundaliChatMessage"]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="KundaliChatMessage.created_at",
    )


class KundaliChatMessage(Base):
    """Single chat turn in a Kundali rectification conversation."""

    __tablename__ = "kundali_chat_messages"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    session_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("kundali_sessions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    chart_iteration: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    time_shift_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    follow_up_questions_json: Mapped[List[str]] = mapped_column(
        JSON, nullable=False, default=list
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    session: Mapped["KundaliSession"] = relationship(back_populates="messages")
