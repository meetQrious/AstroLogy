import asyncio
import calendar
import math
from collections import OrderedDict
from datetime import date, datetime, timedelta, timezone
from typing import List, Optional, Tuple

import swisseph as swe

from app.schemas.panchang import (
    AuspiciousDateItem,
    AuspiciousDatesResponse,
    CalendarDayCell,
    CalendarSystem,
    ChoghadiyaSlot,
    DailyPanchangResponse,
    FestivalCategory,
    FestivalItem,
    FestivalsListResponse,
    HinduCalendarResponse,
    HinduDateInfo,
    MuhuratCategory,
    PanchangLimb,
    TimeWindow,
)
from app.services import kundali_service
from app.services.horoscope_cache_backend import shared_cache
from app.services.horoscope_service import _SWE_LOCK
from app.services.panchang_data import (
    CHARA_KARANAS,
    CHOGHADIYA_META,
    DAY_CHOGHADIYA,
    FIXED_HOLIDAYS,
    GULIKA_SLOT,
    HINDU_MONTHS,
    LUNAR_FESTIVALS,
    MUHURAT_RULES,
    NIGHT_CHOGHADIYA,
    RAHU_KAAL_SLOT,
    TITHI_NAMES_15, 
    TITHI_SHORT_15,
    YAMAGANDA_SLOT,
    YOGA_NAMES,
)

# L1 bounded in-memory cache (<1ms hot reads) + L2 shared Redis cache
_L1_MAX = 256
_L1_CACHE: "OrderedDict[str, dict]" = OrderedDict()
_DAILY_TTL = 24 * 3600
_YEAR_TTL = 7 * 24 * 3600

_TITHI_SPAN = 12.0
_NAK_SPAN = 360.0 / 27.0
_KARANA_SPAN = 6.0


def _coord_bucket(lat: float, lon: float, tz: float) -> str:
    return f"{lat:.2f}:{lon:.2f}:{tz:.2f}"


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


def _jd_to_local_dt(jd_ut: float, tz_offset: float) -> datetime:
    y, m, d, h = swe.revjul(jd_ut)
    utc_base = datetime(y, m, d, tzinfo=timezone.utc) + timedelta(hours=h)
    local_tz = timezone(timedelta(hours=tz_offset))
    return utc_base.astimezone(local_tz)


def _local_midnight_jd_ut(target_date: date, tz_offset: float) -> float:
    utc_dt = datetime(target_date.year, target_date.month, target_date.day) - timedelta(
        hours=tz_offset
    )
    ut_hour = utc_dt.hour + utc_dt.minute / 60.0 + utc_dt.second / 3600.0
    return swe.julday(utc_dt.year, utc_dt.month, utc_dt.day, ut_hour)


def _fmt_time(dt: datetime, ref_date: date) -> str:
    t_str = dt.strftime("%I:%M %p").lstrip("0")
    day_diff = (dt.date() - ref_date).days
    if day_diff == 1:
        return f"Next day, {t_str}"
    if day_diff == -1:
        return f"Prev day, {t_str}"
    return t_str


def _fmt_clock(dt: datetime) -> str:
    return dt.strftime("%I:%M %p").lstrip("0")


def _fmt_duration(seconds: float) -> str:
    total_mins = max(0, int(round(seconds / 60.0)))
    hrs, mins = divmod(total_mins, 60)
    return f"{hrs}h {mins:02d}m"


def _sun_moon_sidereal(jd_ut: float, sid_flag: int) -> Tuple[float, float]:
    flags = sid_flag | swe.FLG_SWIEPH
    sun_xx, _ = swe.calc_ut(jd_ut, swe.SUN, flags)
    moon_xx, _ = swe.calc_ut(jd_ut, swe.MOON, flags)
    return sun_xx[0] % 360.0, moon_xx[0] % 360.0


def _rise_or_set(
    jd_start: float,
    body_id: int,
    rsmi_flag: int,
    lat: float,
    lon: float,
) -> Optional[float]:
    """Compute exact rise/set JD using Swiss Ephemeris upper-limb + refraction default."""
    geopos = (lon, lat, 0.0)
    try:
        res_code, tret = swe.rise_trans(
            jd_start,
            body_id,
            rsmi_flag,
            geopos,
            1013.25,
            15.0,
        )
        if res_code >= 0 and tret and tret[0] > 0:
            return float(tret[0])
    except Exception:
        pass
    return None


def _karana_name(karana_idx_0_59: int) -> str:
    k = karana_idx_0_59 % 60
    if k == 0:
        return "Kimstughna"
    if k == 57:
        return "Shakuni"
    if k == 58:
        return "Chatushpada"
    if k == 59:
        return "Naga"
    return CHARA_KARANAS[(k - 1) % 7]


def _tithi_display(tithi_num_1_30: int) -> Tuple[str, str, str, str]:
    """Return (paksha_full, paksha_short, full_name, short_label)."""
    if tithi_num_1_30 <= 15:
        idx = tithi_num_1_30 - 1
        name = TITHI_NAMES_15[idx]
        short = TITHI_SHORT_15[idx]
        return "Shukla Paksha", "Shukla", name, f"S. {short}"
    idx = tithi_num_1_30 - 16
    name = "Amavasya" if tithi_num_1_30 == 30 else TITHI_NAMES_15[idx]
    short = "Amav." if tithi_num_1_30 == 30 else TITHI_SHORT_15[idx]
    return "Krishna Paksha", "Krishna", name, f"K. {short}"


def _find_boundary_jd(
    jd_start: float,
    span: float,
    angle_fn,
    max_hours: float = 40.0,
) -> float:
    """Binary-search the next JD where angle_fn(jd) crosses the next multiple of `span`."""
    start_val = angle_fn(jd_start) % 360.0
    target_idx = int(math.floor(start_val / span))
    step = 1.0 / 24.0  # 1-hour step
    lo = jd_start
    hi = jd_start + step
    limit = jd_start + (max_hours / 24.0)

    while hi < limit:
        cur_idx = int(math.floor((angle_fn(hi) % 360.0) / span))
        if cur_idx != target_idx:
            break
        lo = hi
        hi += step

    for _ in range(16):
        mid = (lo + hi) * 0.5
        mid_idx = int(math.floor((angle_fn(mid) % 360.0) / span))
        if mid_idx == target_idx:
            lo = mid
        else:
            hi = mid
    return hi


def _find_amavasya_jd(jd_ref: float, sid_flag: int, direction: int) -> float:
    """Find nearest New Moon (elongation = 0) searching backward (-1) or forward (+1)."""
    def _elong(jd: float) -> float:
        s, m = _sun_moon_sidereal(jd, sid_flag)
        return (m - s) % 360.0

    step = 0.5 * direction
    prev_jd = jd_ref
    prev_e = _elong(prev_jd)
    cur_jd = jd_ref + step
    for _ in range(80):  # up to 40 days
        cur_e = _elong(cur_jd)
        crossed = (
            (direction > 0 and prev_e > 270.0 and cur_e < 90.0)
            or (direction < 0 and prev_e < 90.0 and cur_e > 270.0)
        )
        if crossed:
            lo, hi = (prev_jd, cur_jd) if direction > 0 else (cur_jd, prev_jd)
            for _ in range(18):
                mid = (lo + hi) * 0.5
                e_mid = _elong(mid)
                if e_mid > 180.0:
                    lo = mid
                else:
                    hi = mid
            return hi
        prev_jd = cur_jd
        prev_e = cur_e
        cur_jd += step
    return jd_ref


