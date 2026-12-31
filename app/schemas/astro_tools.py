from datetime import date
from typing import List, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

# ── Feature 1: Personal Transit & Sade Sati Tracker ─────────────────────────

PhaseKind = Literal["rising", "peak", "setting", "dhaiya_4", "dhaiya_8"]
PhaseStatus = Literal["past", "active", "upcoming"]


class SaturnPhaseItem(BaseModel):
    kind: PhaseKind
    label: str
    saturn_sign: str
    house_from_moon: int = Field(ge=1, le=12)
    start_date: date
    end_date: date
    duration_months: int
    status: PhaseStatus
    guidance: str


class SadeSatiCycle(BaseModel):
    cycle_number: int
    start_date: date
    end_date: date
    status: PhaseStatus
    phases: List[SaturnPhaseItem]


class PersonalTransitItem(BaseModel):
    planet: str
    current_sign: str
    house_from_lagna: int = Field(ge=1, le=12)
    house_from_moon: int = Field(ge=1, le=12)
    retrograde: bool = False
    dignity: Optional[str] = None
    mood: Literal["supportive", "neutral", "caution"]
    note: str


class SadeSatiReportResponse(BaseModel):
    profile_id: UUID
    profile_name: str
    birth_date: date
    moon_rashi: str
    lagna_rashi: str
    ayanamsa: str
    as_of_date: date
    cached: bool = False

    current_status: Literal["none", "sade_sati", "dhaiya"]
    current_label: str
    current_summary: str
    current_phase: Optional[SaturnPhaseItem] = None

    saturn_current_sign: str
    saturn_retrograde: bool
    jupiter_current_sign: str
    double_transit_houses_from_lagna: List[int] = Field(default_factory=list)

    cycles: List[SadeSatiCycle]
    dhaiya_periods: List[SaturnPhaseItem]
    personal_transits: List[PersonalTransitItem]


# ── Feature 2: Dosha & Yoga Scanner ─────────────────────────────────────────


class DoshaItem(BaseModel):
    key: str
    name: str
    present: bool
    cancelled: bool = False
    severity: Literal["none", "low", "moderate", "high"]
    subtype: Optional[str] = None
    houses_involved: List[int] = Field(default_factory=list)
    planets_involved: List[str] = Field(default_factory=list)
    meaning: str
    cancellation_reason: Optional[str] = None
    remedies: List[str] = Field(default_factory=list)


class YogaItem(BaseModel):
    key: str
    name: str
    category: Literal["wealth", "career", "wisdom", "power", "resilience"]
    strength: Literal["strong", "moderate"]
    houses_involved: List[int] = Field(default_factory=list)
    planets_involved: List[str] = Field(default_factory=list)
    meaning: str


class DoshaYogaScanResponse(BaseModel):
    profile_id: UUID
    profile_name: str
    lagna_rashi: str
    moon_rashi: str
    ayanamsa: str
    active_yogas_count: int
    active_doshas_count: int
    cancelled_doshas_count: int
    highlights: List[str] = Field(default_factory=list)
    doshas: List[DoshaItem]
    yogas: List[YogaItem]


# ── Feature 3: Numerology Calculator (Moolank / Bhagyank / Lo Shu / Name) ──

GenderOption = Literal["male", "female"]


class NumerologyRequest(BaseModel):
    profile_id: Optional[UUID] = None
    birth_date: Optional[date] = None
    full_name: Optional[str] = Field(default=None, max_length=120)
    gender: Optional[GenderOption] = None
    include_kua: bool = True
    check_names: List[str] = Field(default_factory=list, max_length=12)

    @model_validator(mode="after")
    def validate_source(self) -> "NumerologyRequest":
        if self.profile_id is None and self.birth_date is None:
            raise ValueError("Provide either 'profile_id' or 'birth_date'.")
        return self


class CoreNumberDetail(BaseModel):
    number: int = Field(ge=1, le=9)
    compound: Optional[int] = None
    planet: str
    title: str
    element: str
    summary: str
    strengths: List[str]
    lucky_colors: List[str]
    lucky_days: List[str]
    friendly_numbers: List[int]
    avoid_numbers: List[int]


class LoShuCell(BaseModel):
    number: int = Field(ge=1, le=9)
    row: int = Field(ge=0, le=2)
    col: int = Field(ge=0, le=2)
    count: int = Field(ge=0)
    display: str
    status: Literal["missing", "single", "repeated"]
    planet: str
    element: str


class LoShuPlane(BaseModel):
    key: str
    name: str
    kind: Literal["horizontal", "vertical", "diagonal"]
    numbers: List[int]
    present_numbers: List[int]
    status: Literal["complete", "partial", "empty"]
    percentage: int = Field(ge=0, le=100)
    meaning: str


class NumberInsight(BaseModel):
    number: int = Field(ge=1, le=9)
    count: int
    planet: str
    meaning: str
    remedy: Optional[str] = None


class NameNumerologyResult(BaseModel):
    name: str
    rank: int
    chaldean_compound: int
    chaldean_single: int = Field(ge=1, le=9)
    chaldean_planet: str
    pythagorean_compound: int
    pythagorean_single: int = Field(ge=1, le=9)
    harmony_score: int = Field(ge=0, le=100)
    compatibility_label: Literal["Excellent", "Good", "Balanced", "Needs Care"]
    summary: str
    is_best_pick: bool = False


class NumerologyResponse(BaseModel):
    subject_name: str
    birth_date: date
    gender: Optional[GenderOption] = None
    personal_year_for: int

    moolank: CoreNumberDetail
    bhagyank: CoreNumberDetail
    personal_year: CoreNumberDetail
    kua_number: Optional[int] = None
    kua_planet: Optional[str] = None

    driver_conductor_relation: Literal["Friendly", "Balanced", "Challenging"]
    driver_conductor_score: int = Field(ge=0, le=100)
    driver_conductor_summary: str

    lo_shu_cells: List[LoShuCell]
    lo_shu_planes: List[LoShuPlane]
    missing_numbers: List[NumberInsight]
    repeated_numbers: List[NumberInsight]

    primary_name_result: Optional[NameNumerologyResult] = None
    name_checks: List[NameNumerologyResult] = Field(default_factory=list)
