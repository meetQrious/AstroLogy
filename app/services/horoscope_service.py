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
    return f"horoscope:v3:{ayanamsa}:{period_type}:{period_key}:{rashi_index}"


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

_SKY_DETAILS_CACHE: "OrderedDict[Tuple[str, str], Dict[str, object]]" = OrderedDict()
_PANCHANG_CTX_CACHE: "OrderedDict[Tuple[str, str], Dict[str, str]]" = OrderedDict()

# Classical Surya Siddhanta / Muhurta Chintamani combustion (Asta) orbs in degrees:
# planet -> (direct_orb, retrograde_orb)
_COMBUSTION_ORBS: Dict[str, Tuple[float, float]] = {
    "Moon": (12.0, 12.0),
    "Mars": (17.0, 17.0),
    "Mercury": (14.0, 12.0),
    "Jupiter": (11.0, 11.0),
    "Venus": (10.0, 8.0),
    "Saturn": (15.0, 15.0),
}

# Classical Parashari / Brihat Samhita Vedha (obstruction) house mapping:
# planet -> {benefic_house: obstructing_house}
# Exemptions: Sun-Saturn and Moon-Mercury do NOT cause mutual Vedha.
_VEDHA_TABLE: Dict[str, Dict[int, int]] = {
    "Sun": {3: 9, 6: 12, 10: 4, 11: 5},
    "Moon": {1: 5, 3: 9, 6: 12, 7: 2, 10: 4, 11: 8},
    "Mars": {3: 12, 6: 9, 11: 5},
    "Mercury": {2: 5, 4: 3, 6: 9, 8: 1, 10: 8, 11: 12},
    "Jupiter": {2: 12, 5: 4, 7: 3, 9: 10, 11: 8},
    "Venus": {1: 8, 2: 7, 3: 1, 4: 10, 5: 9, 8: 5, 9: 11, 11: 3, 12: 6},
    "Saturn": {3: 12, 6: 9, 11: 5},
}
_VEDHA_EXEMPT_PAIRS = {frozenset({"Sun", "Saturn"}), frozenset({"Moon", "Mercury"})}

_SIGN_DIGNITY_POINTS: Dict[str, Tuple[int, str]] = {
    "exalted": (4, "exalted"),
    "own sign": (3, "own sign"),
    "debilitated": (-4, "debilitated"),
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
        return ref.isoformat(), ref, ref.strftime("%A, %d-%m-%Y")

    if period_type == "weekly":
        ref = base + timedelta(weeks=offset)
        iso_year, iso_week, _ = ref.isocalendar()
        week_start = ref - timedelta(days=ref.weekday())
        week_end = week_start + timedelta(days=6)
        label = (
            f"Week {iso_week} · {week_start.strftime('%d-%m-%Y')} – "
            f"{week_end.strftime('%d-%m-%Y')}"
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


def _angular_sep(a: float, b: float) -> float:
    diff = abs((a - b) % 360.0)
    return min(diff, 360.0 - diff)


def _compute_sky_details(
    ref_date: date,
    ayanamsa: str = "LAHIRI",
) -> Dict[str, object]:
    """Compute combust planets (Asta) and any mid-day Moon Rashi transition (IST day)."""
    norm_aya = ayanamsa.strip().upper()
    cache_key = (ref_date.isoformat(), norm_aya)
    cached = _SKY_DETAILS_CACHE.get(cache_key)
    if cached is not None:
        _SKY_DETAILS_CACHE.move_to_end(cache_key)
        return cached

    combust: List[str] = []
    moon_shift: Optional[Dict[str, str]] = None

    with _SWE_LOCK:
        sid_flag = kundali_service._configure_ayanamsa(norm_aya)
        flags = sid_flag | swe.FLG_SPEED

        # 1. Combustion check at noon UT
        jd_noon = swe.julday(ref_date.year, ref_date.month, ref_date.day, 12.0)
        sun_lon = swe.calc_ut(jd_noon, swe.SUN, flags)[0][0] % 360.0
        for name, _sanskrit, body_id in kundali_service.PLANET_SPECS:
            if name not in _COMBUSTION_ORBS:
                continue
            xx, _ = swe.calc_ut(jd_noon, body_id, flags)
            lon = xx[0] % 360.0
            is_retro = xx[3] < 0.0
            direct_orb, retro_orb = _COMBUSTION_ORBS[name]
            orb = retro_orb if is_retro else direct_orb
            if _angular_sep(lon, sun_lon) <= orb:
                combust.append(name)

        # 2. Mid-day Moon Rashi ingress across the local IST day (00:00..23:59 IST)
        jd_start = swe.julday(ref_date.year, ref_date.month, ref_date.day, 0.0) - (5.5 / 24.0)
        jd_end = jd_start + 1.0
        m_start = int((swe.calc_ut(jd_start, swe.MOON, flags)[0][0] % 360.0) // 30.0) % 12
        m_end = int((swe.calc_ut(jd_end, swe.MOON, flags)[0][0] % 360.0) // 30.0) % 12
        if m_start != m_end:
            lo, hi = jd_start, jd_end
            for _ in range(16):
                mid = (lo + hi) * 0.5
                m_mid = int((swe.calc_ut(mid, swe.MOON, flags)[0][0] % 360.0) // 30.0) % 12
                if m_mid == m_start:
                    lo = mid
                else:
                    hi = mid
            y, m, d_i, h = swe.revjul(hi)
            utc_dt = datetime(y, m, d_i, tzinfo=timezone.utc) + timedelta(hours=h)
            ist_dt = utc_dt.astimezone(timezone(timedelta(hours=5.5)))
            from_sa, from_en = kundali_service.RASHIS[m_start]
            to_sa, to_en = kundali_service.RASHIS[m_end]
            moon_shift = {
                "from_rashi": f"{from_sa} ({from_en})",
                "to_rashi": f"{to_sa} ({to_en})",
                "time_ist": ist_dt.strftime("%I:%M %p").lstrip("0") + " IST",
            }

    details: Dict[str, object] = {"combust": combust, "moon_shift": moon_shift}
    _SKY_DETAILS_CACHE[cache_key] = details
    while len(_SKY_DETAILS_CACHE) > 64:
        _SKY_DETAILS_CACHE.popitem(last=False)
    return details


def _get_daily_panchang_context(
    ref_date: date,
    ayanamsa: str = "LAHIRI",
) -> Dict[str, str]:
    """Fetch compact Panchang + Rahu-Kaal-safe auspicious window (lazy import avoids cycles)."""
    norm_aya = ayanamsa.strip().upper()
    cache_key = (ref_date.isoformat(), norm_aya)
    cached = _PANCHANG_CTX_CACHE.get(cache_key)
    if cached is not None:
        _PANCHANG_CTX_CACHE.move_to_end(cache_key)
        return cached

    from app.services import panchang_service

    p = panchang_service._compute_daily_sync(
        target_date=ref_date,
        place_name="Ahmedabad, Gujarat, India",
        lat=23.0225,
        lon=72.5714,
        tz=5.5,
        ayanamsa=norm_aya,
        calendar_system="amanta",
    )

    # Prefer Abhijit Muhurat (avoided on Wednesdays classically); fallback to best good Choghadiya
    # outside Rahu Kaal.
    rahu_start = p.rahu_kaal.start_iso
    rahu_end = p.rahu_kaal.end_iso
    abh_overlaps_rahu = not (
        p.abhijit_muhurat.end_iso <= rahu_start or p.abhijit_muhurat.start_iso >= rahu_end
    )
    if ref_date.weekday() != 2 and not abh_overlaps_rahu:
        auspicious_window = f"{p.abhijit_muhurat.start} – {p.abhijit_muhurat.end}"
    else:
        chosen = None
        for slot in p.day_choghadiya:
            overlaps_rahu = not (slot.end_iso <= rahu_start or slot.start_iso >= rahu_end)
            if slot.quality == "good" and not overlaps_rahu:
                chosen = slot
                break
        if chosen is not None:
            auspicious_window = f"{chosen.start} – {chosen.end}"
        else:
            auspicious_window = _AUSPICIOUS_WINDOW_BY_DAY[ref_date.weekday()]

    ctx = {
        "auspicious_window": auspicious_window,
        "tithi": f"{p.tithi.paksha} {p.tithi.name} (until {p.tithi.ends_at})",
        "nakshatra": f"{p.nakshatra.name} (until {p.nakshatra.ends_at})",
        "yoga": f"{p.yoga.name} (until {p.yoga.ends_at})",
        "karana": f"{p.karana.name} (until {p.karana.ends_at})",
        "rahu_kaal": f"{p.rahu_kaal.start} – {p.rahu_kaal.end}",
        "abhijit_muhurat": f"{p.abhijit_muhurat.start} – {p.abhijit_muhurat.end}",
    }
    _PANCHANG_CTX_CACHE[cache_key] = ctx
    while len(_PANCHANG_CTX_CACHE) > 64:
        _PANCHANG_CTX_CACHE.popitem(last=False)
    return ctx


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


def _analyze_gochar_factors(
    transits: List[TransitSummary],
    rashi_index: int,
    combust_planets: Optional[List[str]] = None,
    moon_shift: Optional[Dict[str, str]] = None,
) -> Tuple[List[str], List[str], Dict[str, str], Dict[str, Optional[str]]]:
    """Extract real classical Gochar flags, Vedha obstructions, dignity & basis notes."""
    by_planet = {t.planet: t for t in transits}
    house_occupants: Dict[int, List[str]] = {h: [] for h in range(1, 13)}
    for t in transits:
        house_occupants[t.house_from_sign].append(t.planet)

    # 1. Classical Vedha obstruction check
    vedha_status: Dict[str, str] = {}
    for planet, mapping in _VEDHA_TABLE.items():
        t = by_planet[planet]
        if t.house_from_sign not in mapping:
            continue
        obstruct_h = mapping[t.house_from_sign]
        blockers = [
            p
            for p in house_occupants[obstruct_h]
            if p != planet and frozenset({planet, p}) not in _VEDHA_EXEMPT_PAIRS
        ]
        if blockers:
            vedha_status[planet] = f"Vedha by {', '.join(blockers)} (H{obstruct_h})"

    # 2. Planetary sign dignity (exalted / own sign / debilitated)
    dignities: Dict[str, Optional[str]] = {}
    for t in transits:
        p_rashi = (rashi_index + t.house_from_sign - 1) % 12
        dignities[t.planet] = (
            None
            if t.planet in ("Rahu", "Ketu")
            else vedic_analysis._planet_dignity_label(t.planet, p_rashi)
        )

    # 3. Special Vedic transit flags (Chandrashtama, Sade Sati, Dhaiya)
    flags: List[str] = []
    basis: List[str] = []
    moon_h = by_planet["Moon"].house_from_sign
    sat_h = by_planet["Saturn"].house_from_sign
    jup_h = by_planet["Jupiter"].house_from_sign
    ven_t = by_planet["Venus"]

    if moon_h == 8:
        flags.append("Chandrashtama (Moon in 8th)")
        basis.append(
            "Moon transits the 8th house (Chandrashtama) — pace decisions carefully and rest well."
        )
    elif moon_h in _BENEFIC_HOUSES["Moon"]:
        basis.append(
            f"Moon transits a supportive {moon_h}th house ({by_planet['Moon'].sign_name})."
        )

    if sat_h == 12:
        flags.append("Shani Sade Sati (Rising)")
        basis.append("Saturn in 12th from Moon — Sade Sati Phase 1 (disciplined transition).")
    elif sat_h == 1:
        flags.append("Shani Sade Sati (Peak)")
        basis.append("Saturn transits over natal Moon — Sade Sati Peak (patience & steady effort).")
    elif sat_h == 2:
        flags.append("Shani Sade Sati (Setting)")
        basis.append("Saturn in 2nd from Moon — Sade Sati final phase (consolidation).")
    elif sat_h == 4:
        flags.append("Shani Dhaiya (4th)")
        basis.append("Saturn in 4th from Moon (Ardhashtama / Dhaiya) — steady focus on home/work.")
    elif sat_h == 8:
        flags.append("Ashtama Shani (8th)")
        basis.append("Saturn in 8th from Moon (Ashtama Dhaiya) — avoid shortcuts and hasty risks.")
    elif sat_h in _BENEFIC_HOUSES["Saturn"]:
        basis.append(
            f"Saturn in favorable {sat_h}th house supports long-term career & stability."
        )

    if jup_h in _BENEFIC_HOUSES["Jupiter"]:
        v_note = f" ({vedha_status['Jupiter']})" if "Jupiter" in vedha_status else ""
        basis.append(
            f"Jupiter transits auspicious {jup_h}th house ({by_planet['Jupiter'].sign_name})"
            f"{v_note}."
        )
    else:
        basis.append(
            f"Jupiter transits {jup_h}th house ({by_planet['Jupiter'].sign_name}) — growth "
            "comes through patience and preparation."
        )

    if dignities.get("Venus") in ("exalted", "own sign"):
        flags.append(f"Venus Strong ({dignities['Venus'].title()})")
        basis.append(
            f"Venus is {dignities['Venus']} in {ven_t.sign_name} (H{ven_t.house_from_sign}), "
            "boosting harmony, comfort, and financial grace."
        )
    if dignities.get("Jupiter") in ("exalted", "own sign"):
        flags.append(f"Jupiter Strong ({dignities['Jupiter'].title()})")

    for planet in ("Sun", "Mars", "Mercury", "Venus", "Jupiter", "Saturn"):
        if planet in vedha_status:
            basis.append(
                f"{planet} in H{by_planet[planet].house_from_sign} has partial "
                f"{vedha_status[planet]}."
            )

    if combust_planets:
        for cp in combust_planets:
            if cp == "Moon":
                flags.append("New Moon Proximity (Moon Asta)")
            elif cp in ("Mercury", "Jupiter", "Venus", "Saturn", "Mars"):
                flags.append(f"{cp} Combust (Asta)")
        basis.append(
            f"Combust (Asta) near Sun: {', '.join(combust_planets)} — temper expectations "
            "and avoid rushing decisions linked to these planets."
        )

    if moon_shift:
        flags.append(f"Moon Shifts at {moon_shift['time_ist']}")
        basis.append(
            f"Moon shifts from {moon_shift['from_rashi']} to {moon_shift['to_rashi']} "
            f"at {moon_shift['time_ist']} — pace changes between morning and evening."
        )

    return flags, basis[:8], vedha_status, dignities


def _compute_scores(
    transits: List[TransitSummary],
    period_type: HoroscopePeriod,
    rashi_index: int,
    ref_date: date,
    combust_planets: Optional[List[str]] = None,
) -> Dict[str, int]:
    """Compute 100% deterministic Vedic Gochar scores with zero random drift.

    Uses classical benefic/malefic houses from Moon sign, Parashari Vedha
    obstruction, planetary sign dignity, combustion (Asta), Chandrashtama,
    Sade Sati, and Dhaiya.
    """
    del ref_date  # strictly driven by actual astronomical positions, zero hash jitter
    by_planet = {t.planet: t for t in transits}
    combust_set = set(combust_planets or [])
    _, _, vedha_status, dignities = _analyze_gochar_factors(
        transits, rashi_index, combust_planets=combust_planets
    )

    moon_h = by_planet["Moon"].house_from_sign
    sat_h = by_planet["Saturn"].house_from_sign
    jup_h = by_planet["Jupiter"].house_from_sign
    sun_h = by_planet["Sun"].house_from_sign
    mer_h = by_planet["Mercury"].house_from_sign

    # Period-specific planetary emphasis (strictly classical astronomy)
    if period_type == "daily":
        period_boost = 7 if moon_h in _BENEFIC_HOUSES["Moon"] else (-9 if moon_h == 8 else -3)
    elif period_type == "weekly":
        period_boost = 5 if mer_h in _BENEFIC_HOUSES["Mercury"] else -2
        if moon_h == 8:
            period_boost -= 4
    elif period_type == "monthly":
        period_boost = 6 if sun_h in _BENEFIC_HOUSES["Sun"] else -3
        if sun_h in vedha_status:
            period_boost -= 3
    else:
        period_boost = (8 if jup_h in _BENEFIC_HOUSES["Jupiter"] else -3) + (
            6 if sat_h in _BENEFIC_HOUSES["Saturn"] else (-6 if sat_h in (1, 4, 8, 12) else -1)
        )
        if jup_h in vedha_status:
            period_boost -= 3

    scores: Dict[str, int] = {}
    for domain, (drivers, good_houses) in _DOMAIN_DRIVERS.items():
        pts = 62 + period_boost
        for idx, planet in enumerate(drivers):
            t = by_planet[planet]
            weight = 6 if idx == 0 else (4 if idx == 1 else 3)
            if t.house_from_sign in _BENEFIC_HOUSES[planet]:
                # Classical Vedha reduces benefic transit yield by ~50%
                pts += weight // 2 if planet in vedha_status else weight
            elif t.house_from_sign in (8, 12):
                pts -= weight
            if t.house_from_sign in good_houses:
                pts += 2

            # Apply real planetary dignity (exalted / own / debilitated)
            dig = dignities.get(planet)
            if dig in _SIGN_DIGNITY_POINTS:
                pts += _SIGN_DIGNITY_POINTS[dig][0]

            # Retrograde nuance (strong effort/delays in fast/outer motion)
            if t.retrograde and planet not in ("Rahu", "Ketu"):
                pts -= 1
            # Combustion (Asta) modestly lowers planetary yield
            if planet in combust_set:
                pts -= 2

        # Specific classical domain modifiers
        if domain == "health" and moon_h == 8:
            pts -= 6  # Chandrashtama impacts health/stamina
        if domain == "career" and sat_h in (1, 8, 12):
            pts -= 3  # Sade Sati / Ashtama Shani adds workload & patience requirement
        if domain == "love" and by_planet["Venus"].house_from_sign in _BENEFIC_HOUSES["Venus"]:
            pts += 2

        scores[domain] = max(42, min(95, pts))

    scores["overall"] = round(sum(scores.values()) / 4)
    return scores


def _compute_lucky(
    rashi_index: int,
    period_type: HoroscopePeriod,
    ref_date: date,
    overall_score: int,
    auspicious_override: Optional[str] = None,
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
        auspicious = auspicious_override or _AUSPICIOUS_WINDOW_BY_DAY[ref_date.weekday()]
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
    combust_planets: Optional[List[str]] = None,
    moon_shift: Optional[Dict[str, str]] = None,
) -> HoroscopePrediction:
    sa, en = kundali_service.RASHIS[rashi_index]
    by_planet = {t.planet: t for t in transits}
    special_flags, basis_notes, _, _ = _analyze_gochar_factors(
        transits, rashi_index, combust_planets=combust_planets, moon_shift=moon_shift
    )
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
        if moon_shift:
            focus_note += (
                f" Notice a shift from {moon_shift['from_rashi']} to "
                f"{moon_shift['to_rashi']} around {moon_shift['time_ist']}."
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
    outlook_phrase = (
        "An excellent"
        if scores["overall"] >= 82
        else "A favorable"
        if scores["overall"] >= 70
        else "A balanced"
        if scores["overall"] >= 58
        else "A cautious"
    )
    overview = (
        f"{outlook_phrase} {period_type} outlook for {en} ({sa}). "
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
        special_flags=special_flags,
        basis_notes=basis_notes,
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
    combust_planets: Optional[List[str]] = None,
    moon_shift: Optional[Dict[str, str]] = None,
    panchang_ctx: Optional[Dict[str, str]] = None,
) -> Tuple[HoroscopePrediction, bool]:
    """Generate prediction via Gemini with hard timeout, returning (prediction, is_transient_fb)."""
    settings = get_settings()
    if not settings.gemini_api_key:
        return (
            _build_builtin_prediction(
                rashi_index,
                period_type,
                ref_date,
                transits,
                scores,
                lucky,
                combust_planets=combust_planets,
                moon_shift=moon_shift,
            ),
            False,
        )

    sa, en = kundali_service.RASHIS[rashi_index]
    special_flags, basis_notes, _, _ = _analyze_gochar_factors(
        transits, rashi_index, combust_planets=combust_planets, moon_shift=moon_shift
    )
    transit_summary = [t.model_dump() for t in transits]
    panchang_block = (
        f"Verified Daily Panchang (Ahmedabad / IST reference): {json.dumps(panchang_ctx)}\n"
        if panchang_ctx
        else ""
    )
    moon_shift_line = (
        f"Mid-day Moon Rashi Transition: {json.dumps(moon_shift)}\n"
        if moon_shift
        else ""
    )
    prompt = (
        f"You are an expert Vedic astrologer writing a strictly grounded {period_type} horoscope "
        f"for {sa} ({en}) Moon Sign (Rashi) for {date_label}.\n"
        f"Current sidereal Gochar transits (EXACT Swiss Ephemeris positions):\n"
        f"{json.dumps(transit_summary, indent=2)}\n"
        f"{panchang_block}"
        f"{moon_shift_line}"
        f"Verified Classical Astrological Flags (Chandrashtama / Sade Sati / Dhaiya / "
        f"Dignity / Combustion Asta): {json.dumps(special_flags)}\n"
        f"Verified Astrological Basis (Vedha, Asta & house activations): "
        f"{json.dumps(basis_notes)}\n"
        f"Pre-computed domain scores (match this tone strictly): {json.dumps(scores)}\n"
        f"Lucky color: {lucky.color_name}, Lucky number: {lucky.number}, "
        f"Auspicious window: {lucky.auspicious_time}, Ruling planet: {lucky.ruling_planet}\n\n"
        "Score-to-Tone Rubric (must match scores consistently):\n"
        "- 82–95: confident, high-momentum, auspicious for action\n"
        "- 70–81: steady, supportive, constructive progress\n"
        "- 58–69: balanced, practical, focus on routine & clarity\n"
        "- Below 58: cautious, patient, prioritize rest & avoid impulsive risks\n\n"
        "Strict Grounding Rules:\n"
        "- Base EVERY insight ONLY on the verified transits, Panchang, flags, and scores above. "
        "NEVER invent planetary positions, eclipses, or events not present in the JSON.\n"
        "- If Chandrashtama, Sade Sati, Dhaiya, or Combustion (Asta) is listed in flags, reflect "
        "its practical theme constructively (patience, steady routine, avoiding hasty risks).\n"
        "- If Mid-day Moon Rashi Transition is present, mention the shift between morning and "
        "evening energy naturally.\n"
        "- When Daily Panchang is provided, align timing guidance with the auspicious window and "
        "advise avoiding key decisions during Rahu Kaal.\n"
        "- Write in warm, natural everyday English with ZERO markdown ('**' or '#').\n"
        "- Keep 'mood' very short (2-3 words max, e.g. 'Calm & Focused').\n"
        "- Avoid raw Sanskrit jargon inside the advice. Keep each category 1-2 crisp sentences."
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
                    special_flags=special_flags,
                    basis_notes=basis_notes,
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
            rashi_index,
            period_type,
            ref_date,
            transits,
            scores,
            lucky,
            fallback_reason=reason,
            combust_planets=combust_planets,
            moon_shift=moon_shift,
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
        if row is not None and (row.prediction_json or {}).get("basis_notes"):
            _METRICS["db_hits"] += 1
            resp = _row_to_response(row, date_label=date_label, cached=True)
            _mem_set(cache_key, resp, _MEMORY_TTL_SECONDS)
            await shared_cache.set_json(r_key, resp.model_dump(mode="json"), _REDIS_TTL_SECONDS)
            return resp

        # Cache miss: compute sky once (offloaded thread) + generate prediction with timeout
        _METRICS["cache_misses"] += 1
        sky = await asyncio.to_thread(_compute_sky_positions, ref_date, norm_ayanamsa)
        sky_details = await asyncio.to_thread(_compute_sky_details, ref_date, norm_ayanamsa)
        combust_planets = sky_details["combust"]  # type: ignore[assignment]
        moon_shift = sky_details["moon_shift"] if period_type == "daily" else None  # type: ignore[assignment]
        panchang_ctx = (
            await asyncio.to_thread(_get_daily_panchang_context, ref_date, norm_ayanamsa)
            if period_type == "daily"
            else None
        )
        transits = _build_transits_for_sign(sky, rashi_index)
        scores = _compute_scores(
            transits,
            period_type,
            rashi_index,
            ref_date,
            combust_planets=combust_planets,  # type: ignore[arg-type]
        )
        lucky = _compute_lucky(
            rashi_index,
            period_type,
            ref_date,
            scores["overall"],
            auspicious_override=panchang_ctx["auspicious_window"] if panchang_ctx else None,
        )
        prediction, is_transient_fb = await _generate_prediction(
            rashi_index,
            period_type,
            date_label,
            ref_date,
            transits,
            scores,
            lucky,
            combust_planets=combust_planets,  # type: ignore[arg-type]
            moon_shift=moon_shift,  # type: ignore[arg-type]
            panchang_ctx=panchang_ctx,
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

        # Update existing pre-v2 DB row cleanly if present; otherwise insert new row
        if row is not None:
            row.transits_json = {"items": [t.model_dump() for t in transits]}
            row.prediction_json = prediction.model_dump(mode="json")
            row.generated_by = prediction.generated_by
            await db.commit()
            await db.refresh(row)
            resp = _row_to_response(row, date_label=date_label, cached=False)
        else:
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
    sky_details = await asyncio.to_thread(_compute_sky_details, ref_date, norm_ayanamsa)
    combust_planets = sky_details["combust"]  # type: ignore[assignment]
    moon_shift = sky_details["moon_shift"] if period_type == "daily" else None  # type: ignore[assignment]
    panchang_ctx = (
        await asyncio.to_thread(_get_daily_panchang_context, ref_date, norm_ayanamsa)
        if period_type == "daily"
        else None
    )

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
        if row is not None and (row.prediction_json or {}).get("basis_notes"):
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
        scores = _compute_scores(
            transits,
            period_type,
            idx,
            ref_date,
            combust_planets=combust_planets,  # type: ignore[arg-type]
        )
        lucky = _compute_lucky(
            idx,
            period_type,
            ref_date,
            scores["overall"],
            auspicious_override=panchang_ctx["auspicious_window"] if panchang_ctx else None,
        )
        pred = _build_builtin_prediction(
            idx,
            period_type,
            ref_date,
            transits,
            scores,
            lucky,
            combust_planets=combust_planets,  # type: ignore[arg-type]
            moon_shift=moon_shift,  # type: ignore[arg-type]
        )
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