def _compute_hindu_month(
    jd_sunrise: float,
    greg_date: date,
    tithi_num: int,
    sid_flag: int,
    calendar_system: CalendarSystem,
) -> Tuple[int, str, bool, int, int]:
    """Return (month_idx_0_11, month_name, adhika_masa, vikram_samvat, shaka_samvat)."""
    prev_amavasya = _find_amavasya_jd(jd_sunrise, sid_flag, -1)
    next_amavasya = _find_amavasya_jd(jd_sunrise + 0.5, sid_flag, +1)

    sun_prev, _ = _sun_moon_sidereal(prev_amavasya, sid_flag)
    sun_next, _ = _sun_moon_sidereal(next_amavasya, sid_flag)
    rashi_prev = int(sun_prev // 30.0) % 12
    rashi_next = int(sun_next // 30.0) % 12

    adhika_masa = rashi_prev == rashi_next
    amanta_idx = (rashi_prev + 1) % 12

    display_idx = amanta_idx
    if calendar_system == "purnimanta" and tithi_num > 15:
        display_idx = (amanta_idx + 1) % 12

    month_name = HINDU_MONTHS[display_idx]
    if adhika_masa:
        month_name = f"Adhika {month_name}"

    # Vikram & Shaka Samvat advance on Chaitra Shukla Pratipada (amanta_idx == 0 in spring)
    if greg_date.month <= 4 and amanta_idx >= 7:
        vikram = greg_date.year + 56
        shaka = greg_date.year - 79
    else:
        vikram = greg_date.year + 57
        shaka = greg_date.year - 78

    return display_idx, month_name, adhika_masa, vikram, shaka


def _amanta_month_index(jd_sunrise: float, sid_flag: int) -> Tuple[int, bool]:
    prev_amavasya = _find_amavasya_jd(jd_sunrise, sid_flag, -1)
    next_amavasya = _find_amavasya_jd(jd_sunrise + 0.5, sid_flag, +1)
    sun_prev, _ = _sun_moon_sidereal(prev_amavasya, sid_flag)
    sun_next, _ = _sun_moon_sidereal(next_amavasya, sid_flag)
    r_prev = int(sun_prev // 30.0) % 12
    r_next = int(sun_next // 30.0) % 12
    return (r_prev + 1) % 12, (r_prev == r_next)


def _tithi_at(jd: float, sid_flag: int) -> int:
    s_lon, m_lon = _sun_moon_sidereal(jd, sid_flag)
    return int(((m_lon - s_lon) % 360.0) // _TITHI_SPAN) + 1


def _nak_at(jd: float, sid_flag: int) -> int:
    _, m_lon = _sun_moon_sidereal(jd, sid_flag)
    return int(m_lon // _NAK_SPAN) % 27


def _matches_vyapti(
    rule: str,
    target_month: int,
    target_tithi: int,
    jd_sunrise: float,
    jd_sunset: float,
    jd_next_sunrise: float,
    sid_flag: int,
) -> bool:
    """Evaluate whether (target_month, target_tithi) prevails under its Shastric Vyapti window."""
    day_len = max(0.25, jd_sunset - jd_sunrise)
    night_len = max(0.25, jd_next_sunrise - jd_sunset)

    # Exact timestamp rules (Udaya, Sunset, Pradosh, Moonrise)
    point_jds = {
        "sunrise": (jd_sunrise,),
        "sunset": (jd_sunset,),
        "pradosh": (jd_sunset + (48.0 / 1440.0),),
        "moonrise": (jd_sunset + (90.0 / 1440.0),),
        # Classical daylight/night divisions evaluated as start/end windows so a tithi
        # ending mid-window (e.g. Ganesh Chaturthi 2027) or skipping sunrise (Sharad Navratri 2027)
        # is never dropped.
        "purvahna": (jd_sunrise + (1.0 / 5.0) * day_len, jd_sunrise + (2.0 / 5.0) * day_len),
        "madhyahna": (jd_sunrise + (2.0 / 5.0) * day_len, jd_sunrise + (3.0 / 5.0) * day_len),
        "aparahna": (jd_sunrise + (3.0 / 5.0) * day_len, jd_sunrise + (4.0 / 5.0) * day_len),
        "nishita": (jd_sunset + 0.44 * night_len, jd_sunset + 0.56 * night_len),
    }

    for eval_jd in point_jds[rule]:
        if _tithi_at(eval_jd, sid_flag) != target_tithi:
            continue
        eval_month, eval_adhika = _amanta_month_index(eval_jd, sid_flag)
        if not eval_adhika and eval_month == target_month:
            return True
    return False


def _detect_festivals_for_day(
    greg_date: date,
    weekday_name: str,
    jd_sunrise: float,
    jd_sunset: float,
    jd_next_sunrise: float,
    sid_flag: int,
    amanta_idx: int,
    adhika_masa: bool,
    tithi_num: int,
    calendar_system: CalendarSystem = "amanta",
) -> List[FestivalItem]:
    items: List[FestivalItem] = []
    paksha_full, _, tithi_name, _ = _tithi_display(tithi_num)

    def _display_month_name(am_idx: int, t_num: int, is_adhika: bool) -> str:
        disp_idx = (am_idx + 1) % 12 if (calendar_system == "purnimanta" and t_num > 15) else am_idx
        return f"Adhika {HINDU_MONTHS[disp_idx]}" if is_adhika else HINDU_MONTHS[disp_idx]

    month_label = _display_month_name(amanta_idx, tithi_num, adhika_masa)
    t_label = f"{month_label} {paksha_full.split()[0]} {tithi_name}"

    # Fixed Gregorian holidays
    fixed = FIXED_HOLIDAYS.get((greg_date.month, greg_date.day))
    if fixed:
        items.append(
            FestivalItem(
                date=greg_date,
                weekday=weekday_name,
                name=fixed[0],
                category="holiday",
                description=fixed[1],
            )
        )

    # Solar Sankranti festivals: exact Punya Kaal rule (before local sunset -> today)
    day_len = max(0.25, jd_sunset - jd_sunrise)
    night_len = max(0.25, jd_next_sunrise - jd_sunset)
    prev_sunset_jd = jd_sunrise - night_len
    sun_prev_ss, _ = _sun_moon_sidereal(prev_sunset_jd, sid_flag)
    sun_today_ss, _ = _sun_moon_sidereal(jd_sunset, sid_flag)
    r_prev_ss = int(sun_prev_ss // 30.0) % 12
    r_today_ss = int(sun_today_ss // 30.0) % 12
    if r_today_ss == 9 and r_prev_ss == 8:
        items.append(
            FestivalItem(
                date=greg_date,
                weekday=weekday_name,
                name="Makar Sankranti / Pongal",
                category="festival",
                description="Sun enters Capricorn (Makara); harvest festival across India.",
                tithi_label=t_label,
            )
        )
    elif r_today_ss == 0 and r_prev_ss == 11:
        items.append(
            FestivalItem(
                date=greg_date,
                weekday=weekday_name,
                name="Mesha Sankranti / Baisakhi",
                category="festival",
                description="Sun enters Aries (Mesha); solar New Year in several regions.",
                tithi_label=t_label,
            )
        )

    # Evaluate exact classical Vyapti (time-of-day) timestamps for today & yesterday
    vyapti_jds = {
        "sunrise": jd_sunrise,
        "purvahna": jd_sunrise + 0.30 * day_len,
        "madhyahna": jd_sunrise + 0.50 * day_len,
        "aparahna": jd_sunrise + 0.70 * day_len,
        "sunset": jd_sunset,
        "pradosh": jd_sunset + (48.0 / 1440.0),
        "moonrise": jd_sunset + (90.0 / 1440.0),
        "nishita": jd_sunset + 0.44 * night_len,
    }
    prev_vyapti_jds = {k: v - 1.0 for k, v in vyapti_jds.items()}

    # Major annual lunar festivals (check Vyapti window; avoid duplicating across 2 days)
    for (f_month, f_tithi), (f_name, f_cat, rule, f_desc) in LUNAR_FESTIVALS.items():
        if adhika_masa:
            continue
        # Holi (Dhulandi) is celebrated the morning immediately after Holika Dahan
        if (f_month, f_tithi) == (11, 16):
            prev_was_holika = _matches_vyapti(
                "pradosh", 11, 15, jd_sunrise - 1.0, jd_sunset - 1.0, jd_next_sunrise - 1.0, sid_flag
            )
            if not prev_was_holika:
                continue
            p_full, _, tn, _ = _tithi_display(16)
            items.append(
                FestivalItem(
                    date=greg_date,
                    weekday=weekday_name,
                    name=f_name,
                    category=f_cat,
                    description=f_desc,
                    tithi_label=f"{_display_month_name(11, 16, False)} {p_full.split()[0]} {tn}",
                )
            )
            continue

        # Krishna Janmashtami (Drik Panchang / Vaishnava rule): prefer the day with
        # Udaya Ashtami + Rohini Nakshatra at Nishita if present; otherwise Nishita Ashtami.
        if (f_month, f_tithi) == (4, 23):
            sr_t = _tithi_at(jd_sunrise, sid_flag)
            nish_mid = jd_sunset + 0.50 * night_len
            next_nish_mid = (jd_sunset + 1.0) + 0.50 * night_len
            is_vaishnava_today = (
                sr_t == 23
                and _nak_at(nish_mid, sid_flag) == 3  # Rohini
                and amanta_idx == 4
            )
            is_vaishnava_tomorrow = (
                _tithi_at(jd_next_sunrise, sid_flag) == 23
                and _nak_at(next_nish_mid, sid_flag) == 3  # Rohini
                and _amanta_month_index(jd_next_sunrise, sid_flag)[0] == 4
            )
            if is_vaishnava_tomorrow:
                continue
            if not is_vaishnava_today:
                matched_today = _matches_vyapti(
                    rule, f_month, f_tithi, jd_sunrise, jd_sunset, jd_next_sunrise, sid_flag
                )
                matched_prev = _matches_vyapti(
                    rule,
                    f_month,
                    f_tithi,
                    jd_sunrise - 1.0,
                    jd_sunset - 1.0,
                    jd_next_sunrise - 1.0,
                    sid_flag,
                )
                if not matched_today or matched_prev:
                    continue
            p_full, _, tn, _ = _tithi_display(23)
            items.append(
                FestivalItem(
                    date=greg_date,
                    weekday=weekday_name,
                    name=f_name,
                    category=f_cat,
                    description=f_desc,
                    tithi_label=f"{_display_month_name(4, 23, False)} {p_full.split()[0]} {tn}",
                )
            )
            continue

        matched_today = _matches_vyapti(
            rule, f_month, f_tithi, jd_sunrise, jd_sunset, jd_next_sunrise, sid_flag
        )
        if not matched_today:
            continue
        # Only place on the first day the Vyapti condition matches
        if _matches_vyapti(
            rule,
            f_month,
            f_tithi,
            jd_sunrise - 1.0,
            jd_sunset - 1.0,
            jd_next_sunrise - 1.0,
            sid_flag,
        ):
            continue
        p_full, _, tn, _ = _tithi_display(f_tithi)
        items.append(
            FestivalItem(
                date=greg_date,
                weekday=weekday_name,
                name=f_name,
                category=f_cat,
                description=f_desc,
                tithi_label=f"{_display_month_name(f_month, f_tithi, False)} {p_full.split()[0]} {tn}",
            )
        )

    # Recurring monthly Vrats / Lunar markers (deduplicated so a long tithi never shows twice)
    prev_sunrise_t = _tithi_at(jd_sunrise - 1.0, sid_flag)
    prev_t_pradosh = _tithi_at(prev_vyapti_jds["pradosh"], sid_flag)
    t_pradosh = _tithi_at(vyapti_jds["pradosh"], sid_flag)

    if tithi_num in (11, 26) and prev_sunrise_t != tithi_num:
        ek_name = "Shukla Ekadashi" if tithi_num == 11 else "Krishna Ekadashi"
        items.append(
            FestivalItem(
                date=greg_date,
                weekday=weekday_name,
                name=ek_name,
                category="vrat",
                description="Sacred 11th lunar day fasting observance dedicated to Lord Vishnu.",
                tithi_label=t_label,
            )
        )
    if t_pradosh in (13, 28) and prev_t_pradosh != t_pradosh:
        items.append(
            FestivalItem(
                date=greg_date,
                weekday=weekday_name,
                name="Pradosh Vrat",
                category="vrat",
                description="Evening fasting observance dedicated to Lord Shiva.",
                tithi_label=t_label,
            )
        )
    t_moonrise = _tithi_at(vyapti_jds["moonrise"], sid_flag)
    prev_t_moonrise = _tithi_at(prev_vyapti_jds["moonrise"], sid_flag)
    if t_moonrise == 19 and prev_t_moonrise != 19 and not any(
        "Karwa Chauth" in i.name for i in items
    ):
        items.append(
            FestivalItem(
                date=greg_date,
                weekday=weekday_name,
                name="Sankashti Chaturthi",
                category="vrat",
                description="Monthly fasting observance honoring Lord Ganesha.",
                tithi_label=t_label,
            )
        )

    if tithi_num == 15 and prev_sunrise_t != 15 and not any(
        "Purnima" in i.name or "Holika" in i.name for i in items
    ):
        items.append(
            FestivalItem(
                date=greg_date,
                weekday=weekday_name,
                name=f"{month_label} Purnima",
                category="lunar",
                description="Full Moon day marking auspicious charity and prayer.",
                tithi_label=t_label,
            )
        )
    if tithi_num == 30 and prev_sunrise_t != 30 and not any(
        "Amavasya" in i.name or "Diwali" in i.name for i in items
    ):
        # Skip redundant next-morning Amavasya label if Diwali was observed the previous evening
        diwali_was_yesterday = (
            amanta_idx == 6
            and not adhika_masa
            and _tithi_at(prev_vyapti_jds["pradosh"], sid_flag) == 30
        )
        if not diwali_was_yesterday:
            # Check if this Amavasya concludes an Adhika Masa (leap month)
            amav_label = (
                f"Adhika {HINDU_MONTHS[amanta_idx]} Amavasya"
                if _amanta_month_index(jd_sunrise - 1.0, sid_flag)[1]
                else f"{month_label} Amavasya"
            )
            items.append(
                FestivalItem(
                    date=greg_date,
                    weekday=weekday_name,
                    name=amav_label,
                    category="lunar",
                    description="New Moon day observed for remembrance and quiet reflection.",
                    tithi_label=t_label,
                )
            )

    return items


def _build_choghadiya(
    start_dt: datetime,
    end_dt: datetime,
    names: List[str],
    period: str,
) -> List[ChoghadiyaSlot]:
    total_sec = (end_dt - start_dt).total_seconds()
    slot_sec = total_sec / 8.0
    slots: List[ChoghadiyaSlot] = []
    for idx, name in enumerate(names):
        s_dt = start_dt + timedelta(seconds=idx * slot_sec)
        e_dt = start_dt + timedelta(seconds=(idx + 1) * slot_sec)
        quality, ruler = CHOGHADIYA_META[name]
        slots.append(
            ChoghadiyaSlot(
                index=idx + 1,
                period=period,  # type: ignore[arg-type]
                name=name,
                quality=quality,
                ruler=ruler,
                start=_fmt_clock(s_dt),
                end=_fmt_clock(e_dt),
                start_iso=s_dt.isoformat(),
                end_iso=e_dt.isoformat(),
            )
        )
    return slots


def _compute_daily_sync(
    target_date: date,
    place_name: str,
    lat: float,
    lon: float,
    tz: float,
    ayanamsa: str,
    calendar_system: CalendarSystem,
) -> DailyPanchangResponse:
    with _SWE_LOCK:
        sid_flag = kundali_service._configure_ayanamsa(ayanamsa)
        jd_mid = _local_midnight_jd_ut(target_date, tz)
        jd_sunrise = _rise_or_set(jd_mid, swe.SUN, swe.CALC_RISE, lat, lon)
        jd_sunset = _rise_or_set(jd_sunrise or jd_mid, swe.SUN, swe.CALC_SET, lat, lon)
        jd_next_mid = _local_midnight_jd_ut(target_date + timedelta(days=1), tz)
        jd_next_sunrise = _rise_or_set(jd_next_mid, swe.SUN, swe.CALC_RISE, lat, lon)

        # Fallback for extreme polar dates
        if jd_sunrise is None:
            jd_sunrise = jd_mid + 6.0 / 24.0
        if jd_sunset is None or jd_sunset <= jd_sunrise:
            jd_sunset = jd_sunrise + 12.0 / 24.0
        if jd_next_sunrise is None or jd_next_sunrise <= jd_sunset:
            jd_next_sunrise = jd_sunset + 12.0 / 24.0

        jd_moonrise = _rise_or_set(jd_sunrise, swe.MOON, swe.CALC_RISE, lat, lon)
        jd_moonset = _rise_or_set(jd_sunrise, swe.MOON, swe.CALC_SET, lat, lon)

        sun_lon, moon_lon = _sun_moon_sidereal(jd_sunrise, sid_flag)

        elong = (moon_lon - sun_lon) % 360.0
        tithi_idx = int(elong // _TITHI_SPAN)  # 0..29
        tithi_num = tithi_idx + 1
        next_tithi_num = ((tithi_idx + 1) % 30) + 1
        def _elong_at(j: float) -> float:
            s_l, m_l = _sun_moon_sidereal(j, sid_flag)
            return (m_l - s_l) % 360.0

        tithi_end_jd = _find_boundary_jd(jd_sunrise, _TITHI_SPAN, _elong_at)

        nak_idx = int(moon_lon // _NAK_SPAN) % 27
        nak_end_jd = _find_boundary_jd(
            jd_sunrise, _NAK_SPAN, lambda j: _sun_moon_sidereal(j, sid_flag)[1]
        )

        yoga_angle = (sun_lon + moon_lon) % 360.0
        yoga_idx = int(yoga_angle // _NAK_SPAN) % 27
        yoga_end_jd = _find_boundary_jd(
            jd_sunrise, _NAK_SPAN, lambda j: sum(_sun_moon_sidereal(j, sid_flag)) % 360.0
        )

        karana_idx = int(elong // _KARANA_SPAN) % 60
        karana_end_jd = _find_boundary_jd(jd_sunrise, _KARANA_SPAN, _elong_at, max_hours=24.0)
        next_karana_idx = (karana_idx + 1) % 60
        second_karana_end_jd = _find_boundary_jd(
            karana_end_jd + 1e-4, _KARANA_SPAN, _elong_at, max_hours=24.0
        )

        month_idx, month_name, adhika, vikram, shaka = _compute_hindu_month(
            jd_sunrise, target_date, tithi_num, sid_flag, calendar_system
        )
        amanta_idx, amanta_adhika = _amanta_month_index(jd_sunrise, sid_flag)

    sunrise_dt = _jd_to_local_dt(jd_sunrise, tz)
    sunset_dt = _jd_to_local_dt(jd_sunset, tz)
    next_sunrise_dt = _jd_to_local_dt(jd_next_sunrise, tz)
    day_sec = (sunset_dt - sunrise_dt).total_seconds()

    paksha_full, _, tithi_name, _ = _tithi_display(tithi_num)
    _, _, next_tithi_name, _ = _tithi_display(next_tithi_num)

    wd = target_date.weekday()
    weekday_name = target_date.strftime("%A")

    # 8-part daylight divisions (Rahu Kaal, Yamaganda, Gulika Kaal)
    part8_sec = day_sec / 8.0

    def _slot_window(name: str, slot_1_to_8: int, note: Optional[str] = None) -> TimeWindow:
        s_dt = sunrise_dt + timedelta(seconds=(slot_1_to_8 - 1) * part8_sec)
        e_dt = sunrise_dt + timedelta(seconds=slot_1_to_8 * part8_sec)
        return TimeWindow(
            name=name,
            quality="inauspicious",
            start=_fmt_clock(s_dt),
            end=_fmt_clock(e_dt),
            start_iso=s_dt.isoformat(),
            end_iso=e_dt.isoformat(),
            note=note,
        )

    # Abhijit Muhurat = 8th of 15 daylight Muhurtas
    part15_sec = day_sec / 15.0
    abh_s = sunrise_dt + timedelta(seconds=7 * part15_sec)
    abh_e = sunrise_dt + timedelta(seconds=8 * part15_sec)
    abh_note = (
        "Traditionally avoided for major new ventures on Wednesdays."
        if wd == 2
        else "Highly auspicious midday window for important tasks."
    )
    abhijit = TimeWindow(
        name="Abhijit Muhurat",
        quality="auspicious",
        start=_fmt_clock(abh_s),
        end=_fmt_clock(abh_e),
        start_iso=abh_s.isoformat(),
        end_iso=abh_e.isoformat(),
        note=abh_note,
    )

    moon_rashi_idx = int(moon_lon // 30.0) % 12
    sun_rashi_idx = int(sun_lon // 30.0) % 12

    moon_sa, moon_en = kundali_service.RASHIS[moon_rashi_idx]
    sun_sa, sun_en = kundali_service.RASHIS[sun_rashi_idx]

    day_chog = _build_choghadiya(sunrise_dt, sunset_dt, DAY_CHOGHADIYA[wd], "day")
    night_chog = _build_choghadiya(sunset_dt, next_sunrise_dt, NIGHT_CHOGHADIYA[wd], "night")

    with _SWE_LOCK:
        festivals = _detect_festivals_for_day(
            greg_date=target_date,
            weekday_name=weekday_name,
            jd_sunrise=jd_sunrise,
            jd_sunset=jd_sunset,
            jd_next_sunrise=jd_next_sunrise,
            sid_flag=sid_flag,
            amanta_idx=amanta_idx,
            adhika_masa=amanta_adhika,
            tithi_num=tithi_num,
            calendar_system=calendar_system,
        )

    t_end_dt = _jd_to_local_dt(tithi_end_jd, tz)
    n_end_dt = _jd_to_local_dt(nak_end_jd, tz)
    y_end_dt = _jd_to_local_dt(yoga_end_jd, tz)
    k1_end_dt = _jd_to_local_dt(karana_end_jd, tz)
    k2_end_dt = _jd_to_local_dt(second_karana_end_jd, tz)

    moonrise_str = (
        _fmt_time(_jd_to_local_dt(jd_moonrise, tz), target_date)
        if jd_moonrise is not None and jd_sunrise <= jd_moonrise < jd_next_sunrise
        else None
    )
    moonset_str = (
        _fmt_time(_jd_to_local_dt(jd_moonset, tz), target_date)
        if jd_moonset is not None and jd_sunrise <= jd_moonset < jd_next_sunrise
        else None
    )

    return DailyPanchangResponse(
        date=target_date,
        weekday=weekday_name,
        place_name=place_name,
        latitude=round(lat, 4),
        longitude=round(lon, 4),
        timezone_offset=tz,
        ayanamsa=ayanamsa.upper(),
        calendar_system=calendar_system,
        sunrise=_fmt_clock(sunrise_dt),
        sunset=_fmt_clock(sunset_dt),
        next_sunrise=_fmt_clock(next_sunrise_dt),
        moonrise=moonrise_str,
        moonset=moonset_str,
        day_duration=_fmt_duration(day_sec),
        hindu_date=HinduDateInfo(
            calendar_system=calendar_system,
            lunar_month=month_name,
            lunar_month_index=month_idx,
            paksha=paksha_full,  # type: ignore[arg-type]
            tithi_number=tithi_num,
            tithi_name=tithi_name,
            vikram_samvat=vikram,
            shaka_samvat=shaka,
            adhika_masa=adhika,
            moon_rashi=f"{moon_sa} ({moon_en})",
            sun_rashi=f"{sun_sa} ({sun_en})",
        ),
        tithi=PanchangLimb(
            number=tithi_num,
            name=tithi_name,
            paksha=paksha_full,
            ends_at=_fmt_time(t_end_dt, target_date),
            ends_at_iso=t_end_dt.isoformat(),
            next_name=next_tithi_name,
        ),
        nakshatra=PanchangLimb(
            number=nak_idx + 1,
            name=kundali_service.NAKSHATRAS[nak_idx],
            ends_at=_fmt_time(n_end_dt, target_date),
            ends_at_iso=n_end_dt.isoformat(),
            next_name=kundali_service.NAKSHATRAS[(nak_idx + 1) % 27],
        ),
        yoga=PanchangLimb(
            number=yoga_idx + 1,
            name=YOGA_NAMES[yoga_idx],
            ends_at=_fmt_time(y_end_dt, target_date),
            ends_at_iso=y_end_dt.isoformat(),
            next_name=YOGA_NAMES[(yoga_idx + 1) % 27],
        ),
        karana=PanchangLimb(
            number=karana_idx + 1,
            name=_karana_name(karana_idx),
            ends_at=_fmt_time(k1_end_dt, target_date),
            ends_at_iso=k1_end_dt.isoformat(),
            next_name=_karana_name(next_karana_idx),
        ),
        second_karana=PanchangLimb(
            number=next_karana_idx + 1,
            name=_karana_name(next_karana_idx),
            ends_at=_fmt_time(k2_end_dt, target_date),
            ends_at_iso=k2_end_dt.isoformat(),
            next_name=_karana_name((next_karana_idx + 1) % 60),
        ),
        abhijit_muhurat=abhijit,
        rahu_kaal=_slot_window(
            "Rahu Kaal", RAHU_KAAL_SLOT[wd], "Avoid starting auspicious new work."
        ),
        yamaganda=_slot_window("Yamaganda", YAMAGANDA_SLOT[wd]),
        gulika_kaal=_slot_window("Gulika Kaal", GULIKA_SLOT[wd]),
        day_choghadiya=day_chog,
        night_choghadiya=night_chog,
        festivals=festivals,
    )


def _compute_calendar_sync(
    year: int,
    month: int,
    place_name: str,
    lat: float,
    lon: float,
    tz: float,
    ayanamsa: str,
    calendar_system: CalendarSystem,
) -> HinduCalendarResponse:
    num_days = calendar.monthrange(year, month)[1]
    days: List[CalendarDayCell] = []
    lunar_months_seen: List[str] = []
    vikram = year + 57
    shaka = year - 78

    with _SWE_LOCK:
        sid_flag = kundali_service._configure_ayanamsa(ayanamsa)
        for day_num in range(1, num_days + 1):
            d = date(year, month, day_num)
            jd_mid = _local_midnight_jd_ut(d, tz)
            jd_sunrise = _rise_or_set(jd_mid, swe.SUN, swe.CALC_RISE, lat, lon) or (jd_mid + 0.25)
            jd_sunset = _rise_or_set(jd_sunrise, swe.SUN, swe.CALC_SET, lat, lon) or (
                jd_sunrise + 0.5
            )
            jd_next_mid = _local_midnight_jd_ut(d + timedelta(days=1), tz)
            jd_next_sunrise = _rise_or_set(jd_next_mid, swe.SUN, swe.CALC_RISE, lat, lon) or (
                jd_sunset + 0.5
            )
            sun_lon, moon_lon = _sun_moon_sidereal(jd_sunrise, sid_flag)

            elong = (moon_lon - sun_lon) % 360.0
            tithi_num = int(elong // _TITHI_SPAN) + 1
            nak_idx = int(moon_lon // _NAK_SPAN) % 27
            _, paksha_short, tithi_full, tithi_short = _tithi_display(tithi_num)

            _, l_month_name, _, v_samvat, s_samvat = _compute_hindu_month(
                jd_sunrise, d, tithi_num, sid_flag, calendar_system
            )
            amanta_idx, amanta_adhika = _amanta_month_index(jd_sunrise, sid_flag)
            if l_month_name not in lunar_months_seen:
                lunar_months_seen.append(l_month_name)
            vikram, shaka = v_samvat, s_samvat

            festivals = _detect_festivals_for_day(
                greg_date=d,
                weekday_name=d.strftime("%A"),
                jd_sunrise=jd_sunrise,
                jd_sunset=jd_sunset,
                jd_next_sunrise=jd_next_sunrise,
                sid_flag=sid_flag,
                amanta_idx=amanta_idx,
                adhika_masa=amanta_adhika,
                tithi_num=tithi_num,
                calendar_system=calendar_system,
            )
            days.append(
                CalendarDayCell(
                    date=d,
                    day=day_num,
                    weekday=d.strftime("%a"),
                    lunar_month=l_month_name,
                    paksha=paksha_short,  # type: ignore[arg-type]
                    tithi_number=tithi_num,
                    tithi_short=tithi_short,
                    tithi_full=tithi_full,
                    nakshatra_name=kundali_service.NAKSHATRAS[nak_idx],
                    is_purnima=(tithi_num == 15),
                    is_amavasya=(tithi_num == 30),
                    is_ekadashi=(tithi_num in (11, 26)),
                    festivals=festivals,
                )
            )

    return HinduCalendarResponse(
        year=year,
        month=month,
        month_label=date(year, month, 1).strftime("%B %Y"),
        place_name=place_name,
        calendar_system=calendar_system,
        vikram_samvat=vikram,
        shaka_samvat=shaka,
        lunar_months_covered=lunar_months_seen,
        days=days,
    )


# Classical Muhurta Chintamani Vivah & Griha Pravesh constants
_VIVAH_ALLOWED_SUN_RASHIS = {0, 1, 2, 7, 9, 10}  # Mesha, Vrishabha, Mithuna, Vrishchika, Makara, Kumbha
_GRIHA_ALLOWED_LUNAR_MONTHS = {1, 2, 10, 11}  # Vaishakha, Jyeshtha, Magha, Phalguna (Amanta)
_STHIRA_LAGNAS = {1, 4, 7, 10}  # Vrishabha, Simha, Vrishchika, Kumbha (fixed signs)
# Classical Vivah Nakshatra Pada exclusions: (nak_idx, pada_1_to_4)
_VIVAH_EXCLUDED_PADAS = {
    (9, 1),   # Magha Pada 1
    (18, 1),  # Mula Pada 1
    (26, 4),  # Revati Pada 4
}


def _angular_sep_deg(a: float, b: float) -> float:
    diff = abs((a - b) % 360.0)
    return min(diff, 360.0 - diff)


def _is_guru_or_shukra_asta(jd_ut: float, sid_flag: int) -> bool:
    """Return True if Jupiter (Guru) or Venus (Shukra) is combust (Asta) near the Sun."""
    flags = sid_flag | swe.FLG_SWIEPH | swe.FLG_SPEED
    sun_lon = swe.calc_ut(jd_ut, swe.SUN, flags)[0][0] % 360.0

    jup_xx = swe.calc_ut(jd_ut, swe.JUPITER, flags)[0]
    jup_lon = jup_xx[0] % 360.0
    if _angular_sep_deg(jup_lon, sun_lon) <= 11.0:
        return True

    ven_xx = swe.calc_ut(jd_ut, swe.VENUS, flags)[0]
    ven_lon = ven_xx[0] % 360.0
    ven_orb = 8.0 if ven_xx[3] < 0.0 else 10.0
    return _angular_sep_deg(ven_lon, sun_lon) <= ven_orb


def _is_chaturmas(amanta_idx: int, tithi_num: int) -> bool:
    """True from Ashadha Shukla Ekadashi (3, 11) through Kartika Shukla Dashi (7, 10)."""
    if amanta_idx in (4, 5, 6):
        return True
    if amanta_idx == 3 and tithi_num >= 11:
        return True
    if amanta_idx == 7 and tithi_num < 11:
        return True
    return False


def _find_bhadra_intervals(
    jd_sunrise: float,
    jd_sunset: float,
    sid_flag: int,
) -> List[Tuple[float, float]]:
    """Return all JD sub-intervals within [jd_sunrise, jd_sunset] where Vishti (Bhadra) prevails."""
    intervals: List[Tuple[float, float]] = []
    steps = 24  # ~30-min scan grid, refined on entry/exit
    step_jd = (jd_sunset - jd_sunrise) / steps

    def _is_vishti(jd: float) -> bool:
        s_lon, m_lon = _sun_moon_sidereal(jd, sid_flag)
        k_idx = int(((m_lon - s_lon) % 360.0) // _KARANA_SPAN) % 60
        return _karana_name(k_idx) == "Vishti (Bhadra)"

    in_bhadra = _is_vishti(jd_sunrise)
    cur_start = jd_sunrise if in_bhadra else None
    for i in range(1, steps + 1):
        t_cur = jd_sunrise + i * step_jd
        now_vishti = _is_vishti(t_cur)
        if not in_bhadra and now_vishti:
            lo, hi = t_cur - step_jd, t_cur
            for _ in range(10):
                mid = (lo + hi) * 0.5
                if _is_vishti(mid):
                    hi = mid
                else:
                    lo = mid
            cur_start = hi
            in_bhadra = True
        elif in_bhadra and not now_vishti and cur_start is not None:
            lo, hi = t_cur - step_jd, t_cur
            for _ in range(10):
                mid = (lo + hi) * 0.5
                if _is_vishti(mid):
                    lo = mid
                else:
                    hi = mid
            intervals.append((cur_start, lo))
            cur_start = None
            in_bhadra = False

    if in_bhadra and cur_start is not None:
        intervals.append((cur_start, jd_sunset))
    return intervals


def _subtract_intervals(
    base: Tuple[float, float],
    blocked: List[Tuple[float, float]],
) -> List[Tuple[float, float]]:
    """Subtract blocked [start, end] intervals from a base interval."""
    segments = [base]
    for b_s, b_e in blocked:
        nxt: List[Tuple[float, float]] = []
        for s, e in segments:
            if b_e <= s or b_s >= e:
                nxt.append((s, e))
                continue
            if b_s > s:
                nxt.append((s, b_s))
            if b_e < e:
                nxt.append((b_e, e))
        segments = nxt
    return segments


def _find_sthira_lagna_window(
    jd_sunrise: float,
    jd_sunset: float,
    lat: float,
    lon: float,
    sid_flag: int,
    blocked: List[Tuple[float, float]],
    min_minutes: float = 20.0,
) -> Optional[Tuple[float, float, str]]:
    """Find the longest daytime Sthira (Fixed) Lagna window outside blocked periods."""
    steps = 96  # ~7.5-min resolution
    step_jd = (jd_sunset - jd_sunrise) / steps
    min_jd = min_minutes / 1440.0

    best: Optional[Tuple[float, float, str]] = None
    cur_rashi: Optional[int] = None
    cur_start: Optional[float] = None

    def _consider(r_idx: int, s_jd: float, e_jd: float) -> None:
        nonlocal best
        if r_idx not in _STHIRA_LAGNAS:
            return
        for seg_s, seg_e in _subtract_intervals((s_jd, e_jd), blocked):
            if seg_e - seg_s >= min_jd:
                if best is None or (seg_e - seg_s) > (best[1] - best[0]):
                    best = (seg_s, seg_e, kundali_service.RASHIS[r_idx][0])

    for i in range(steps + 1):
        t_cur = jd_sunrise + i * step_jd
        _, ascmc = swe.houses_ex(t_cur, lat, lon, b"W", sid_flag)
        r_idx = int((ascmc[0] % 360.0) // 30.0) % 12
        if cur_rashi is None:
            cur_rashi = r_idx
            cur_start = t_cur
        elif r_idx != cur_rashi and cur_start is not None:
            _consider(cur_rashi, cur_start, t_cur)
            cur_rashi = r_idx
            cur_start = t_cur
    if cur_rashi is not None and cur_start is not None:
        _consider(cur_rashi, cur_start, jd_sunset)
    return best


def _compute_auspicious_sync(
    category: MuhuratCategory,
    year: int,
    month: int,
    place_name: str,
    lat: float,
    lon: float,
    tz: float,
    ayanamsa: str,
    calendar_system: CalendarSystem,
) -> AuspiciousDatesResponse:
    label, good_tithis, good_naks, good_weekdays = MUHURAT_RULES[category]
    num_days = calendar.monthrange(year, month)[1]
    results: List[AuspiciousDateItem] = []

    with _SWE_LOCK:
        sid_flag = kundali_service._configure_ayanamsa(ayanamsa)
        for day_num in range(1, num_days + 1):
            d = date(year, month, day_num)
            wd = d.weekday()
            if wd not in good_weekdays:
                continue
            jd_mid = _local_midnight_jd_ut(d, tz)
            jd_sunrise = _rise_or_set(jd_mid, swe.SUN, swe.CALC_RISE, lat, lon) or (jd_mid + 0.25)
            jd_sunset = _rise_or_set(jd_sunrise, swe.SUN, swe.CALC_SET, lat, lon) or (
                jd_sunrise + 0.5
            )
            sun_lon, moon_lon = _sun_moon_sidereal(jd_sunrise, sid_flag)
            elong = (moon_lon - sun_lon) % 360.0
            tithi_num = int(elong // _TITHI_SPAN) + 1
            tithi_in_paksha = tithi_num if tithi_num <= 15 else tithi_num - 15
            nak_idx = int(moon_lon // _NAK_SPAN) % 27
            nak_pada = int((moon_lon % _NAK_SPAN) // (_NAK_SPAN / 4.0)) + 1
            sun_rashi = int(sun_lon // 30.0) % 12
            amanta_idx, is_adhika = _amanta_month_index(jd_sunrise, sid_flag)

            # Exclude Amavasya, Rikta tithis (4,9,14), and non-matching Nakshatra
            if tithi_num == 30 or tithi_in_paksha not in good_tithis or nak_idx not in good_naks:
                continue

            # Universal Shastric blackouts for Marriage & Griha Pravesh
            if category in ("marriage", "griha_pravesh"):
                # Kharmas / Malmas (Sun in Dhanu or Meena)
                if sun_rashi in (8, 11):
                    continue
                # Adhika Masa (leap lunar month)
                if is_adhika:
                    continue
                # Chaturmas (Ashadha Shukla Ekadashi -> Kartika Shukla Ekadashi)
                if _is_chaturmas(amanta_idx, tithi_num):
                    continue
                # Guru Asta / Shukra Asta (Jupiter or Venus combust)
                if _is_guru_or_shukra_asta(jd_sunrise, sid_flag):
                    continue

            if category == "marriage":
                # Muhurta Chintamani allowed Solar Months for Vivah
                if sun_rashi not in _VIVAH_ALLOWED_SUN_RASHIS:
                    continue
                # Reject Magha P1, Mula P1, Revati P4
                if (nak_idx, nak_pada) in _VIVAH_EXCLUDED_PADAS:
                    continue
            elif category == "griha_pravesh":
                # Preferred lunar months: Vaishakha, Jyeshtha, Magha, Phalguna
                if amanta_idx not in _GRIHA_ALLOWED_LUNAR_MONTHS:
                    continue

            # Build blocked daytime intervals: Rahu Kaal + Vishti (Bhadra) Karana
            day_len_jd = jd_sunset - jd_sunrise
            rahu_slot = RAHU_KAAL_SLOT[wd]
            rahu_s_jd = jd_sunrise + (rahu_slot - 1) * (day_len_jd / 8.0)
            rahu_e_jd = jd_sunrise + rahu_slot * (day_len_jd / 8.0)
            bhadra_intervals = _find_bhadra_intervals(jd_sunrise, jd_sunset, sid_flag)
            blocked: List[Tuple[float, float]] = [(rahu_s_jd, rahu_e_jd), *bhadra_intervals]

            # Choose exact auspicious window (clipped outside Rahu Kaal & Bhadra)
            window_note = ""
            chosen_win: Optional[Tuple[float, float]] = None
            min_jd = 20.0 / 1440.0

            if category == "griha_pravesh":
                sthira = _find_sthira_lagna_window(
                    jd_sunrise, jd_sunset, lat, lon, sid_flag, blocked
                )
                if sthira is None:
                    continue
                chosen_win = (sthira[0], sthira[1])
                window_note = f"{sthira[2]} Sthira Lagna"
            else:
                slot_jd = day_len_jd / 8.0
                for idx, cname in enumerate(DAY_CHOGHADIYA[wd]):
                    if CHOGHADIYA_META[cname][0] != "good":
                        continue
                    s_jd = jd_sunrise + idx * slot_jd
                    e_jd = s_jd + slot_jd
                    segs = _subtract_intervals((s_jd, e_jd), blocked)
                    best_seg = max(segs, key=lambda pair: pair[1] - pair[0], default=None)
                    if best_seg is not None and (best_seg[1] - best_seg[0]) >= min_jd:
                        chosen_win = best_seg
                        window_note = f"{cname} Choghadiya"
                        break
                if chosen_win is None:
                    continue

            win_s = _jd_to_local_dt(chosen_win[0], tz)
            win_e = _jd_to_local_dt(chosen_win[1], tz)

            paksha_full, _, tithi_name, _ = _tithi_display(tithi_num)
            nak_name = kundali_service.NAKSHATRAS[nak_idx]
            score = 80
            if tithi_num <= 15:
                score += 6
            if wd in (3, 4):  # Thursday / Friday boost
                score += 5
            if nak_idx in (3, 7, 12, 16, 21, 26):
                score += 5
            score = min(98, score)

            bhadra_suffix = " (Bhadra-free)" if bhadra_intervals else ""
            results.append(
                AuspiciousDateItem(
                    date=d,
                    weekday=d.strftime("%A"),
                    tithi_name=tithi_name,
                    paksha=paksha_full,
                    nakshatra_name=nak_name,
                    window_start=_fmt_clock(win_s),
                    window_end=_fmt_clock(win_e),
                    quality_score=score,
                    reason=(
                        f"{paksha_full.split()[0]} {tithi_name} with {nak_name} Nakshatra "
                        f"on {d.strftime('%A')} ({window_note}{bhadra_suffix})."
                    ),
                )
            )

    return AuspiciousDatesResponse(
        category=category,
        category_label=label,
        year=year,
        month=month,
        month_label=date(year, month, 1).strftime("%B %Y"),
        place_name=place_name,
        calendar_system=calendar_system,
        dates=results,
    )


async def get_daily_panchang(
    target_date: date,
    place_name: str,
    lat: float,
    lon: float,
    tz: float,
    ayanamsa: str = "LAHIRI",
    calendar_system: CalendarSystem = "amanta",
) -> DailyPanchangResponse:
    norm_ay = ayanamsa.strip().upper()
    # Update cache version to v4 so old entries never serve stale dates
    key = (
        f"panchang:v4:daily:{target_date.isoformat()}:"
        f"{_coord_bucket(lat, lon, tz)}:{norm_ay}:{calendar_system}"
    )

    hit = _l1_get(key)
    if hit is not None:
        return DailyPanchangResponse.model_validate(hit).model_copy(update={"cached": True})

    r_hit = await shared_cache.get_json(key)
    if r_hit is not None:
        _l1_set(key, r_hit)
        return DailyPanchangResponse.model_validate(r_hit).model_copy(update={"cached": True})

    resp = await asyncio.to_thread(
        _compute_daily_sync, target_date, place_name, lat, lon, tz, norm_ay, calendar_system
    )
    payload = resp.model_dump(mode="json")
    _l1_set(key, payload)
    await shared_cache.set_json(key, payload, _DAILY_TTL)
    return resp


async def get_hindu_calendar(
    year: int,
    month: int,
    place_name: str,
    lat: float,
    lon: float,
    tz: float,
    ayanamsa: str = "LAHIRI",
    calendar_system: CalendarSystem = "amanta",
) -> HinduCalendarResponse:
    norm_ay = ayanamsa.strip().upper()
    key = (
        f"panchang:v4:cal:{year}-{month:02d}:"
        f"{_coord_bucket(lat, lon, tz)}:{norm_ay}:{calendar_system}"
    )

    hit = _l1_get(key)
    if hit is not None:
        return HinduCalendarResponse.model_validate(hit).model_copy(update={"cached": True})

    r_hit = await shared_cache.get_json(key)
    if r_hit is not None:
        _l1_set(key, r_hit)
        return HinduCalendarResponse.model_validate(r_hit).model_copy(update={"cached": True})

    resp = await asyncio.to_thread(
        _compute_calendar_sync, year, month, place_name, lat, lon, tz, norm_ay, calendar_system
    )
    payload = resp.model_dump(mode="json")
    _l1_set(key, payload)
    await shared_cache.set_json(key, payload, _DAILY_TTL)
    return resp


async def get_festivals(
    year: int,
    month: Optional[int],
    category: Optional[FestivalCategory],
    place_name: str,
    lat: float,
    lon: float,
    tz: float,
    ayanamsa: str = "LAHIRI",
    calendar_system: CalendarSystem = "amanta",
) -> FestivalsListResponse:
    norm_ay = ayanamsa.strip().upper()
    key = f"panchang:v4:fest:{year}:{_coord_bucket(lat, lon, tz)}:{norm_ay}:{calendar_system}"

    all_festivals: Optional[List[FestivalItem]] = None
    cached = False

    hit = _l1_get(key)
    if hit is not None:
        all_festivals = [FestivalItem.model_validate(x) for x in hit["festivals"]]
        cached = True
    else:
        r_hit = await shared_cache.get_json(key)
        if r_hit is not None:
            _l1_set(key, r_hit)
            all_festivals = [FestivalItem.model_validate(x) for x in r_hit["festivals"]]
            cached = True

    if all_festivals is None:
        collected: List[FestivalItem] = []
        for m in range(1, 13):
            cal = await get_hindu_calendar(
                year, m, place_name, lat, lon, tz, norm_ay, calendar_system
            )
            for day_cell in cal.days:
                collected.extend(day_cell.festivals)
        all_festivals = collected
        payload = {"festivals": [f.model_dump(mode="json") for f in collected]}
        _l1_set(key, payload)
        await shared_cache.set_json(key, payload, _YEAR_TTL)

    filtered = all_festivals
    if month is not None:
        filtered = [f for f in filtered if f.date.month == month]
    if category is not None:
        filtered = [f for f in filtered if f.category == category]

    return FestivalsListResponse(
        year=year,
        month=month,
        place_name=place_name,
        calendar_system=calendar_system,
        festivals=filtered,
        cached=cached,
    )


async def get_auspicious_dates(
    category: MuhuratCategory,
    year: int,
    month: int,
    place_name: str,
    lat: float,
    lon: float,
    tz: float,
    ayanamsa: str = "LAHIRI",
    calendar_system: CalendarSystem = "amanta",
) -> AuspiciousDatesResponse:
    norm_ay = ayanamsa.strip().upper()
    key = (
        f"panchang:v5:muhurat:{category}:{year}-{month:02d}:"
        f"{_coord_bucket(lat, lon, tz)}:{norm_ay}:{calendar_system}"
    )

    hit = _l1_get(key)
    if hit is not None:
        return AuspiciousDatesResponse.model_validate(hit).model_copy(update={"cached": True})

    r_hit = await shared_cache.get_json(key)
    if r_hit is not None:
        _l1_set(key, r_hit)
        return AuspiciousDatesResponse.model_validate(r_hit).model_copy(update={"cached": True})

    resp = await asyncio.to_thread(
        _compute_auspicious_sync,
        category,
        year,
        month,
        place_name,
        lat,
        lon,
        tz,
        norm_ay,
        calendar_system,
    )
    payload = resp.model_dump(mode="json")
    _l1_set(key, payload)
    await shared_cache.set_json(key, payload, _YEAR_TTL)
    return resp
