from datetime import date, datetime, time, timedelta
from typing import Dict, List, Tuple

import swisseph as swe

from app.schemas.kundali import (
    AntardashaPeriod,
    HouseInfo,
    KundaliChartData,
    LagnaTransition,
    MahadashaPeriod,
    PlanetPosition,
)

RASHIS: List[Tuple[str, str]] = [
    ("Mesha", "Aries"),
    ("Vrishabha", "Taurus"),
    ("Mithuna", "Gemini"),
    ("Karka", "Cancer"),
    ("Simha", "Leo"),
    ("Kanya", "Virgo"),
    ("Tula", "Libra"),
    ("Vrishchika", "Scorpio"),
    ("Dhanu", "Sagittarius"),
    ("Makara", "Capricorn"),
    ("Kumbha", "Aquarius"),
    ("Meena", "Pisces"),
]

NAKSHATRAS: List[str] = [
    "Ashwini",
    "Bharani",
    "Krittika",
    "Rohini",
    "Mrigashira",
    "Ardra",
    "Punarvasu",
    "Pushya",
    "Ashlesha",
    "Magha",
    "Purva Phalguni",
    "Uttara Phalguni",
    "Hasta",
    "Chitra",
    "Swati",
    "Vishakha",
    "Anuradha",
    "Jyeshtha",
    "Mula",
    "Purva Ashadha",
    "Uttara Ashadha",
    "Shravana",
    "Dhanishta",
    "Shatabhisha",
    "Purva Bhadrapada",
    "Uttara Bhadrapada",
    "Revati",
]

VIMSHOTTARI_ORDER: List[Tuple[str, float]] = [
    ("Ketu", 7.0),
    ("Venus", 20.0),
    ("Sun", 6.0),
    ("Moon", 10.0),
    ("Mars", 7.0),
    ("Rahu", 18.0),
    ("Jupiter", 16.0),
    ("Saturn", 19.0),
    ("Mercury", 17.0),
]

PLANET_SPECS: List[Tuple[str, str, int]] = [
    ("Sun", "Surya", swe.SUN),
    ("Moon", "Chandra", swe.MOON),
    ("Mars", "Mangala", swe.MARS),
    ("Mercury", "Budha", swe.MERCURY),
    ("Jupiter", "Guru", swe.JUPITER),
    ("Venus", "Shukra", swe.VENUS),
    ("Saturn", "Shani", swe.SATURN),
    ("Rahu", "Rahu", swe.MEAN_NODE),
]

AYANAMSA_MAP: Dict[str, int] = {
    "LAHIRI": swe.SIDM_LAHIRI,
    "RAMAN": swe.SIDM_RAMAN,
    "KRISHNAMURTI": swe.SIDM_KRISHNAMURTI,
}

_NAKSHATRA_SPAN = 360.0 / 27.0
_PADA_SPAN = _NAKSHATRA_SPAN / 4.0
_NAVAMSA_SPAN = 30.0 / 9.0
_DAYS_PER_YEAR = 365.2425


def apply_time_shift(
    birth_date: date,
    birth_time: time,
    shift_minutes: int,
) -> Tuple[date, time]:
    """Shift birth date/time by a signed number of minutes, handling day rollovers."""
    base_dt = datetime.combine(birth_date, birth_time)
    shifted_dt = base_dt + timedelta(minutes=shift_minutes)
    return shifted_dt.date(), shifted_dt.time().replace(microsecond=0)


def _format_rashi(index: int) -> str:
    sanskrit, english = RASHIS[index % 12]
    return f"{sanskrit} ({english})"


def _format_degree(deg_in_sign: float) -> str:
    degrees = int(deg_in_sign)
    minutes = int(round((deg_in_sign - degrees) * 60))
    if minutes == 60:
        degrees += 1
        minutes = 0
    return f"{degrees:02d}°{minutes:02d}'"


def _julian_day_ut(birth_date: date, birth_time: time, timezone_offset: float) -> float:
    local_dt = datetime.combine(birth_date, birth_time)
    utc_dt = local_dt - timedelta(hours=timezone_offset)
    ut_hour = (
        utc_dt.hour
        + utc_dt.minute / 60.0
        + utc_dt.second / 3600.0
    )
    return swe.julday(utc_dt.year, utc_dt.month, utc_dt.day, ut_hour)


def _configure_ayanamsa(ayanamsa: str) -> int:
    normalized = ayanamsa.strip().upper()
    if normalized == "TROPICAL":
        return 0
    sid_mode = AYANAMSA_MAP.get(normalized, swe.SIDM_LAHIRI)
    swe.set_sid_mode(sid_mode)
    return swe.FLG_SIDEREAL


