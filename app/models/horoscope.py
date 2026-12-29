from datetime import datetime, timezone
from typing import Any, Dict
from uuid import UUID, uuid4

from sqlalchemy import JSON, DateTime, Integer, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class HoroscopeCache(Base):
    """Shared cache of generated horoscopes keyed by sign, period type, period key & ayanamsa."""

    __tablename__ = "horoscope_cache"
    __table_args__ = (
        UniqueConstraint(
            "rashi_index",
            "period_type",
            "period_key",
            "ayanamsa",
            name="uq_horoscope_sign_period_ayanamsa",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    rashi_index: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    period_type: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    period_key: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    ayanamsa: Mapped[str] = mapped_column(String(24), nullable=False, default="LAHIRI")
    transits_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    prediction_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    generated_by: Mapped[str] = mapped_column(String(16), nullable=False, default="builtin")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )
