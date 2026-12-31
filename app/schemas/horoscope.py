from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field

HoroscopePeriod = Literal["daily", "weekly", "monthly", "yearly"]


class CategoryForecast(BaseModel):
    score: int = Field(ge=0, le=100)
    label: str
    summary: str


class LuckyDetails(BaseModel):
    number: int = Field(ge=1, le=9)
    color_name: str
    color_hex: str
    secondary_color: str
    auspicious_time: str
    ruling_planet: str
    mood: str


class TransitSummary(BaseModel):
    planet: str
    sign_name: str
    house_from_sign: int = Field(ge=1, le=12)
    retrograde: bool = False


class HoroscopePrediction(BaseModel):
    headline: str
    overview: str
    overall_score: int = Field(ge=0, le=100)
    love: CategoryForecast
    career: CategoryForecast
    health: CategoryForecast
    finance: CategoryForecast
    lucky: LuckyDetails
    remedy: str
    tip_of_period: str
    special_flags: List[str] = Field(default_factory=list)
    basis_notes: List[str] = Field(default_factory=list)
    generated_by: Literal["gemini", "builtin"]
    fallback_reason: Optional[str] = None


class HoroscopeResponse(BaseModel):
    rashi_index: int = Field(ge=0, le=11)
    sanskrit_name: str
    english_name: str
    period_type: HoroscopePeriod
    period_key: str
    date_label: str
    ayanamsa: str
    cached: bool
    transits: List[TransitSummary]
    prediction: HoroscopePrediction
    generated_at: datetime


class HoroscopeSignOverview(BaseModel):
    rashi_index: int = Field(ge=0, le=11)
    sanskrit_name: str
    english_name: str
    overall_score: int = Field(ge=0, le=100)
    mood: str
    headline: str
    lucky_number: int = Field(ge=1, le=9)
    lucky_color: str
    lucky_color_hex: str
    love_score: int = Field(ge=0, le=100)
    career_score: int = Field(ge=0, le=100)
    health_score: int = Field(ge=0, le=100)
    finance_score: int = Field(ge=0, le=100)
    generated_by: Literal["gemini", "builtin"]
    cached: bool


class HoroscopeOverviewResponse(BaseModel):
    period_type: HoroscopePeriod
    period_key: str
    date_label: str
    ayanamsa: str
    signs: List[HoroscopeSignOverview]


class PrewarmStatus(BaseModel):
    enabled: bool
    running: bool
    last_run_at: Optional[datetime] = None
    last_warmed_count: int = 0
    last_skipped_count: int = 0
    last_failed_count: int = 0
    next_run_utc: Optional[datetime] = None


class CacheBackendStatus(BaseModel):
    enabled: bool
    connected: bool
    backend: Literal["redis", "memory"]


class HoroscopeStatsResponse(BaseModel):
    memory_hits: int
    redis_hits: int
    db_hits: int
    cache_misses: int
    cache_hit_rate_pct: float
    gemini_generations: int
    builtin_generations: int
    fallback_count: int
    rate_limited_count: int
    memory_cache_size: int
    rate_limit_per_minute: int
    cache_backend: CacheBackendStatus
    prewarm: PrewarmStatus


class HoroscopePrewarmResponse(BaseModel):
    status: Literal["started", "already_running", "disabled"]
    message: str
