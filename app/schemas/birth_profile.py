from datetime import date, datetime, time
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field


class BirthProfileCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    birth_date: date
    birth_time: time
    place_name: str = Field(min_length=1, max_length=255)
    latitude: Optional[float] = Field(default=None, ge=-90.0, le=90.0)
    longitude: Optional[float] = Field(default=None, ge=-180.0, le=180.0)
    timezone_offset: Optional[float] = Field(default=None, ge=-12.0, le=14.0)
    ayanamsa: str = Field(default="LAHIRI", min_length=1, max_length=40)
    notes: Optional[str] = Field(default=None, max_length=2000)


class BirthProfileUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    birth_date: Optional[date] = None
    birth_time: Optional[time] = None
    place_name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    latitude: Optional[float] = Field(default=None, ge=-90.0, le=90.0)
    longitude: Optional[float] = Field(default=None, ge=-180.0, le=180.0)
    timezone_offset: Optional[float] = Field(default=None, ge=-12.0, le=14.0)
    ayanamsa: Optional[str] = Field(default=None, min_length=1, max_length=40)
    notes: Optional[str] = Field(default=None, max_length=2000)


class BirthProfileResponse(BaseModel):
    id: UUID
    user_id: UUID
    name: str
    birth_date: date
    birth_time: time
    place_name: str
    latitude: float
    longitude: float
    timezone_offset: float
    ayanamsa: str
    notes: Optional[str]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
