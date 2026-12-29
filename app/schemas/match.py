from datetime import date, datetime, time
from typing import List, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from app.schemas.kundali import KundaliChartData


class MatchPersonInput(BaseModel):
    """Birth details for one partner — either a saved profile_id or inline birth info."""

    profile_id: Optional[UUID] = None
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    birth_date: Optional[date] = None
    birth_time: Optional[time] = None
    place_name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    latitude: Optional[float] = Field(default=None, ge=-90.0, le=90.0)
    longitude: Optional[float] = Field(default=None, ge=-180.0, le=180.0)
    timezone_offset: Optional[float] = Field(default=None, ge=-12.0, le=14.0)
    ayanamsa: str = Field(default="LAHIRI", min_length=2, max_length=40)

    @model_validator(mode="after")
    def validate_source(self) -> "MatchPersonInput":
        if self.profile_id is None:
            missing = []
            if not self.name or not self.name.strip():
                missing.append("name")
            if self.birth_date is None:
                missing.append("birth_date")
            if self.birth_time is None:
                missing.append("birth_time")
            if not self.place_name or not self.place_name.strip():
                missing.append("place_name")
            if missing:
                missing_str = ", ".join(missing)
                raise ValueError(
                    f"Provide either profile_id or inline birth fields (missing: {missing_str})."
                )
        return self


class MatchPersonSnapshot(BaseModel):
    name: str
    birth_date: date
    birth_time: time
    place_name: str
    latitude: float
    longitude: float
    timezone_offset: float
    ayanamsa: str


class KundaliMatchCreate(BaseModel):
    boy: MatchPersonInput
    girl: MatchPersonInput
    save_profiles: bool = False


class GunaItem(BaseModel):
    key: str
    name: str
    sanskrit_name: str
    max_points: float
    obtained_points: float
    boy_value: str
    girl_value: str
    status: Literal["favorable", "moderate", "challenging"]
    description: str
    impact: str
    has_dosha: bool = False
    dosha_cancelled: bool = False
    cancellation_reason: Optional[str] = None


class ManglikPersonDetail(BaseModel):
    status: str
    is_manglik: bool
    is_cancelled: bool
    mars_house_from_lagna: int
    mars_house_from_moon: Optional[int] = None
    mars_house_from_venus: Optional[int] = None
    mars_rashi: str
    cancellations: List[str] = Field(default_factory=list)


class ManglikComparison(BaseModel):
    boy: ManglikPersonDetail
    girl: ManglikPersonDetail
    compatible: bool
    verdict: str
    summary: str


class DoshaCheck(BaseModel):
    name: str
    present: bool
    cancelled: bool
    severity: Literal["none", "low", "moderate", "high"]
    detail: str
    cancellation_reason: Optional[str] = None


class MatchAnalysis(BaseModel):
    headline: str
    verdict: str
    verdict_summary: str
    relationship_strengths: List[str] = Field(default_factory=list)
    potential_challenges: List[str] = Field(default_factory=list)
    emotional_compatibility: str
    communication_and_values: str
    family_and_longevity: str
    dasha_harmony: str
    remedies_and_guidance: List[str] = Field(default_factory=list)
    generated_by: Literal["gemini", "builtin"]
    fallback_reason: Optional[str] = None


class KundaliMatchReport(BaseModel):
    total_score: float
    max_score: float = 36.0
    percentage: float
    verdict: str
    gunas: List[GunaItem]
    manglik: ManglikComparison
    doshas: List[DoshaCheck]
    navamsa_summary: str
    boy_moon_summary: str
    girl_moon_summary: str
    analysis: MatchAnalysis


class KundaliMatchResponse(BaseModel):
    id: UUID
    boy_profile_id: Optional[UUID] = None
    girl_profile_id: Optional[UUID] = None
    boy_name: str
    girl_name: str
    boy_input: MatchPersonSnapshot
    girl_input: MatchPersonSnapshot
    boy_chart: KundaliChartData
    girl_chart: KundaliChartData
    total_score: float
    max_score: float
    verdict: str
    report: KundaliMatchReport
    created_at: datetime
    updated_at: datetime


class KundaliMatchListItem(BaseModel):
    id: UUID
    boy_name: str
    girl_name: str
    total_score: float
    max_score: float
    percentage: float
    verdict: str
    manglik_compatible: bool
    created_at: datetime
    updated_at: datetime
