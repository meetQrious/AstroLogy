import asyncio
from collections import Counter, OrderedDict
from datetime import date, timedelta
from typing import Dict, List, Optional, Tuple
from uuid import UUID

import swisseph as swe
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.astro_tools import (
    CoreNumberDetail,
    DoshaItem,
    DoshaYogaScanResponse,
    GenderOption,
    LoShuCell,
    LoShuPlane,
    NameNumerologyResult,
    NumberInsight,
    NumerologyRequest,
    NumerologyResponse,
    PersonalTransitItem,
    PhaseKind,
    PhaseStatus,
    SadeSatiCycle,
    SadeSatiReportResponse,
    SaturnPhaseItem,
    YogaItem,
)
from app.schemas.kundali import KundaliChartData, PlanetPosition
from app.services import (
    birth_profile_service,
    kundali_match_service,
    kundali_service,
    vedic_analysis,
)
from app.services.astro_tools_data import (
    CHALDEAN_MAP,
    KAAL_SARP_TYPES,
    LO_SHU_LAYOUT,
    LO_SHU_PLANES,
    MISSING_NUMBER_MEANINGS,
    NUMBER_COMPATIBILITY,
    NUMBER_PLANET,
    NUMBER_TRAITS,
    PYTHAGOREAN_MAP,
    REPEATED_NUMBER_MEANINGS,
)
from app.services.horoscope_cache_backend import shared_cache
from app.services.horoscope_service import _SWE_LOCK

_L1_CACHE: "OrderedDict[str, dict]" = OrderedDict()
_L1_MAX = 128
_SADE_SATI_TTL = 24 * 3600


def _l1_get(key: str) -> Optional[dict]:
    val = _L1_CACHE.get(key)
    if val is not None:
        _L1_CACHE.move_to_end(key)
    return val


def _l1_set(key: str, val: dict) -> None:
    _L1_CACHE[key] = val
    _L1_CACHE.move_to_end(key)
    while len(_L1_CACHE) > _L1_MAX:
        _L1_CACHE.popitem(last=False)


def _calc_chart_safe(profile) -> KundaliChartData:
    with _SWE_LOCK:
        return kundali_service.calculate_kundali(
            birth_date=profile.birth_date,
            birth_time=profile.birth_time,
            place_name=profile.place_name,
            latitude=profile.latitude,
            longitude=profile.longitude,
            timezone_offset=profile.timezone_offset,
            ayanamsa=profile.ayanamsa,
        )


def _months_between(start: date, end: date) -> int:
    return max(1, round((end - start).days / 30.44))


def _phase_status(start: date, end: date, today: date) -> PhaseStatus:
    if end < today:
        return "past"
    if start > today:
        return "upcoming"
    return "active"


