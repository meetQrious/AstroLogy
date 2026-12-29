import asyncio
import calendar
import json
import logging
import threading
import time
from collections import OrderedDict
from datetime import date, datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple
from uuid import UUID

import swisseph as swe
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.horoscope import HoroscopeCache
from app.schemas.horoscope import (
    CategoryForecast,
    HoroscopeOverviewResponse,
    HoroscopePeriod,
    HoroscopePrediction,
    HoroscopeResponse,
    HoroscopeSignOverview,
    LuckyDetails,
    TransitSummary,
)
from app.services import (
    birth_profile_service,
    kundali_service,
    rectification_service,
    vedic_analysis,
)
from app.services.horoscope_cache_backend import shared_cache

logger = logging.getLogger(__name__)

# ── Concurrency & Caching Guards ────────────────────────────────────────────
_SWE_LOCK = threading.Lock()
_KEY_LOCKS: Dict[Tuple[int, str, str, str], asyncio.Lock] = {}
_KEY_LOCKS_GUARD = asyncio.Lock()

# Tier-1 bounded in-memory TTL cache (hot reads return in <1ms without hitting DB)
_MEMORY_CACHE_MAX = 256
_MEMORY_TTL_SECONDS = 30 * 60          # 30 min hot L1 memory cache
_REDIS_TTL_SECONDS = 28 * 3600         # 28 hr shared L2 Redis cache (covers TZ differences)
_TRANSIENT_FALLBACK_TTL_SECONDS = 300  # 5 min if Gemini failed transiently
_MEMORY_CACHE: "OrderedDict[Tuple[int, str, str, str], Tuple[float, HoroscopeResponse]]" = (
    OrderedDict()
)
_SKY_CACHE: "OrderedDict[Tuple[str, str], List[Tuple[str, int, bool]]]" = OrderedDict()
_GEMINI_TIMEOUT_SECONDS = 18.0

# Lightweight in-memory operational counters (no external dependency needed)
_METRICS: Dict[str, int] = {
    "memory_hits": 0,
    "redis_hits": 0,
    "db_hits": 0,
    "cache_misses": 0,
    "gemini_generations": 0,
    "builtin_generations": 0,
    "fallback_count": 0,
    "rate_limited_count": 0,
}


def record_rate_limited() -> None:
    _METRICS["rate_limited_count"] += 1


def get_metrics_snapshot() -> Dict[str, int | float]:
    total_reads = (
        _METRICS["memory_hits"]
        + _METRICS["redis_hits"]
        + _METRICS["db_hits"]
        + _METRICS["cache_misses"]
    )
    hits = _METRICS["memory_hits"] + _METRICS["redis_hits"] + _METRICS["db_hits"]
    hit_rate = round((hits / total_reads) * 100.0, 1) if total_reads > 0 else 0.0
    return {
        **_METRICS,
        "cache_hit_rate_pct": hit_rate,
        "memory_cache_size": len(_MEMORY_CACHE),
    }


def _redis_key(rashi_index: int, period_type: str, period_key: str, ayanamsa: str) -> str:
    return f"horoscope:v1:{ayanamsa}:{period_type}:{period_key}:{rashi_index}"


def reset_metrics() -> None:
    for key in _METRICS:
        _METRICS[key] = 0

# ── Classical Vedic Planetary Metadata ──────────────────────────────────────
_PLANET_LUCKY: Dict[str, Tuple[int, str, str, str]] = {
    # planet -> (number, primary color, hex, secondary color)
    "Sun": (1, "Saffron Gold", "#C97A16", "Warm Ivory"),
    "Moon": (2, "Pearl White", "#8FA2B2", "Silver"),
    "Jupiter": (3, "Turmeric Yellow", "#C99A18", "Cream"),
    "Rahu": (4, "Steel Blue", "#4C6A88", "Slate"),
    "Mercury": (5, "Emerald Green", "#2E7D5B", "Sage"),
    "Venus": (6, "Rose Pink", "#B84D76", "Soft White"),
    "Ketu": (7, "Earth Brown", "#8C6239", "Amber"),
    "Saturn": (8, "Royal Indigo", "#3B4280", "Deep Violet"),
    "Mars": (9, "Coral Red", "#B83B3B", "Maroon"),
}

_WEEKDAY_LORD: Dict[int, str] = {
    0: "Moon",     # Monday
    1: "Mars",     # Tuesday
    2: "Mercury",  # Wednesday
    3: "Jupiter",  # Thursday
    4: "Venus",    # Friday
    5: "Saturn",   # Saturday
    6: "Sun",      # Sunday
}

_AUSPICIOUS_WINDOW_BY_DAY: Dict[int, str] = {
    0: "09:15 AM – 11:00 AM",
    1: "10:30 AM – 12:15 PM",
    2: "08:45 AM – 10:30 AM",
    3: "11:00 AM – 01:00 PM",
    4: "09:45 AM – 11:30 AM",
    5: "04:15 PM – 06:00 PM",
    6: "07:30 AM – 09:30 AM",
}

# Classical Gochar benefic houses counted from natal Moon sign (Rashi)
_BENEFIC_HOUSES: Dict[str, set[int]] = {
    "Sun": {3, 6, 10, 11},
    "Moon": {1, 3, 6, 7, 10, 11},
    "Mars": {3, 6, 11},
    "Mercury": {2, 4, 6, 8, 10, 11},
    "Jupiter": {2, 5, 7, 9, 11},
    "Venus": {1, 2, 3, 4, 5, 8, 9, 11, 12},
    "Saturn": {3, 6, 11},
    "Rahu": {3, 6, 10, 11},
    "Ketu": {3, 6, 10, 11},
}

_DOMAIN_DRIVERS: Dict[str, Tuple[Tuple[str, ...], set[int]]] = {
    "love": (("Venus", "Moon", "Jupiter"), {1, 5, 7, 11}),
    "career": (("Sun", "Saturn", "Mercury", "Mars"), {3, 6, 10, 11}),
    "health": (("Moon", "Sun", "Mars", "Saturn"), {1, 3, 6, 11}),
    "finance": (("Jupiter", "Venus", "Mercury"), {2, 5, 9, 11}),
}

_SIGN_REMEDIES: Dict[str, str] = {
    "Sun": "Offer morning sunlight gratitude and start one key priority early.",
    "Moon": "Drink water mindfully and take 10 quiet minutes before sleep to reset.",
    "Mars": "Channel restless energy into a brisk walk or workout before tough talks.",
    "Mercury": "Write down your top three goals clearly and avoid rushed replies.",
    "Jupiter": "Share guidance or kindness with a mentor, teacher, or younger person.",
    "Venus": "Tidy your personal space and show appreciation to someone close.",
    "Saturn": "Finish one overdue task calmly and keep your schedule grounded.",
}


class _GeminiCategoryPayload(BaseModel):
    summary: str = Field(min_length=10, max_length=400)


class _GeminiHoroscopePayload(BaseModel):
    headline: str = Field(min_length=6, max_length=160)
    overview: str = Field(min_length=20, max_length=700)
    mood: str = Field(min_length=3, max_length=80)
    love: _GeminiCategoryPayload
    career: _GeminiCategoryPayload
    health: _GeminiCategoryPayload
    finance: _GeminiCategoryPayload
    remedy: str = Field(min_length=8, max_length=320)
    tip_of_period: str = Field(min_length=8, max_length=260)


def _resolve_period(
    period_type: HoroscopePeriod,
    date_offset: int = 0,
    today: Optional[date] = None,
) -> Tuple[str, date, str]:
    """Return (period_key, representative_date, human_label) for the requested timeframe."""
    base = today or date.today()
    offset = max(-1, min(1, date_offset))

    if period_type == "daily":
        ref = base + timedelta(days=offset)
        return ref.isoformat(), ref, ref.strftime("%A, %d %B %Y")

    if period_type == "weekly":
        ref = base + timedelta(weeks=offset)
        iso_year, iso_week, _ = ref.isocalendar()
        week_start = ref - timedelta(days=ref.weekday())
        week_end = week_start + timedelta(days=6)
        label = (
            f"Week {iso_week} · {week_start.strftime('%d %b')} – {week_end.strftime('%d %b %Y')}"
        )
        return f"{iso_year}-W{iso_week:02d}", week_start + timedelta(days=3), label

    if period_type == "monthly":
        month = base.month + offset
        year = base.year
        while month < 1:
            month += 12
            year -= 1
        while month > 12:
            month -= 12
            year += 1
        mid_day = 15
        last_day = calendar.monthrange(year, month)[1]
        ref = date(year, month, min(mid_day, last_day))
        return f"{year}-{month:02d}", ref, ref.strftime("%B %Y")

    # yearly
    year = base.year + offset
    return str(year), date(year, 7, 1), f"Year {year}"


def _compute_sky_positions(
    ref_date: date,
    ayanamsa: str = "LAHIRI",
) -> List[Tuple[str, int, bool]]:
    """Compute sidereal Rashi index (0..11) and retrograde flag for all 9 Grahas once per sky."""
    cache_key = (ref_date.isoformat(), ayanamsa.strip().upper())
    cached = _SKY_CACHE.get(cache_key)
    if cached is not None:
        _SKY_CACHE.move_to_end(cache_key)
        return cached

    with _SWE_LOCK:
        sid_flag = kundali_service._configure_ayanamsa(ayanamsa)
        jd_ut = swe.julday(ref_date.year, ref_date.month, ref_date.day, 12.0)
        flags = sid_flag | swe.FLG_SPEED
        positions: List[Tuple[str, int, bool]] = []
        rahu_lon = 0.0
        for name, _sanskrit, body_id in kundali_service.PLANET_SPECS:
            xx, _ = swe.calc_ut(jd_ut, body_id, flags)
            lon = xx[0] % 360.0
            is_retro = name == "Rahu" or xx[3] < 0.0
            if name == "Rahu":
                rahu_lon = lon
            positions.append((name, int(lon // 30.0) % 12, is_retro))
        ketu_rashi = int(((rahu_lon + 180.0) % 360.0) // 30.0) % 12
        positions.append(("Ketu", ketu_rashi, True))

    _SKY_CACHE[cache_key] = positions
    while len(_SKY_CACHE) > 64:
        _SKY_CACHE.popitem(last=False)
    return positions


def _build_transits_for_sign(
    sky: List[Tuple[str, int, bool]],
    rashi_index: int,
) -> List[TransitSummary]:
    result: List[TransitSummary] = []
    for planet, p_rashi, retro in sky:
        house = ((p_rashi - rashi_index) % 12) + 1
        sa, en = kundali_service.RASHIS[p_rashi]
        result.append(
            TransitSummary(
                planet=planet,
                sign_name=f"{sa} ({en})",
                house_from_sign=house,
                retrograde=retro,
            )
        )
    return result


def _score_label(score: int) -> str:
    if score >= 82:
        return "Excellent"
    if score >= 70:
        return "Favorable"
    if score >= 58:
        return "Balanced"
    return "Needs Care"


def _compute_scores(
    transits: List[TransitSummary],
    period_type: HoroscopePeriod,
    rashi_index: int,
    ref_date: date,
) -> Dict[str, int]:
    """Compute realistic deterministic Gochar scores (48..95) for each life domain."""
    by_planet = {t.planet: t for t in transits}
    moon_h = by_planet["Moon"].house_from_sign

    # Period-specific planetary weights (Moon drives daily; Jupiter/Saturn dominate yearly)
    if period_type == "daily":
        period_boost = 6 if moon_h in _BENEFIC_HOUSES["Moon"] else (-4 if moon_h in (8, 12) else 1)
    elif period_type == "weekly":
        mer_good = by_planet["Mercury"].house_from_sign in _BENEFIC_HOUSES["Mercury"]
        period_boost = 4 if mer_good else 0
    elif period_type == "monthly":
        period_boost = 5 if by_planet["Sun"].house_from_sign in _BENEFIC_HOUSES["Sun"] else -2
    else:
        jup_h = by_planet["Jupiter"].house_from_sign
        sat_h = by_planet["Saturn"].house_from_sign
        period_boost = (7 if jup_h in _BENEFIC_HOUSES["Jupiter"] else -2) + (
            4 if sat_h in _BENEFIC_HOUSES["Saturn"] else -3
        )

    scores: Dict[str, int] = {}
    for domain, (drivers, good_houses) in _DOMAIN_DRIVERS.items():
        pts = 63 + period_boost
        for idx, planet in enumerate(drivers):
            t = by_planet[planet]
            weight = 6 if idx == 0 else (4 if idx == 1 else 3)
            if t.house_from_sign in _BENEFIC_HOUSES[planet]:
                pts += weight
            elif t.house_from_sign in (8, 12):
                pts -= weight
            if t.house_from_sign in good_houses:
                pts += 2
            if t.retrograde and planet not in ("Rahu", "Ketu"):
                pts -= 1
        # Tiny deterministic spread across signs so adjacent days feel alive yet grounded
        drift = ((rashi_index * 7 + ref_date.toordinal() + len(domain) * 3) % 9) - 4
        scores[domain] = max(48, min(95, pts + drift))

    scores["overall"] = round(sum(scores.values()) / 4)
    return scores


def _compute_lucky(
    rashi_index: int,
    period_type: HoroscopePeriod,
    ref_date: date,
    overall_score: int,
) -> LuckyDetails:
    sign_lord = vedic_analysis.RASHI_LORDS[rashi_index]
    day_lord = _WEEKDAY_LORD[ref_date.weekday()]
    primary_num, primary_color, color_hex, secondary_color = _PLANET_LUCKY[sign_lord]
    day_num, day_color, _day_hex, _ = _PLANET_LUCKY[day_lord]

    if period_type == "daily":
        lucky_num = ((primary_num + day_num - 1) % 9) + 1
        chosen_color = day_color if ref_date.weekday() % 2 == 0 else primary_color
        chosen_hex = _PLANET_LUCKY[day_lord][2] if ref_date.weekday() % 2 == 0 else color_hex
        sec_color = primary_color if chosen_color == day_color else day_color
        auspicious = _AUSPICIOUS_WINDOW_BY_DAY[ref_date.weekday()]
    else:
        lucky_num = ((primary_num + ref_date.month + ref_date.day - 1) % 9) + 1
        chosen_color = primary_color
        chosen_hex = color_hex
        sec_color = secondary_color
        auspicious = (
            "Mid-week mornings"
            if period_type == "weekly"
            else ("First half of month" if period_type == "monthly" else "Thu & Fri mornings")
        )

    mood = (
        "Inspired & Confident"
        if overall_score >= 82
        else "Steady & Optimistic"
        if overall_score >= 70
        else "Reflective & Balanced"
        if overall_score >= 58
        else "Calm & Patient"
    )
    return LuckyDetails(
        number=lucky_num,
        color_name=chosen_color,
        color_hex=chosen_hex,
        secondary_color=sec_color,
        auspicious_time=auspicious,
        ruling_planet=sign_lord,
        mood=mood,
    )


def _horizon_word(period_type: HoroscopePeriod) -> str:
    return {
        "daily": "today",
        "weekly": "this week",
        "monthly": "this month",
        "yearly": "this year",
    }[period_type]


def _build_builtin_prediction(
    rashi_index: int,
    period_type: HoroscopePeriod,
    ref_date: date,
    transits: List[TransitSummary],
    scores: Dict[str, int],
    lucky: LuckyDetails,
    fallback_reason: Optional[str] = None,
) -> HoroscopePrediction:
    sa, en = kundali_service.RASHIS[rashi_index]
    by_planet = {t.planet: t for t in transits}
    horizon = _horizon_word(period_type)
    jup_h = by_planet["Jupiter"].house_from_sign
    sat_h = by_planet["Saturn"].house_from_sign
    moon_h = by_planet["Moon"].house_from_sign
    ven_h = by_planet["Venus"].house_from_sign
    mer_h = by_planet["Mercury"].house_from_sign

    def _tone(score: int, high: str, mid: str, low: str) -> str:
        return high if score >= 75 else (mid if score >= 62 else low)

    love_text = _tone(
        scores["love"],
        f"Warmth flows easily {horizon} — sincere conversations and small gestures deepen bonds.",
        f"Relationships feel steady {horizon}; listen patiently and keep plans simple and warm.",
        f"Avoid reading too much into brief moods {horizon} — gentle clarity eases tension.",
    )
    career_text = _tone(
        scores["career"],
        f"Strong momentum backs initiative {horizon} — ideal for pitching ideas or wrapping goals.",
        f"Progress is steady {horizon}; stick to clear priorities rather than juggling too much.",
        f"Double-check details and timelines {horizon} before committing to major work shifts.",
    )
    health_text = _tone(
        scores["health"],
        f"Vitality stays high {horizon}; keep your routine balanced so you finish energized.",
        f"Energy is moderate {horizon} — light movement, hydration, and timely meals help.",
        f"Prioritize rest and calm pacing {horizon}; avoid skipping sleep or overexerting.",
    )
    finance_text = _tone(
        scores["finance"],
        f"Good clarity around money {horizon} — constructive gains or smart savings stand out.",
        f"Financial flow stays balanced {horizon}; review recurring costs and avoid impulse buys.",
        f"Hold off on risky spending {horizon}; stick to essentials and verify agreements twice.",
    )

    if period_type == "daily":
        focus_note = (
            f"Moon moves through your {moon_h}th house from {sa}, setting the emotional tone."
        )
    elif period_type == "weekly":
        focus_note = (
            f"Mercury in your {mer_h}th and Venus in your {ven_h}th shape conversations & plans."
        )
    elif period_type == "monthly":
        focus_note = (
            f"Sun and Venus spotlight practical progress across your {ven_h}th-house themes."
        )
    else:
        focus_note = (
            f"Jupiter transiting your {jup_h}th house opens growth while Saturn in your {sat_h}th "
            "rewards steady patience."
        )

    headline = (
        f"{en} ({sa}): {lucky.mood} energy with {scores['overall']}% alignment"
    )
    overview = (
        f"A {_score_label(scores['overall']).lower()} {period_type} outlook for {en} ({sa}). "
        f"{focus_note} Lead with your strongest domain while keeping expectations grounded."
    )
    tip = (
        f"Wear or keep {lucky.color_name} nearby and lean into number {lucky.number} "
        f"during {lucky.auspicious_time.lower()}."
    )
    return HoroscopePrediction(
        headline=headline,
        overview=overview,
        overall_score=scores["overall"],
        love=CategoryForecast(
            score=scores["love"], label=_score_label(scores["love"]), summary=love_text
        ),
        career=CategoryForecast(
            score=scores["career"], label=_score_label(scores["career"]), summary=career_text
        ),
        health=CategoryForecast(
            score=scores["health"], label=_score_label(scores["health"]), summary=health_text
        ),
        finance=CategoryForecast(
            score=scores["finance"], label=_score_label(scores["finance"]), summary=finance_text
        ),
        lucky=lucky,
        remedy=_SIGN_REMEDIES[lucky.ruling_planet],
        tip_of_period=tip,
        generated_by="builtin",
        fallback_reason=fallback_reason,
    )


async def _generate_prediction(
    rashi_index: int,
    period_type: HoroscopePeriod,
    date_label: str,
    ref_date: date,
    transits: List[TransitSummary],
    scores: Dict[str, int],
    lucky: LuckyDetails,
) -> Tuple[HoroscopePrediction, bool]:
    """Generate prediction via Gemini with hard timeout, returning (prediction, is_transient_fb)."""
    settings = get_settings()
    if not settings.gemini_api_key:
        return (
            _build_builtin_prediction(rashi_index, period_type, ref_date, transits, scores, lucky),
            False,
        )

    sa, en = kundali_service.RASHIS[rashi_index]
    transit_summary = [t.model_dump() for t in transits]
    prompt = (
        f"You are an insightful, warm Vedic astrologer writing a {period_type} horoscope "
        f"for {sa} ({en}) Moon Sign (Rashi) for {date_label}.\n"
        f"Current sidereal Gochar transits relative to {sa} ({en}):\n"
        f"{json.dumps(transit_summary, indent=2)}\n"
        f"Pre-computed domain scores (match this tone strictly): {json.dumps(scores)}\n"
        f"Lucky color: {lucky.color_name}, Lucky number: {lucky.number}, "
        f"Ruling planet: {lucky.ruling_planet}\n\n"
        "Rules:\n"
        "- Write in warm, natural everyday English with ZERO markdown ('**' or '#').\n"
        "- Avoid heavy Sanskrit/technical jargon inside the advice (no '8th house', 'retrograde', "
        "or 'aspect'). Focus on real-world clarity and actionable guidance.\n"
        "- Keep 'mood' very short (2-3 words max, e.g. 'Calm & Focused').\n"
        "- Keep each category concise (1-2 crisp sentences)."
    )
    try:
        raw = await asyncio.wait_for(
            asyncio.to_thread(
                rectification_service._call_gemini_json,
                prompt,
                _GeminiHoroscopePayload,
            ),
            timeout=_GEMINI_TIMEOUT_SECONDS,
        )
        if raw:
            parsed = _GeminiHoroscopePayload.model_validate_json(raw)
            updated_lucky = lucky.model_copy(update={"mood": parsed.mood})
            return (
                HoroscopePrediction(
                    headline=parsed.headline,
                    overview=parsed.overview,
                    overall_score=scores["overall"],
                    love=CategoryForecast(
                        score=scores["love"],
                        label=_score_label(scores["love"]),
                        summary=parsed.love.summary,
                    ),
                    career=CategoryForecast(
                        score=scores["career"],
                        label=_score_label(scores["career"]),
                        summary=parsed.career.summary,
                    ),
                    health=CategoryForecast(
                        score=scores["health"],
                        label=_score_label(scores["health"]),
                        summary=parsed.health.summary,
                    ),
                    finance=CategoryForecast(
                        score=scores["finance"],
                        label=_score_label(scores["finance"]),
                        summary=parsed.finance.summary,
                    ),
                    lucky=updated_lucky,
                    remedy=parsed.remedy,
                    tip_of_period=parsed.tip_of_period,
                    generated_by="gemini",
                ),
                False,
            )
        reason = "Gemini returned an empty response; showing Built-in Engine forecast."
    except asyncio.TimeoutError:
        logger.warning("Gemini horoscope timed out for %s %s", en, period_type)
        reason = "Gemini took too long to respond; showing instant Built-in Engine forecast."
    except Exception as exc:
        logger.warning("Gemini horoscope failed (%s): %s", type(exc).__name__, exc)
        reason = rectification_service._format_gemini_fallback_reason(exc)

    return (
        _build_builtin_prediction(
            rashi_index, period_type, ref_date, transits, scores, lucky, fallback_reason=reason
        ),
        True,
    )


def _mem_get(key: Tuple[int, str, str, str]) -> Optional[HoroscopeResponse]:
    entry = _MEMORY_CACHE.get(key)
    if entry is None:
        return None
    expires_at, response = entry
    if time.monotonic() > expires_at:
        _MEMORY_CACHE.pop(key, None)
        return None
    _MEMORY_CACHE.move_to_end(key)
    return response.model_copy(update={"cached": True})


def _mem_set(key: Tuple[int, str, str, str], response: HoroscopeResponse, ttl: int) -> None:
    _MEMORY_CACHE[key] = (time.monotonic() + ttl, response)
    _MEMORY_CACHE.move_to_end(key)
    while len(_MEMORY_CACHE) > _MEMORY_CACHE_MAX:
        _MEMORY_CACHE.popitem(last=False)


async def _get_key_lock(key: Tuple[int, str, str, str]) -> asyncio.Lock:
    async with _KEY_LOCKS_GUARD:
        lock = _KEY_LOCKS.get(key)
        if lock is None:
            if len(_KEY_LOCKS) > 512:
                # Prune unlocked entries so lock dict stays bounded
                stale = [k for k, v in _KEY_LOCKS.items() if not v.locked()]
                for k in stale[:256]:
                    _KEY_LOCKS.pop(k, None)
            lock = asyncio.Lock()
            _KEY_LOCKS[key] = lock
        return lock


def _row_to_response(
    row: HoroscopeCache,
    date_label: str,
    cached: bool = True,
) -> HoroscopeResponse:
    sa, en = kundali_service.RASHIS[row.rashi_index]
    transits = [TransitSummary.model_validate(t) for t in row.transits_json.get("items", [])]
    prediction = HoroscopePrediction.model_validate(row.prediction_json)
    return HoroscopeResponse(
        rashi_index=row.rashi_index,
        sanskrit_name=sa,
        english_name=en,
        period_type=row.period_type,  # type: ignore[arg-type]
        period_key=row.period_key,
        date_label=date_label,
        ayanamsa=row.ayanamsa,
        cached=cached,
        transits=transits,
        prediction=prediction,
        generated_at=row.updated_at,
    )


async def resolve_profile_moon_sign(
    db: AsyncSession,
    user_id: UUID,
    profile_id: UUID,
) -> int:
    """Return the Vedic Moon Sign index (0..11) for a saved birth profile."""
    profile = await birth_profile_service.get_birth_profile(db, user_id, profile_id)
    with _SWE_LOCK:
        chart = kundali_service.calculate_kundali(
            birth_date=profile.birth_date,
            birth_time=profile.birth_time,
            place_name=profile.place_name,
            latitude=profile.latitude,
            longitude=profile.longitude,
            timezone_offset=profile.timezone_offset,
            ayanamsa=profile.ayanamsa,
        )
    moon = next(p for p in chart.planets if p.name == "Moon")
    return moon.rashi_index


async def get_horoscope(
    db: AsyncSession,
    rashi_index: int,
    period_type: HoroscopePeriod,
    date_offset: int = 0,
    ayanamsa: str = "LAHIRI",
) -> HoroscopeResponse:
    """Return a cached or freshly generated horoscope using two-tier cache + single-flight lock."""
    norm_ayanamsa = ayanamsa.strip().upper()
    period_key, ref_date, date_label = _resolve_period(period_type, date_offset=date_offset)
    cache_key = (rashi_index, period_type, period_key, norm_ayanamsa)

    # L1 fast path: Hot in-memory cache (<1ms)
    hit = _mem_get(cache_key)
    if hit is not None:
        _METRICS["memory_hits"] += 1
        return hit

    r_key = _redis_key(rashi_index, period_type, period_key, norm_ayanamsa)

    # Single-flight per (sign, period, key, ayanamsa) prevents duplicate AI stampedes
    lock = await _get_key_lock(cache_key)
    async with lock:
        hit = _mem_get(cache_key)
        if hit is not None:
            _METRICS["memory_hits"] += 1
            return hit

        # L2 fast path: Shared Redis cache across multiple backend replicas
        redis_payload = await shared_cache.get_json(r_key)
        if redis_payload is not None:
            try:
                resp = HoroscopeResponse.model_validate(redis_payload).model_copy(
                    update={"cached": True}
                )
                _METRICS["redis_hits"] += 1
                _mem_set(cache_key, resp, _MEMORY_TTL_SECONDS)
                return resp
            except Exception:
                pass

        # L3 fast path: Shared PostgreSQL cache
        row = await db.scalar(
            select(HoroscopeCache).where(
                HoroscopeCache.rashi_index == rashi_index,
                HoroscopeCache.period_type == period_type,
                HoroscopeCache.period_key == period_key,
                HoroscopeCache.ayanamsa == norm_ayanamsa,
            )
        )
        if row is not None:
            _METRICS["db_hits"] += 1
            resp = _row_to_response(row, date_label=date_label, cached=True)
            _mem_set(cache_key, resp, _MEMORY_TTL_SECONDS)
            await shared_cache.set_json(r_key, resp.model_dump(mode="json"), _REDIS_TTL_SECONDS)
            return resp

        # Cache miss: compute sky once (offloaded thread) + generate prediction with timeout
        _METRICS["cache_misses"] += 1
        sky = await asyncio.to_thread(_compute_sky_positions, ref_date, norm_ayanamsa)
        transits = _build_transits_for_sign(sky, rashi_index)
        scores = _compute_scores(transits, period_type, rashi_index, ref_date)
        lucky = _compute_lucky(rashi_index, period_type, ref_date, scores["overall"])
        prediction, is_transient_fb = await _generate_prediction(
            rashi_index, period_type, date_label, ref_date, transits, scores, lucky
        )
        if prediction.generated_by == "gemini":
            _METRICS["gemini_generations"] += 1
        else:
            _METRICS["builtin_generations"] += 1
        if is_transient_fb:
            _METRICS["fallback_count"] += 1

        sa, en = kundali_service.RASHIS[rashi_index]
        now_dt = datetime.now(timezone.utc)
        resp = HoroscopeResponse(
            rashi_index=rashi_index,
            sanskrit_name=sa,
            english_name=en,
            period_type=period_type,
            period_key=period_key,
            date_label=date_label,
            ayanamsa=norm_ayanamsa,
            cached=False,
            transits=transits,
            prediction=prediction,
            generated_at=now_dt,
        )

        # Do not poison the persistent DB cache with a temporary Gemini error
        if is_transient_fb:
            _mem_set(cache_key, resp, _TRANSIENT_FALLBACK_TTL_SECONDS)
            await shared_cache.set_json(
                r_key, resp.model_dump(mode="json"), _TRANSIENT_FALLBACK_TTL_SECONDS
            )
            return resp

        new_row = HoroscopeCache(
            rashi_index=rashi_index,
            period_type=period_type,
            period_key=period_key,
            ayanamsa=norm_ayanamsa,
            transits_json={"items": [t.model_dump() for t in transits]},
            prediction_json=prediction.model_dump(mode="json"),
            generated_by=prediction.generated_by,
        )
        db.add(new_row)
        try:
            await db.commit()
            await db.refresh(new_row)
            resp = _row_to_response(new_row, date_label=date_label, cached=False)
        except IntegrityError:
            await db.rollback()
            existing = await db.scalar(
                select(HoroscopeCache).where(
                    HoroscopeCache.rashi_index == rashi_index,
                    HoroscopeCache.period_type == period_type,
                    HoroscopeCache.period_key == period_key,
                    HoroscopeCache.ayanamsa == norm_ayanamsa,
                )
            )
            if existing is not None:
                resp = _row_to_response(existing, date_label=date_label, cached=True)

        _mem_set(cache_key, resp, _MEMORY_TTL_SECONDS)
        await shared_cache.set_json(r_key, resp.model_dump(mode="json"), _REDIS_TTL_SECONDS)
        return resp


async def get_all_signs_overview(
    db: AsyncSession,
    period_type: HoroscopePeriod,
    date_offset: int = 0,
    ayanamsa: str = "LAHIRI",
) -> HoroscopeOverviewResponse:
    """Return fast overview cards for all 12 signs in one query without spamming AI calls."""
    norm_ayanamsa = ayanamsa.strip().upper()
    period_key, ref_date, date_label = _resolve_period(period_type, date_offset=date_offset)
    sky = await asyncio.to_thread(_compute_sky_positions, ref_date, norm_ayanamsa)

    rows = await db.scalars(
        select(HoroscopeCache).where(
            HoroscopeCache.period_type == period_type,
            HoroscopeCache.period_key == period_key,
            HoroscopeCache.ayanamsa == norm_ayanamsa,
        )
    )
    by_sign: Dict[int, HoroscopeCache] = {r.rashi_index: r for r in rows.all()}

    cards: List[HoroscopeSignOverview] = []
    for idx, (sa, en) in enumerate(kundali_service.RASHIS):
        row = by_sign.get(idx)
        if row is not None:
            pred = HoroscopePrediction.model_validate(row.prediction_json)
            cards.append(
                HoroscopeSignOverview(
                    rashi_index=idx,
                    sanskrit_name=sa,
                    english_name=en,
                    overall_score=pred.overall_score,
                    mood=pred.lucky.mood,
                    headline=pred.headline,
                    lucky_number=pred.lucky.number,
                    lucky_color=pred.lucky.color_name,
                    lucky_color_hex=pred.lucky.color_hex,
                    love_score=pred.love.score,
                    career_score=pred.career.score,
                    health_score=pred.health.score,
                    finance_score=pred.finance.score,
                    generated_by=pred.generated_by,
                    cached=True,
                )
            )
            continue

        transits = _build_transits_for_sign(sky, idx)
        scores = _compute_scores(transits, period_type, idx, ref_date)
        lucky = _compute_lucky(idx, period_type, ref_date, scores["overall"])
        pred = _build_builtin_prediction(idx, period_type, ref_date, transits, scores, lucky)
        cards.append(
            HoroscopeSignOverview(
                rashi_index=idx,
                sanskrit_name=sa,
                english_name=en,
                overall_score=pred.overall_score,
                mood=pred.lucky.mood,
                headline=pred.headline,
                lucky_number=pred.lucky.number,
                lucky_color=pred.lucky.color_name,
                lucky_color_hex=pred.lucky.color_hex,
                love_score=pred.love.score,
                career_score=pred.career.score,
                health_score=pred.health.score,
                finance_score=pred.finance.score,
                generated_by="builtin",
                cached=False,
            )
        )

    return HoroscopeOverviewResponse(
        period_type=period_type,
        period_key=period_key,
        date_label=date_label,
        ayanamsa=norm_ayanamsa,
        signs=cards,
    )