def _build_position(
    name: str,
    sanskrit_name: str,
    longitude: float,
    lagna_rashi: int,
    retrograde: bool,
) -> PlanetPosition:
    lon = longitude % 360.0
    rashi_idx = int(lon // 30.0) % 12
    deg_in_sign = lon % 30.0
    nak_idx = int(lon // _NAKSHATRA_SPAN) % 27
    pada = int((lon % _NAKSHATRA_SPAN) // _PADA_SPAN) + 1
    navamsa_idx = int(lon // _NAVAMSA_SPAN) % 12
    house = ((rashi_idx - lagna_rashi) % 12) + 1
    return PlanetPosition(
        name=name,
        sanskrit_name=sanskrit_name,
        longitude=round(lon, 4),
        rashi_index=rashi_idx,
        rashi_name=_format_rashi(rashi_idx),
        degree_in_sign=round(deg_in_sign, 4),
        degree_formatted=_format_degree(deg_in_sign),
        house=house,
        nakshatra=NAKSHATRAS[nak_idx],
        pada=pada,
        retrograde=retrograde,
        navamsa_rashi_index=navamsa_idx,
        navamsa_rashi_name=_format_rashi(navamsa_idx),
    )


def _compute_vimshottari(moon_longitude: float, birth_date: date) -> List[MahadashaPeriod]:
    """Compute the 120-year Vimshottari Mahadasha and active Antardasha schedule."""
    nak_idx = int(moon_longitude // _NAKSHATRA_SPAN) % 27
    start_lord_idx = nak_idx % 9
    elapsed_fraction = (moon_longitude % _NAKSHATRA_SPAN) / _NAKSHATRA_SPAN
    remaining_fraction = max(0.0, 1.0 - elapsed_fraction)

    today = date.today()
    cursor = birth_date
    mahadashas: List[MahadashaPeriod] = []

    for offset in range(9):
        lord_idx = (start_lord_idx + offset) % 9
        lord_name, full_years = VIMSHOTTARI_ORDER[lord_idx]
        duration_years = full_years * remaining_fraction if offset == 0 else full_years
        end_date = cursor + timedelta(days=round(duration_years * _DAYS_PER_YEAR))
        is_current_maha = cursor <= today < end_date

        # Antardasha breakdown for every Mahadasha (weighted across 120-year ratio)
        antardashas: List[AntardashaPeriod] = []
        sub_cursor = cursor
        if offset == 0:
            # Start from the birth balance end backward or proportional sub-periods
            full_maha_days = full_years * _DAYS_PER_YEAR
            full_start = end_date - timedelta(days=round(full_maha_days))
            sub_cursor = full_start
            for sub_offset in range(9):
                sub_lord, sub_years = VIMSHOTTARI_ORDER[(lord_idx + sub_offset) % 9]
                sub_days = (full_years * sub_years / 120.0) * _DAYS_PER_YEAR
                sub_end = sub_cursor + timedelta(days=round(sub_days))
                if sub_end > birth_date:
                    clipped_start = max(sub_cursor, birth_date)
                    antardashas.append(
                        AntardashaPeriod(
                            lord=sub_lord,
                            start_date=clipped_start,
                            end_date=sub_end,
                            is_current=clipped_start <= today < sub_end,
                        )
                    )
                sub_cursor = sub_end
        else:
            for sub_offset in range(9):
                sub_lord, sub_years = VIMSHOTTARI_ORDER[(lord_idx + sub_offset) % 9]
                sub_days = (full_years * sub_years / 120.0) * _DAYS_PER_YEAR
                sub_end = sub_cursor + timedelta(days=round(sub_days))
                antardashas.append(
                    AntardashaPeriod(
                        lord=sub_lord,
                        start_date=sub_cursor,
                        end_date=sub_end,
                        is_current=sub_cursor <= today < sub_end,
                    )
                )
                sub_cursor = sub_end

        mahadashas.append(
            MahadashaPeriod(
                lord=lord_name,
                years=round(duration_years, 2),
                start_date=cursor,
                end_date=end_date,
                is_current=is_current_maha,
                antardashas=antardashas,
            )
        )
        cursor = end_date

    return mahadashas


def _build_houses(
    lagna_rashi: int,
    bodies: List[PlanetPosition],
    use_navamsa: bool,
) -> List[HouseInfo]:
    houses: List[HouseInfo] = []
    for house_num in range(1, 13):
        rashi_idx = (lagna_rashi + house_num - 1) % 12
        occupants = [
            f"{b.name}{'*' if b.retrograde else ''}"
            for b in bodies
            if (b.navamsa_rashi_index if use_navamsa else b.rashi_index) == rashi_idx
        ]
        houses.append(
            HouseInfo(
                house_number=house_num,
                rashi_index=rashi_idx,
                rashi_name=_format_rashi(rashi_idx),
                planets=occupants,
            )
        )
    return houses


def _find_nearby_transitions(
    birth_date: date,
    birth_time: time,
    latitude: float,
    longitude: float,
    timezone_offset: float,
    sid_flag: int,
    window_minutes: int = 120,
    step_minutes: int = 5,
) -> List[LagnaTransition]:
    """Scan ±2 hours around birth time to locate Lagna and D9 Navamsa sign boundaries."""
    transitions: List[LagnaTransition] = []
    prev_rashi = None
    prev_navamsa = None

    for shift in range(-window_minutes, window_minutes + 1, step_minutes):
        s_date, s_time = apply_time_shift(birth_date, birth_time, shift)
        jd = _julian_day_ut(s_date, s_time, timezone_offset)
        _, ascmc = swe.houses_ex(jd, latitude, longitude, b"W", sid_flag)
        asc_lon = ascmc[0] % 360.0
        rashi_idx = int(asc_lon // 30.0) % 12
        navamsa_idx = int(asc_lon // _NAVAMSA_SPAN) % 12

        if prev_rashi is not None and (rashi_idx != prev_rashi or navamsa_idx != prev_navamsa):
            transitions.append(
                LagnaTransition(
                    shift_minutes=shift,
                    time_str=s_time.strftime("%H:%M"),
                    rashi_name=_format_rashi(rashi_idx),
                    navamsa_rashi_name=_format_rashi(navamsa_idx),
                )
            )
        prev_rashi = rashi_idx
        prev_navamsa = navamsa_idx

    return transitions


def calculate_kundali(
    birth_date: date,
    birth_time: time,
    place_name: str,
    latitude: float,
    longitude: float,
    timezone_offset: float,
    ayanamsa: str = "LAHIRI",
) -> KundaliChartData:
    """Compute a complete Vedic Kundali (Lagna, 9 Grahas, D1/D9 charts, Vimshottari Dasha)."""
    sid_flag = _configure_ayanamsa(ayanamsa)
    jd_ut = _julian_day_ut(birth_date, birth_time, timezone_offset)

    ayanamsa_deg = swe.get_ayanamsa_ut(jd_ut) if sid_flag else 0.0
    _, ascmc = swe.houses_ex(jd_ut, latitude, longitude, b"W", sid_flag)
    asc_lon = ascmc[0] % 360.0
    lagna_rashi = int(asc_lon // 30.0) % 12

    lagna_pos = _build_position("Lagna", "Lagna", asc_lon, lagna_rashi, retrograde=False)

    calc_flags = sid_flag | swe.FLG_SPEED
    planets: List[PlanetPosition] = []
    rahu_lon = 0.0
    moon_lon = 0.0

    for name, sanskrit_name, body_id in PLANET_SPECS:
        xx, _ = swe.calc_ut(jd_ut, body_id, calc_flags)
        lon = xx[0] % 360.0
        speed = xx[3]
        is_retro = name == "Rahu" or speed < 0.0
        if name == "Rahu":
            rahu_lon = lon
        if name == "Moon":
            moon_lon = lon
        planets.append(_build_position(name, sanskrit_name, lon, lagna_rashi, is_retro))

    ketu_lon = (rahu_lon + 180.0) % 360.0
    planets.append(_build_position("Ketu", "Ketu", ketu_lon, lagna_rashi, retrograde=True))

    d1_houses = _build_houses(lagna_rashi, planets, use_navamsa=False)
    d9_houses = _build_houses(lagna_pos.navamsa_rashi_index, planets, use_navamsa=True)
    mahadashas = _compute_vimshottari(moon_lon, birth_date)
    transitions = _find_nearby_transitions(
        birth_date,
        birth_time,
        latitude,
        longitude,
        timezone_offset,
        sid_flag,
    )

    return KundaliChartData(
        ayanamsa=ayanamsa.strip().upper(),
        ayanamsa_degrees=round(ayanamsa_deg, 4),
        calculated_date=birth_date,
        calculated_time=birth_time,
        place_name=place_name,
        latitude=latitude,
        longitude=longitude,
        timezone_offset=timezone_offset,
        lagna=lagna_pos,
        planets=planets,
        houses=d1_houses,
        navamsa_houses=d9_houses,
        mahadashas=mahadashas,
        nearby_transitions=transitions,
    )


def calculate_transit_houses(
    chart: KundaliChartData,
    target_date: date,
) -> Dict[str, int]:
    """Return D1 Gochar transit house (1..12) for Jupiter and Saturn on target_date."""
    sid_flag = _configure_ayanamsa(chart.ayanamsa)
    jd_ut = _julian_day_ut(target_date, time(12, 0), chart.timezone_offset)
    lagna_rashi = chart.lagna.rashi_index
    result: Dict[str, int] = {}
    for name, body_id in (("Jupiter", swe.JUPITER), ("Saturn", swe.SATURN)):
        xx, _ = swe.calc_ut(jd_ut, body_id, sid_flag)
        rashi_idx = int((xx[0] % 360.0) // 30.0) % 12
        result[name] = ((rashi_idx - lagna_rashi) % 12) + 1
    return result