def _saturn_rashi_on(target_date: date, sid_flag: int) -> int:
    jd = swe.julday(target_date.year, target_date.month, target_date.day, 12.0)
    xx, _ = swe.calc_ut(jd, swe.SATURN, sid_flag | swe.FLG_SWIEPH)
    return int((xx[0] % 360.0) // 30.0) % 12


def _find_ingress_date(lo: date, hi: date, start_rashi: int, sid_flag: int) -> date:
    """Binary-search exact calendar day Saturn exits start_rashi."""
    while (hi - lo).days > 1:
        mid = lo + timedelta(days=(hi - lo).days // 2)
        if _saturn_rashi_on(mid, sid_flag) == start_rashi:
            lo = mid
        else:
            hi = mid
    return hi


def _scan_saturn_segments(
    birth_date: date,
    years: int,
    sid_flag: int,
) -> List[Tuple[int, date, date]]:
    """Scan Saturn's sidereal Rashi segments over N years, smoothing tiny retrograde dips."""
    end_limit = date(birth_date.year + years, birth_date.month, min(birth_date.day, 28))
    raw_segments: List[Tuple[int, date, date]] = []

    cur_date = birth_date
    cur_rashi = _saturn_rashi_on(cur_date, sid_flag)
    seg_start = cur_date

    step = timedelta(days=15)
    while cur_date < end_limit:
        next_date = min(cur_date + step, end_limit)
        next_rashi = _saturn_rashi_on(next_date, sid_flag)
        if next_rashi != cur_rashi:
            ingress = _find_ingress_date(cur_date, next_date, cur_rashi, sid_flag)
            raw_segments.append((cur_rashi, seg_start, ingress - timedelta(days=1)))
            seg_start = ingress
            cur_rashi = next_rashi
        cur_date = next_date
    raw_segments.append((cur_rashi, seg_start, end_limit))

    # Merge brief (<200 day) retrograde bounce-backs when the same sign dominates adjacent spans
    merged: List[Tuple[int, date, date]] = []
    for seg in raw_segments:
        if (
            len(merged) >= 2
            and merged[-2][0] == seg[0]
            and (merged[-1][2] - merged[-1][1]).days < 200
        ):
            prev_r, prev_s, _ = merged[-2]
            merged[-2] = (prev_r, prev_s, seg[2])
            merged.pop()
        elif merged and merged[-1][0] == seg[0]:
            merged[-1] = (seg[0], merged[-1][1], seg[2])
        else:
            merged.append(seg)
    return merged


def _build_phase_item(
    kind: PhaseKind,
    saturn_rashi: int,
    house_from_moon: int,
    start: date,
    end: date,
    today: date,
) -> SaturnPhaseItem:
    sa, en = kundali_service.RASHIS[saturn_rashi]
    labels = {
        "rising": "Rising Phase (1st)",
        "peak": "Peak Phase (2nd)",
        "setting": "Setting Phase (3rd)",
        "dhaiya_4": "Ardhashtama Dhaiya (4th)",
        "dhaiya_8": "Ashtama Shani (8th)",
    }
    guidance = {
        "rising": (
            "Saturn enters your 12th house from Moon — focus on disciplined spending, "
            "rest, and releasing old habits."
        ),
        "peak": (
            "Saturn crosses over your natal Moon — demands patience, honest effort, "
            "and calm emotional boundaries."
        ),
        "setting": (
            "Saturn moves through your 2nd house from Moon — steady financial habits "
            "and measured speech turn lessons into stability."
        ),
        "dhaiya_4": (
            "2.5-year phase over your 4th house from Moon — prioritize home peace, "
            "work–life balance, and patience with property/career shifts."
        ),
        "dhaiya_8": (
            "2.5-year Ashtama Shani phase — avoid risky shortcuts, prioritize health, "
            "and stay methodical during unexpected changes."
        ),
    }
    return SaturnPhaseItem(
        kind=kind,
        label=labels[kind],
        saturn_sign=f"{sa} ({en})",
        house_from_moon=house_from_moon,
        start_date=start,
        end_date=end,
        duration_months=_months_between(start, end),
        status=_phase_status(start, end, today),
        guidance=guidance[kind],
    )


def _compute_sade_sati_sync(
    profile_id: UUID,
    profile_name: str,
    birth_date: date,
    chart: KundaliChartData,
    today: date,
) -> SadeSatiReportResponse:
    moon = next(p for p in chart.planets if p.name == "Moon")
    moon_rashi = moon.rashi_index
    lagna_rashi = chart.lagna.rashi_index

    with _SWE_LOCK:
        sid_flag = kundali_service._configure_ayanamsa(chart.ayanamsa)
        segments = _scan_saturn_segments(birth_date, 90, sid_flag)

        jd_now = swe.julday(today.year, today.month, today.day, 12.0)
        flags = sid_flag | swe.FLG_SWIEPH | swe.FLG_SPEED
        live_planets: List[Tuple[str, int, bool]] = []
        rahu_lon = 0.0
        for name, _sa, body_id in kundali_service.PLANET_SPECS:
            xx, _ = swe.calc_ut(jd_now, body_id, flags)
            lon = xx[0] % 360.0
            retro = name == "Rahu" or xx[3] < 0.0
            if name == "Rahu":
                rahu_lon = lon
            live_planets.append((name, int(lon // 30.0) % 12, retro))
        live_planets.append(("Ketu", int(((rahu_lon + 180.0) % 360.0) // 30.0) % 12, True))

    # Build Sade Sati Cycles (12 -> 1 -> 2 from Moon) & Dhaiya (4 / 8 from Moon)
    cycles: List[SadeSatiCycle] = []
    dhaiyas: List[SaturnPhaseItem] = []
    current_group: List[SaturnPhaseItem] = []

    def _flush_group() -> None:
        if not current_group:
            return
        c_start = current_group[0].start_date
        c_end = current_group[-1].end_date
        cycles.append(
            SadeSatiCycle(
                cycle_number=len(cycles) + 1,
                start_date=c_start,
                end_date=c_end,
                status=_phase_status(c_start, c_end, today),
                phases=list(current_group),
            )
        )
        current_group.clear()

    for rashi, s_dt, e_dt in segments:
        h_moon = ((rashi - moon_rashi) % 12) + 1
        if h_moon in (12, 1, 2):
            kind: PhaseKind = "rising" if h_moon == 12 else ("peak" if h_moon == 1 else "setting")
            current_group.append(_build_phase_item(kind, rashi, h_moon, s_dt, e_dt, today))
        else:
            _flush_group()
            if h_moon == 4:
                dhaiyas.append(_build_phase_item("dhaiya_4", rashi, 4, s_dt, e_dt, today))
            elif h_moon == 8:
                dhaiyas.append(_build_phase_item("dhaiya_8", rashi, 8, s_dt, e_dt, today))
    _flush_group()

    # Live transits vs Natal Lagna & Moon
    by_name = {n: (r, ret) for n, r, ret in live_planets}
    sat_r, sat_retro = by_name["Saturn"]
    jup_r, _ = by_name["Jupiter"]
    sat_sa, sat_en = kundali_service.RASHIS[sat_r]
    jup_sa, jup_en = kundali_service.RASHIS[jup_r]

    sat_h_lagna = ((sat_r - lagna_rashi) % 12) + 1
    jup_h_lagna = ((jup_r - lagna_rashi) % 12) + 1
    jup_active = {((jup_h_lagna - 1 + off - 1) % 12) + 1 for off in (1, 5, 7, 9)}
    sat_active = {((sat_h_lagna - 1 + off - 1) % 12) + 1 for off in (1, 3, 7, 10)}
    double_transit = sorted(jup_active & sat_active)

    benefic_from_moon = {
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
    house_themes = {
        1: "self & vitality",
        2: "wealth & speech",
        3: "courage & skills",
        4: "home & peace",
        5: "learning & romance",
        6: "work & health",
        7: "marriage & partners",
        8: "change & hidden matters",
        9: "luck & mentors",
        10: "career & status",
        11: "gains & network",
        12: "rest & foreign travel",
    }

    personal_transits: List[PersonalTransitItem] = []
    for name, rashi, retro in live_planets:
        sa, en = kundali_service.RASHIS[rashi]
        h_lagna = ((rashi - lagna_rashi) % 12) + 1
        h_moon = ((rashi - moon_rashi) % 12) + 1
        dig = (
            None
            if name in ("Rahu", "Ketu")
            else vedic_analysis._planet_dignity_label(name, rashi)
        )
        if h_moon in benefic_from_moon[name]:
            mood = "supportive"
        elif h_moon in (8, 12) or (name == "Saturn" and h_moon in (1, 4, 8, 12)):
            mood = "caution"
        else:
            mood = "neutral"
        note = (
            f"Activates {house_themes[h_lagna]} (H{h_lagna} from Lagna, H{h_moon} from Moon)"
            + (f" — {dig}" if dig else "")
            + "."
        )
        personal_transits.append(
            PersonalTransitItem(
                planet=name,
                current_sign=f"{sa} ({en})",
                house_from_lagna=h_lagna,
                house_from_moon=h_moon,
                retrograde=retro,
                dignity=dig,
                mood=mood,  # type: ignore[arg-type]
                note=note,
            )
        )

    # Determine today's active Sade Sati / Dhaiya status
    active_ss = next(
        (p for c in cycles for p in c.phases if p.status == "active"),
        None,
    )
    active_dh = next((p for p in dhaiyas if p.status == "active"), None)
    if active_ss is not None:
        cur_status = "sade_sati"
        cur_label = f"Sade Sati Active — {active_ss.label}"
        cur_summary = (
            f"Saturn is transiting {active_ss.saturn_sign} (House {active_ss.house_from_moon} "
            f"from your {moon.rashi_name} Moon). {active_ss.guidance}"
        )
        cur_phase = active_ss
    elif active_dh is not None:
        cur_status = "dhaiya"
        cur_label = f"Dhaiya Active — {active_dh.label}"
        cur_summary = (
            f"Saturn is transiting {active_dh.saturn_sign} (House {active_dh.house_from_moon} "
            f"from your {moon.rashi_name} Moon). {active_dh.guidance}"
        )
        cur_phase = active_dh
    else:
        cur_status = "none"
        cur_label = "No Sade Sati or Dhaiya Active"
        next_up = next(
            (p for c in cycles for p in c.phases if p.status == "upcoming"),
            None,
        )
        cur_summary = (
            f"Saturn is currently in {sat_sa} ({sat_en}), a neutral/supportive house from your "
            f"{moon.rashi_name} Moon."
            + (
                f" Next Sade Sati phase begins on {next_up.start_date.strftime('%d-%m-%Y')}."
                if next_up
                else ""
            )
        )
        cur_phase = None

    return SadeSatiReportResponse(
        profile_id=profile_id,
        profile_name=profile_name,
        birth_date=birth_date,
        moon_rashi=moon.rashi_name,
        lagna_rashi=chart.lagna.rashi_name,
        ayanamsa=chart.ayanamsa,
        as_of_date=today,
        current_status=cur_status,  # type: ignore[arg-type]
        current_label=cur_label,
        current_summary=cur_summary,
        current_phase=cur_phase,
        saturn_current_sign=f"{sat_sa} ({sat_en})",
        saturn_retrograde=sat_retro,
        jupiter_current_sign=f"{jup_sa} ({jup_en})",
        double_transit_houses_from_lagna=double_transit,
        cycles=cycles,
        dhaiya_periods=dhaiyas,
        personal_transits=personal_transits,
    )


async def get_sade_sati_report(
    db: AsyncSession,
    user_id: UUID,
    profile_id: UUID,
) -> SadeSatiReportResponse:
    profile = await birth_profile_service.get_birth_profile(db, user_id, profile_id)
    today = date.today()
    key = (
        f"tools:v1:sadesati:{profile.id}:{profile.birth_date}:"
        f"{profile.birth_time}:{profile.ayanamsa}:{today.isoformat()}"
    )

    hit = _l1_get(key)
    if hit is not None:
        return SadeSatiReportResponse.model_validate(hit).model_copy(update={"cached": True})

    r_hit = await shared_cache.get_json(key)
    if r_hit is not None:
        _l1_set(key, r_hit)
        return SadeSatiReportResponse.model_validate(r_hit).model_copy(update={"cached": True})

    chart = await asyncio.to_thread(_calc_chart_safe, profile)
    resp = await asyncio.to_thread(
        _compute_sade_sati_sync, profile.id, profile.name, profile.birth_date, chart, today
    )
    payload = resp.model_dump(mode="json")
    _l1_set(key, payload)
    await shared_cache.set_json(key, payload, _SADE_SATI_TTL)
    return resp


# ── Feature 2: Dosha & Yoga Scanner ─────────────────────────────────────────


def _planet_map(chart: KundaliChartData) -> Dict[str, PlanetPosition]:
    return {p.name: p for p in chart.planets}


def _scan_doshas_and_yogas(
    profile_id: UUID,
    profile_name: str,
    chart: KundaliChartData,
) -> DoshaYogaScanResponse:
    pm = _planet_map(chart)
    aspects = vedic_analysis.compute_house_aspects(chart.planets)
    sun, moon, mars = pm["Sun"], pm["Moon"], pm["Mars"]
    mercury, jupiter, venus = pm["Mercury"], pm["Jupiter"], pm["Venus"]
    saturn, rahu, ketu = pm["Saturn"], pm["Rahu"], pm["Ketu"]

    doshas: List[DoshaItem] = []

    # 1. Mangal (Manglik) Dosha (reuses matching rule parity)
    manglik = kundali_match_service._evaluate_manglik(chart)
    doshas.append(
        DoshaItem(
            key="mangal",
            name="Mangal (Manglik) Dosha",
            present=manglik.is_manglik,
            cancelled=manglik.is_cancelled,
            severity=(
                "none"
                if not manglik.is_manglik
                else ("low" if manglik.is_cancelled else "moderate")
            ),
            subtype=manglik.status if manglik.is_manglik else None,
            houses_involved=[manglik.mars_house_from_lagna],
            planets_involved=["Mars"],
            meaning=(
                f"Mars sits in House {manglik.mars_house_from_lagna} from Lagna "
                f"({manglik.mars_rashi}). "
                + (
                    "Brings passionate energy in partnerships; best balanced with patience "
                    "and partner chart matching."
                    if manglik.is_manglik
                    else "No classical Mangal Dosha is formed from Lagna."
                )
            ),
            cancellation_reason="; ".join(manglik.cancellations) if manglik.cancellations else None,
            remedies=(
                [
                    "Practice calm communication around disagreements.",
                    "Chant Hanuman Chalisa on Tuesdays and offer red lentils/sweets.",
                ]
                if manglik.is_manglik and not manglik.is_cancelled
                else []
            ),
        )
    )

    # 2. Kaal Sarp Dosha (all 7 planets hemmed between Rahu and Ketu)
    seven = [sun, moon, mars, mercury, jupiter, venus, saturn]
    arcs = [((p.longitude - rahu.longitude) % 360.0) for p in seven]
    in_first = sum(1 for a in arcs if 0.0 <= a <= 180.0)
    in_second = sum(1 for a in arcs if 180.0 <= a <= 360.0)
    ks_full = in_first == 7 or in_second == 7
    ks_partial = not ks_full and (in_first == 6 or in_second == 6)
    ks_type = KAAL_SARP_TYPES.get(rahu.house, "Kaal Sarp") if (ks_full or ks_partial) else None
    doshas.append(
        DoshaItem(
            key="kaal_sarp",
            name="Kaal Sarp Dosha",
            present=ks_full or ks_partial,
            cancelled=False,
            severity="high" if ks_full else ("low" if ks_partial else "none"),
            subtype=f"{ks_type} ({'Full' if ks_full else 'Partial'})" if ks_type else None,
            houses_involved=[rahu.house, ketu.house],
            planets_involved=["Rahu", "Ketu"],
            meaning=(
                f"All 7 planets lie on one side of the Rahu–Ketu axis "
                f"(Rahu in House {rahu.house}). "
                "Creates intense focus and sudden rises/delays."
                if ks_full
                else (
                    "6 of 7 planets lie on one side of the Rahu–Ketu axis — only a mild "
                    "partial pattern."
                    if ks_partial
                    else "Planets are balanced on both sides of the Rahu–Ketu axis."
                )
            ),
            remedies=(
                [
                    "Offer Monday prayers to Lord Shiva (Om Namah Shivaya).",
                    "Maintain disciplined routines and avoid impulsive major risks.",
                ]
                if ks_full or ks_partial
                else []
            ),
        )
    )

    # 3. Pitra Dosha (Sun/9th house/9th lord afflicted by Rahu/Ketu/Saturn)
    h9 = next(h for h in chart.houses if h.house_number == 9)
    lord9 = vedic_analysis.RASHI_LORDS[h9.rashi_index]
    l9_pos = pm[lord9]
    pitra_reasons: List[str] = []
    if sun.house in (rahu.house, ketu.house):
        pitra_reasons.append("Sun joins Rahu/Ketu")
    if l9_pos.house in (rahu.house, ketu.house):
        pitra_reasons.append(f"9th lord {lord9} joins Rahu/Ketu")
    if any(p.rstrip("*") in ("Rahu", "Ketu", "Saturn") for p in h9.planets):
        pitra_reasons.append("Malefic planet occupies House 9")
    pitra_present = bool(pitra_reasons)
    pitra_cancelled = pitra_present and (
        "Jupiter" in aspects.get(9, []) or jupiter.house == 9 or jupiter.house == sun.house
    )
    doshas.append(
        DoshaItem(
            key="pitra",
            name="Pitra Dosha",
            present=pitra_present,
            cancelled=pitra_cancelled,
            severity="none" if not pitra_present else ("low" if pitra_cancelled else "moderate"),
            houses_involved=[9, sun.house] if pitra_present else [],
            planets_involved=["Sun", "Rahu", "Saturn"] if pitra_present else [],
            meaning=(
                f"Detected because {', '.join(pitra_reasons)}. Traditionally highlights "
                "ancestral duties, patience with authority, and honoring elders."
                if pitra_present
                else "No significant Pitra Dosha indicators in House 9 or with the Sun."
            ),
            cancellation_reason=(
                "Softened by Jupiter's protective link to the 9th house or Sun."
                if pitra_cancelled
                else None
            ),
            remedies=(
                [
                    "Offer water to the morning Sun (Arghya) and respect elders/mentors.",
                    "Perform charity/food donation on Amavasya days.",
                ]
                if pitra_present and not pitra_cancelled
                else []
            ),
        )
    )

    # 4. Guru Chandal Dosha (Jupiter conjunct Rahu or Ketu)
    gc_node = (
        "Rahu"
        if jupiter.house == rahu.house
        else ("Ketu" if jupiter.house == ketu.house else None)
    )
    gc_present = gc_node is not None
    gc_dig = vedic_analysis._planet_dignity_label("Jupiter", jupiter.rashi_index)
    gc_cancelled = gc_present and gc_dig in ("own sign", "exalted")
    doshas.append(
        DoshaItem(
            key="guru_chandal",
            name="Guru Chandal Dosha",
            present=gc_present,
            cancelled=gc_cancelled,
            severity="none" if not gc_present else ("low" if gc_cancelled else "moderate"),
            houses_involved=[jupiter.house] if gc_present else [],
            planets_involved=["Jupiter", gc_node] if gc_node else [],
            meaning=(
                f"Jupiter sits with {gc_node} in House {jupiter.house}. Can bring unconventional "
                "beliefs, strong ambition, and questioning of traditional paths."
                if gc_present
                else "Jupiter is free from direct Rahu/Ketu conjunction."
            ),
            cancellation_reason=(
                f"Neutralized as Jupiter is strong ({gc_dig}) in {jupiter.rashi_name}."
                if gc_cancelled
                else None
            ),
            remedies=(
                [
                    "Honor teachers/mentors and keep ethics central in decisions.",
                    "Read spiritual or philosophical texts on Thursdays.",
                ]
                if gc_present and not gc_cancelled
                else []
            ),
        )
    )

    # 5. Kemadruma Dosha (no planet except Sun/Rahu/Ketu in 2nd or 12th from Moon)
    h2_moon = (moon.rashi_index + 1) % 12
    h12_moon = (moon.rashi_index - 1) % 12
    flanking = [
        p.name
        for p in (mars, mercury, jupiter, venus, saturn)
        if p.rashi_index in (h2_moon, h12_moon)
    ]
    kem_present = len(flanking) == 0
    kendra_from_moon = any(
        (((p.rashi_index - moon.rashi_index) % 12) + 1) in (1, 4, 7, 10)
        for p in (mars, mercury, jupiter, venus, saturn)
    )
    kendra_from_lagna = any(
        p.house in (1, 4, 7, 10) for p in (mars, mercury, jupiter, venus, saturn)
    )
    kem_cancelled = kem_present and (kendra_from_moon or kendra_from_lagna)
    doshas.append(
        DoshaItem(
            key="kemadruma",
            name="Kemadruma Dosha",
            present=kem_present,
            cancelled=kem_cancelled,
            severity="none" if not kem_present else ("low" if kem_cancelled else "moderate"),
            houses_involved=[moon.house] if kem_present else [],
            planets_involved=["Moon"] if kem_present else [],
            meaning=(
                "No major planet flanks the Moon in 2nd/12th houses, occasionally creating "
                "feelings of solitude or emotional ups and downs."
                if kem_present
                else f"Moon is supported by {', '.join(flanking)} in adjacent houses."
            ),
            cancellation_reason=(
                "Kemadruma Bhanga applies: planets occupy Kendra houses from Moon/Lagna."
                if kem_cancelled
                else None
            ),
            remedies=(
                [
                    "Build strong emotional support habits and practice mindfulness.",
                    "Offer milk/water prayers on Mondays.",
                ]
                if kem_present and not kem_cancelled
                else []
            ),
        )
    )

    # 6. Grahan Dosha (Sun or Moon conjunct Rahu or Ketu)
    grahan_pairs: List[str] = []
    if sun.house in (rahu.house, ketu.house):
        grahan_pairs.append("Sun")
    if moon.house in (rahu.house, ketu.house):
        grahan_pairs.append("Moon")
    gr_present = bool(grahan_pairs)
    doshas.append(
        DoshaItem(
            key="grahan",
            name="Grahan Dosha",
            present=gr_present,
            cancelled=False,
            severity="moderate" if gr_present else "none",
            subtype=" + ".join(grahan_pairs) + " Eclipse Pattern" if gr_present else None,
            houses_involved=sorted({pm[p].house for p in grahan_pairs}),
            planets_involved=grahan_pairs + (["Rahu/Ketu"] if gr_present else []),
            meaning=(
                f"{' and '.join(grahan_pairs)} sit with Rahu/Ketu, creating amplified sensitivity "
                "around confidence, career focus, or emotions."
                if gr_present
                else "Neither Sun nor Moon is conjunct Rahu or Ketu."
            ),
            remedies=(
                [
                    "Maintain steady sleep and meditation habits to ground mental energy.",
                    "Offer light charity on eclipse days or Amavasya.",
                ]
                if gr_present
                else []
            ),
        )
    )

    # ── Auspicious Yogas ────────────────────────────────────────────────────
    yogas: List[YogaItem] = []

    if (((jupiter.rashi_index - moon.rashi_index) % 12) + 1) in (1, 4, 7, 10):
        j_dig = vedic_analysis._planet_dignity_label("Jupiter", jupiter.rashi_index)
        yogas.append(
            YogaItem(
                key="gajakesari",
                name="Gajakesari Yoga",
                category="wisdom",
                strength="strong" if j_dig in ("exalted", "own sign") else "moderate",
                houses_involved=sorted({moon.house, jupiter.house}),
                planets_involved=["Jupiter", "Moon"],
                meaning="Jupiter in a Kendra from Moon bestows wisdom, respect, and resilience.",
            )
        )

    if sun.house == mercury.house:
        yogas.append(
            YogaItem(
                key="budhaditya",
                name="Budhaditya Yoga",
                category="career",
                strength="strong" if sun.house in (1, 4, 5, 9, 10, 11) else "moderate",
                houses_involved=[sun.house],
                planets_involved=["Sun", "Mercury"],
                meaning=(
                    "Sun + Mercury conjunction sharpens intellect, speech, and analytical skill."
                ),
            )
        )

    mp_names = {
        "Mars": ("Ruchaka Mahapurusha Yoga", "power", "Courage, command, and executive drive."),
        "Mercury": (
            "Bhadra Mahapurusha Yoga",
            "career",
            "Brilliant intellect and business acumen.",
        ),
        "Jupiter": ("Hamsa Mahapurusha Yoga", "wisdom", "Dharma, wisdom, and natural goodwill."),
        "Venus": ("Malavya Mahapurusha Yoga", "wealth", "Charm, artistry, and material comfort."),
        "Saturn": ("Sasha Mahapurusha Yoga", "power", "Discipline, leadership, and endurance."),
    }
    for pname, (yname, ycat, ydesc) in mp_names.items():
        pos = pm[pname]
        if pos.house in (1, 4, 7, 10):
            dig = vedic_analysis._planet_dignity_label(pname, pos.rashi_index)
            if dig in ("own sign", "exalted"):
                yogas.append(
                    YogaItem(
                        key=f"mp_{pname.lower()}",
                        name=yname,
                        category=ycat,  # type: ignore[arg-type]
                        strength="strong",
                        houses_involved=[pos.house],
                        planets_involved=[pname],
                        meaning=f"{pname} is {dig} in Kendra House {pos.house}. {ydesc}",
                    )
                )

    h10 = next(h for h in chart.houses if h.house_number == 10)
    lord10 = vedic_analysis.RASHI_LORDS[h10.rashi_index]
    l10_pos = pm[lord10]
    if l9_pos.house == l10_pos.house or (l9_pos.house == 10 and l10_pos.house == 9):
        yogas.append(
            YogaItem(
                key="dharma_karma",
                name="Dharma-Karmadhipati Raj Yoga",
                category="career",
                strength="strong",
                houses_involved=sorted({l9_pos.house, l10_pos.house}),
                planets_involved=sorted({lord9, lord10}),
                meaning="9th and 10th lords unite — luck actively fuels career achievements.",
            )
        )

    # Dhana Yoga (connections between 2nd & 11th wealth lords or placed in wealth houses)
    h2 = next(h for h in chart.houses if h.house_number == 2)
    h11 = next(h for h in chart.houses if h.house_number == 11)
    l2 = vedic_analysis.RASHI_LORDS[h2.rashi_index]
    l11 = vedic_analysis.RASHI_LORDS[h11.rashi_index]
    if pm[l2].house == pm[l11].house or pm[l2].house == 11 or pm[l11].house == 2:
        yogas.append(
            YogaItem(
                key="dhana",
                name="Dhana Yoga",
                category="wealth",
                strength="strong" if pm[l2].house == pm[l11].house else "moderate",
                houses_involved=sorted({pm[l2].house, pm[l11].house}),
                planets_involved=sorted({l2, l11}),
                meaning="Wealth-house lords connect directly, supporting income & asset growth.",
            )
        )

    # Viparita Raj Yoga (lord of 6, 8, or 12 placed in 6, 8, or 12)
    vry_labels = {6: "Harsha Yoga", 8: "Sarala Yoga", 12: "Vimala Yoga"}
    for hnum in (6, 8, 12):
        h_info = next(h for h in chart.houses if h.house_number == hnum)
        lord = vedic_analysis.RASHI_LORDS[h_info.rashi_index]
        if pm[lord].house in (6, 8, 12) and pm[lord].house != hnum:
            yogas.append(
                YogaItem(
                    key=f"vry_{hnum}",
                    name=f"Viparita Raj Yoga ({vry_labels[hnum]})",
                    category="resilience",
                    strength="moderate",
                    houses_involved=[hnum, pm[lord].house],
                    planets_involved=[lord],
                    meaning=(
                        f"{lord} (lord of H{hnum}) sits in H{pm[lord].house} — turns obstacles "
                        "into unexpected breakthroughs over time."
                    ),
                )
            )

    if moon.house == mars.house or abs(moon.house - mars.house) == 6:
        yogas.append(
            YogaItem(
                key="chandra_mangala",
                name="Chandra-Mangala Yoga",
                category="wealth",
                strength="moderate",
                houses_involved=sorted({moon.house, mars.house}),
                planets_involved=["Moon", "Mars"],
                meaning="Strong financial initiative, determination, and enterprise drive.",
            )
        )

    # Neecha Bhanga check (debilitated planet in Kendra or linked to its sign lord)
    for p in (sun, moon, mars, mercury, jupiter, venus, saturn):
        if vedic_analysis._planet_dignity_label(p.name, p.rashi_index) == "debilitated":
            sign_lord = vedic_analysis.RASHI_LORDS[p.rashi_index]
            if (
                p.house in (1, 4, 7, 10)
                or pm[sign_lord].house in (1, 4, 7, 10)
                or pm[sign_lord].house == p.house
            ):
                yogas.append(
                    YogaItem(
                        key=f"nb_{p.name.lower()}",
                        name=f"Neecha Bhanga Raj Yoga ({p.name})",
                        category="resilience",
                        strength="strong",
                        houses_involved=[p.house],
                        planets_involved=sorted({p.name, sign_lord}),
                        meaning=(
                            f"Initial challenges with {p.name} transform into notable strength "
                            "and earned success after steady effort."
                        ),
                    )
                )

    active_doshas = sum(1 for d in doshas if d.present and not d.cancelled)
    cancelled_doshas = sum(1 for d in doshas if d.present and d.cancelled)
    highlights = [y.name for y in yogas[:3]]
    if active_doshas == 0:
        highlights.append("No uncancelled major Doshas active")

    return DoshaYogaScanResponse(
        profile_id=profile_id,
        profile_name=profile_name,
        lagna_rashi=chart.lagna.rashi_name,
        moon_rashi=moon.rashi_name,
        ayanamsa=chart.ayanamsa,
        active_yogas_count=len(yogas),
        active_doshas_count=active_doshas,
        cancelled_doshas_count=cancelled_doshas,
        highlights=highlights,
        doshas=doshas,
        yogas=yogas,
    )


async def get_dosha_yoga_scan(
    db: AsyncSession,
    user_id: UUID,
    profile_id: UUID,
) -> DoshaYogaScanResponse:
    profile = await birth_profile_service.get_birth_profile(db, user_id, profile_id)
    chart = await asyncio.to_thread(_calc_chart_safe, profile)
    return _scan_doshas_and_yogas(profile.id, profile.name, chart)


# ── Feature 3: Numerology Calculator (Moolank / Bhagyank / Lo Shu / Name) ──


def _reduce_digit(num: int) -> int:
    total = abs(num)
    while total > 9:
        total = sum(int(ch) for ch in str(total))
    return max(1, total)


def _core_detail(number: int, compound: Optional[int] = None) -> CoreNumberDetail:
    planet = NUMBER_PLANET[number]
    title, element, summary, strengths, colors, days = NUMBER_TRAITS[number]
    friendly, avoid = NUMBER_COMPATIBILITY[number]
    return CoreNumberDetail(
        number=number,
        compound=compound,
        planet=planet,
        title=title,
        element=element,
        summary=summary,
        strengths=strengths,
        lucky_colors=colors,
        lucky_days=days,
        friendly_numbers=friendly,
        avoid_numbers=avoid,
    )


def _compute_kua(year: int, gender: GenderOption) -> int:
    y_sum = _reduce_digit(sum(int(ch) for ch in str(year)))
    if gender == "male":
        val = 11 - y_sum
        kua = _reduce_digit(val)
        return 2 if kua == 5 else kua
    val = 4 + y_sum
    kua = _reduce_digit(val)
    return 8 if kua == 5 else kua


def _name_value(text: str, mapping: Dict[str, int]) -> Tuple[int, int]:
    compound = sum(mapping.get(ch, 0) for ch in text.upper() if ch.isalpha())
    if compound == 0:
        return 0, 1
    return compound, _reduce_digit(compound)


def _score_name_compatibility(
    name: str,
    moolank: int,
    bhagyank: int,
) -> NameNumerologyResult:
    ch_comp, ch_single = _name_value(name, CHALDEAN_MAP)
    py_comp, py_single = _name_value(name, PYTHAGOREAN_MAP)
    ch_planet = NUMBER_PLANET[ch_single]
    m_planet = NUMBER_PLANET[moolank]
    b_planet = NUMBER_PLANET[bhagyank]

    m_friendly, m_avoid = NUMBER_COMPATIBILITY[moolank]
    b_friendly, b_avoid = NUMBER_COMPATIBILITY[bhagyank]

    score = 62
    notes: List[str] = []
    if ch_single in m_friendly:
        score += 18
        notes.append(f"harmonizes with Moolank {moolank} ({m_planet})")
    elif ch_single in m_avoid:
        score -= 16
        notes.append(f"clashes gently with Moolank {moolank} ({m_planet})")

    if ch_single in b_friendly:
        score += 16
        notes.append(f"supports Bhagyank {bhagyank} ({b_planet})")
    elif ch_single in b_avoid:
        score -= 12
        notes.append(f"contrasts with Bhagyank {bhagyank} ({b_planet})")

    if ch_single == py_single:
        score += 4
        notes.append("Chaldean & Pythagorean numbers reinforce each other")

    score = max(30, min(98, score))
    if score >= 85:
        label = "Excellent"
    elif score >= 70:
        label = "Good"
    elif score >= 55:
        label = "Balanced"
    else:
        label = "Needs Care"

    detail = ", ".join(notes) if notes else "creates a neutral balanced vibration"
    summary = f"Chaldean {ch_comp} → {ch_single} ({ch_planet}): {detail}."
    return NameNumerologyResult(
        name=name.strip(),
        rank=1,
        chaldean_compound=ch_comp,
        chaldean_single=ch_single,
        chaldean_planet=ch_planet,
        pythagorean_compound=py_comp,
        pythagorean_single=py_single,
        harmony_score=score,
        compatibility_label=label,  # type: ignore[arg-type]
        summary=summary,
    )


def compute_numerology(
    subject_name: str,
    birth_date: date,
    gender: Optional[GenderOption] = None,
    include_kua: bool = True,
    full_name: Optional[str] = None,
    check_names: Optional[List[str]] = None,
    ref_year: Optional[int] = None,
) -> NumerologyResponse:
    """Compute Moolank, Bhagyank, Personal Year, Kua, 3x3 Lo Shu Grid & Name checks."""
    year_now = ref_year or date.today().year
    moolank_val = _reduce_digit(birth_date.day)
    full_sum = sum(int(ch) for ch in birth_date.strftime("%d%m%Y"))
    bhagyank_val = _reduce_digit(full_sum)
    py_sum = birth_date.day + birth_date.month + year_now
    personal_year_val = _reduce_digit(py_sum)

    kua_val: Optional[int] = None
    kua_planet: Optional[str] = None
    if include_kua and gender in ("male", "female"):
        kua_val = _compute_kua(birth_date.year, gender)
        kua_planet = NUMBER_PLANET[kua_val]

    # Moolank <-> Bhagyank compatibility
    m_friendly, m_avoid = NUMBER_COMPATIBILITY[moolank_val]
    if bhagyank_val in m_friendly:
        dc_rel = "Friendly"
        dc_score = 92 if moolank_val == bhagyank_val else 86
        dc_summary = (
            f"Moolank {moolank_val} ({NUMBER_PLANET[moolank_val]}) and Bhagyank {bhagyank_val} "
            f"({NUMBER_PLANET[bhagyank_val]}) work together smoothly — natural alignment between "
            "personality and life direction."
        )
    elif bhagyank_val in m_avoid:
        dc_rel = "Challenging"
        dc_score = 48
        dc_summary = (
            f"Moolank {moolank_val} ({NUMBER_PLANET[moolank_val]}) and Bhagyank {bhagyank_val} "
            f"({NUMBER_PLANET[bhagyank_val]}) have contrasting energy — patience and clear goals "
            "turn this friction into growth."
        )
    else:
        dc_rel = "Balanced"
        dc_score = 72
        dc_summary = (
            f"Moolank {moolank_val} ({NUMBER_PLANET[moolank_val]}) and Bhagyank {bhagyank_val} "
            f"({NUMBER_PLANET[bhagyank_val]}) bring complementary neutral strengths."
        )

    # Authentic 3x3 Lo Shu Grid counting DDMMYYYY + Moolank + Bhagyank (+ optional Kua)
    digits = [int(ch) for ch in birth_date.strftime("%d%m%Y") if ch != "0"]
    digits.extend([moolank_val, bhagyank_val])
    if kua_val is not None:
        digits.append(kua_val)
    counts = Counter(digits)

    cells: List[LoShuCell] = []
    for num, row, col, element in LO_SHU_LAYOUT:
        cnt = counts.get(num, 0)
        cells.append(
            LoShuCell(
                number=num,
                row=row,
                col=col,
                count=cnt,
                display=str(num) * cnt,
                status="missing" if cnt == 0 else ("single" if cnt == 1 else "repeated"),
                planet=NUMBER_PLANET[num],
                element=element,
            )
        )

    planes: List[LoShuPlane] = []
    for key, name, kind, nums, meaning in LO_SHU_PLANES:
        present = [n for n in nums if counts.get(n, 0) > 0]
        pct = round((len(present) / 3.0) * 100)
        planes.append(
            LoShuPlane(
                key=key,
                name=name,
                kind=kind,
                numbers=nums,
                present_numbers=present,
                status=(
                    "complete"
                    if len(present) == 3
                    else ("partial" if len(present) > 0 else "empty")
                ),
                percentage=pct,
                meaning=meaning,
            )
        )

    missing = [
        NumberInsight(
            number=n,
            count=0,
            planet=NUMBER_PLANET[n],
            meaning=MISSING_NUMBER_MEANINGS[n][0],
            remedy=MISSING_NUMBER_MEANINGS[n][1],
        )
        for n in range(1, 10)
        if counts.get(n, 0) == 0
    ]
    repeated = [
        NumberInsight(
            number=n,
            count=counts[n],
            planet=NUMBER_PLANET[n],
            meaning=REPEATED_NUMBER_MEANINGS[n],
        )
        for n in range(1, 10)
        if counts.get(n, 0) >= 2
    ]

    primary_result: Optional[NameNumerologyResult] = None
    if full_name and full_name.strip():
        primary_result = _score_name_compatibility(full_name.strip(), moolank_val, bhagyank_val)

    cleaned_checks = [n.strip() for n in (check_names or []) if n and n.strip()]
    checked: List[NameNumerologyResult] = [
        _score_name_compatibility(n, moolank_val, bhagyank_val) for n in cleaned_checks
    ]
    checked.sort(key=lambda item: (-item.harmony_score, item.name.lower()))
    ranked: List[NameNumerologyResult] = []
    for idx, item in enumerate(checked, start=1):
        ranked.append(item.model_copy(update={"rank": idx, "is_best_pick": (idx == 1)}))

    return NumerologyResponse(
        subject_name=subject_name,
        birth_date=birth_date,
        gender=gender,
        personal_year_for=year_now,
        moolank=_core_detail(moolank_val, compound=birth_date.day),
        bhagyank=_core_detail(bhagyank_val, compound=full_sum),
        personal_year=_core_detail(personal_year_val, compound=py_sum),
        kua_number=kua_val,
        kua_planet=kua_planet,
        driver_conductor_relation=dc_rel,  # type: ignore[arg-type]
        driver_conductor_score=dc_score,
        driver_conductor_summary=dc_summary,
        lo_shu_cells=cells,
        lo_shu_planes=planes,
        missing_numbers=missing,
        repeated_numbers=repeated,
        primary_name_result=primary_result,
        name_checks=ranked,
    )


async def get_numerology_report(
    db: AsyncSession,
    user_id: UUID,
    payload: NumerologyRequest,
) -> NumerologyResponse:
    if payload.profile_id is not None:
        profile = await birth_profile_service.get_birth_profile(db, user_id, payload.profile_id)
        return compute_numerology(
            subject_name=profile.name,
            birth_date=profile.birth_date,
            gender=payload.gender,
            include_kua=payload.include_kua,
            full_name=payload.full_name or profile.name,
            check_names=payload.check_names,
        )

    assert payload.birth_date is not None
    return compute_numerology(
        subject_name=(payload.full_name or "Numerology Profile").strip(),
        birth_date=payload.birth_date,
        gender=payload.gender,
        include_kua=payload.include_kua,
        full_name=payload.full_name,
        check_names=payload.check_names,
    )
