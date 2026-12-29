from datetime import datetime, timezone
from typing import Any, Dict, Optional
from uuid import UUID, uuid4

from sqlalchemy import JSON, DateTime, Float, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class KundaliMatch(Base):
    """Saved Boy vs Girl Kundali comparison (Ashtakoota Guna Milan & analysis)."""

    __tablename__ = "kundali_matches"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    boy_profile_id: Mapped[Optional[UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("birth_profiles.id", ondelete="SET NULL"),
        nullable=True,
    )
    girl_profile_id: Mapped[Optional[UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("birth_profiles.id", ondelete="SET NULL"),
        nullable=True,
    )
    boy_name: Mapped[str] = mapped_column(String(120), nullable=False)
    girl_name: Mapped[str] = mapped_column(String(120), nullable=False)
    boy_input_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    girl_input_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    boy_chart_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    girl_chart_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    total_score: Mapped[float] = mapped_column(Float, nullable=False)
    max_score: Mapped[float] = mapped_column(Float, nullable=False, default=36.0)
    verdict: Mapped[str] = mapped_column(String(60), nullable=False)
    report_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )
