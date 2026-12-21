from datetime import date, datetime, time
from typing import List, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class PlaceCandidate(BaseModel):
    place_name: str
    latitude: float
    longitude: float
    timezone_name: str
    timezone_offset: float


class PlanetPosition(BaseModel):
    name: str
    sanskrit_name: str
    longitude: float
    rashi_index: int
    rashi_name: str
    degree_in_sign: float
    degree_formatted: str
    house: int
    nakshatra: str
    pada: int
    retrograde: bool
    navamsa_rashi_index: int
    navamsa_rashi_name: str


class HouseInfo(BaseModel):
    house_number: int
    rashi_index: int
    rashi_name: str
    planets: List[str]


class AntardashaPeriod(BaseModel):
    lord: str
    start_date: date
    end_date: date
    is_current: bool


class MahadashaPeriod(BaseModel):
    lord: str
    years: float
    start_date: date
    end_date: date
    is_current: bool
    antardashas: List[AntardashaPeriod] = Field(default_factory=list)


class LagnaTransition(BaseModel):
    shift_minutes: int
    time_str: str
    rashi_name: str
    navamsa_rashi_name: str


class KundaliChartData(BaseModel):
    ayanamsa: str
    ayanamsa_degrees: float
    calculated_date: date
    calculated_time: time
    place_name: str
    latitude: float
    longitude: float
    timezone_offset: float
    lagna: PlanetPosition
    planets: List[PlanetPosition]
    houses: List[HouseInfo]
    navamsa_houses: List[HouseInfo]
    mahadashas: List[MahadashaPeriod]
    nearby_transitions: List[LagnaTransition] = Field(default_factory=list)


class KundaliSummary(BaseModel):
    headline: str
    core_personality: str
    strengths_and_themes: List[str]
    testable_past_events: List[str]
    rectification_note: str
    generated_by: Literal["gemini", "builtin"]
    fallback_reason: Optional[str] = None


class KundaliSessionCreate(BaseModel):
    profile_id: UUID
    uncertainty_minutes: int = Field(default=30, ge=0, le=360)


class KundaliChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


class KundaliShiftRequest(BaseModel):
    shift_minutes: int = Field(ge=-360, le=360)
    reason: Optional[str] = Field(default=None, max_length=500)


class PastEventFeedbackItem(BaseModel):
    period: str = Field(min_length=1, max_length=120)
    title: str = Field(default="", max_length=200)
    predicted_text: str = Field(default="", max_length=1000)
    status: Literal["correct", "partial", "incorrect"]
    user_note: Optional[str] = Field(default=None, max_length=500)


class KundaliVerifyEventsRequest(BaseModel):
    events: List[PastEventFeedbackItem] = Field(min_length=1, max_length=8)


MilestoneTopic = Literal[
    "marriage",
    "profession",
    "education",
    "relocation",
    "finance",
    "health",
    "general",
]


class RealMilestoneItem(BaseModel):
    year_or_date: str = Field(min_length=4, max_length=20)
    topic: MilestoneTopic = "general"
    note: str = Field(default="", max_length=300)


class KundaliMatchMilestonesRequest(BaseModel):
    milestones: List[RealMilestoneItem] = Field(min_length=1, max_length=8)


class KundaliMessageResponse(BaseModel):
    id: UUID
    role: Literal["assistant", "user", "system"]
    content: str
    chart_iteration: int
    time_shift_minutes: int
    follow_up_questions: List[str] = Field(default_factory=list)
    created_at: datetime


class KundaliSessionResponse(BaseModel):
    id: UUID
    profile_id: UUID
    profile_name: str
    status: Literal["draft", "rectifying", "confirmed"]
    iteration: int
    uncertainty_minutes: int
    original_birth_date: date
    original_birth_time: time
    current_birth_date: date
    current_birth_time: time
    total_shift_minutes: int
    chart: KundaliChartData
    summary: KundaliSummary
    messages: List[KundaliMessageResponse]
    created_at: datetime
    updated_at: datetime
