from datetime import date
from typing import List, Literal, Optional

from pydantic import BaseModel, Field

CalendarSystem = Literal["amanta", "purnimanta"]
FestivalCategory = Literal["festival", "vrat", "holiday", "lunar"]
ChoghadiyaQuality = Literal["good", "neutral", "avoid"]
MuhuratCategory = Literal[
    "marriage",
    "griha_pravesh",
    "vehicle",
    "business",
    "naming",
]


class PanchangLimb(BaseModel):
    """One core limb (Tithi, Nakshatra, Yoga, or Karana) with exact transition time."""

    number: int
    name: str
    paksha: Optional[str] = None
    ends_at: str
    ends_at_iso: str
    next_name: Optional[str] = None


class TimeWindow(BaseModel):
    name: str
    quality: Literal["auspicious", "inauspicious"]
    start: str
    end: str
    start_iso: str
    end_iso: str
    note: Optional[str] = None


class ChoghadiyaSlot(BaseModel):
    index: int = Field(ge=1, le=8)
    period: Literal["day", "night"]
    name: str
    quality: ChoghadiyaQuality
    ruler: str
    start: str
    end: str
    start_iso: str
    end_iso: str


class HinduDateInfo(BaseModel):
    calendar_system: CalendarSystem
    lunar_month: str
    lunar_month_index: int = Field(ge=0, le=11)
    paksha: Literal["Shukla Paksha", "Krishna Paksha"]
    tithi_number: int = Field(ge=1, le=30)
    tithi_name: str
    vikram_samvat: int
    shaka_samvat: int
    adhika_masa: bool = False
    moon_rashi: str
    sun_rashi: str


class FestivalItem(BaseModel):
    date: date
    weekday: str
    name: str
    category: FestivalCategory
    description: str
    tithi_label: Optional[str] = None


class DailyPanchangResponse(BaseModel):
    date: date
    weekday: str
    place_name: str
    latitude: float
    longitude: float
    timezone_offset: float
    ayanamsa: str
    calendar_system: CalendarSystem
    cached: bool = False

    sunrise: str
    sunset: str
    next_sunrise: str
    moonrise: Optional[str] = None
    moonset: Optional[str] = None
    day_duration: str

    hindu_date: HinduDateInfo
    tithi: PanchangLimb
    nakshatra: PanchangLimb
    yoga: PanchangLimb
    karana: PanchangLimb
    second_karana: Optional[PanchangLimb] = None

    abhijit_muhurat: TimeWindow
    rahu_kaal: TimeWindow
    yamaganda: TimeWindow
    gulika_kaal: TimeWindow

    day_choghadiya: List[ChoghadiyaSlot]
    night_choghadiya: List[ChoghadiyaSlot]
    festivals: List[FestivalItem] = Field(default_factory=list)


class CalendarDayCell(BaseModel):
    date: date
    day: int
    weekday: str
    lunar_month: str
    paksha: Literal["Shukla", "Krishna"]
    tithi_number: int
    tithi_short: str
    tithi_full: str
    nakshatra_name: str
    is_purnima: bool = False
    is_amavasya: bool = False
    is_ekadashi: bool = False
    festivals: List[FestivalItem] = Field(default_factory=list)


class HinduCalendarResponse(BaseModel):
    year: int
    month: int
    month_label: str
    place_name: str
    calendar_system: CalendarSystem
    vikram_samvat: int
    shaka_samvat: int
    lunar_months_covered: List[str]
    days: List[CalendarDayCell]
    cached: bool = False


class FestivalsListResponse(BaseModel):
    year: int
    month: Optional[int] = None
    place_name: str
    calendar_system: CalendarSystem
    festivals: List[FestivalItem]
    cached: bool = False


class AuspiciousDateItem(BaseModel):
    date: date
    weekday: str
    tithi_name: str
    paksha: str
    nakshatra_name: str
    window_start: str
    window_end: str
    quality_score: int = Field(ge=60, le=100)
    reason: str


class AuspiciousDatesResponse(BaseModel):
    category: MuhuratCategory
    category_label: str
    year: int
    month: int
    month_label: str
    place_name: str
    calendar_system: CalendarSystem
    dates: List[AuspiciousDateItem]
    cached: bool = False
