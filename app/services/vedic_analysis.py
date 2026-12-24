import re
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Dict, List, Optional, Sequence, Tuple

from app.schemas.kundali import (
    AntardashaPeriod,
    HouseInfo,
    KundaliChartData,
    MahadashaPeriod,
    PlanetPosition,
)
from app.services import kundali_service

RASHI_LORDS: Dict[int, str] = {
    0: "Mars",
    1: "Venus",
    2: "Mercury",
    3: "Moon",
    4: "Sun",
    5: "Mercury",
    6: "Venus",
    7: "Mars",
    8: "Jupiter",
    9: "Saturn",
    10: "Saturn",
    11: "Jupiter",
}

_SIGN_PROFESSION_TRAITS: Dict[int, str] = {
    0: "leadership, engineering, defense, entrepreneurship, or fast-paced execution",
    1: "finance, banking, design, luxury, hospitality, or steady asset building",
    2: "communication, media, software, writing, analytics, consulting, or trade",
    3: "caregiving, public service, real estate, food/hospitality, or people-facing roles",
    4: "management, government, politics, creative direction, or authoritative roles",
    5: "software/data analysis, accounting, healthcare, auditing, or detail-oriented craft",
    6: "law, diplomacy, partnerships, design, fashion, PR, or client advisory",
    7: "research, investigation, medicine/surgery, cybersecurity, insurance, or crisis work",
    8: "teaching, higher education, law, publishing, advisory, or international work",
    9: "operations, corporate leadership, infrastructure, administration, or long-term systems",
    10: "technology, systems architecture, social impact, R&D, or large networks",
    11: "healing, arts, counseling, spirituality, film, or behind-the-scenes strategy",
}

_SIGN_MARRIAGE_TRAITS: Dict[int, str] = {
    0: "an energetic, direct, independent partner with active chemistry",
    1: "a grounded, loyal, comfort-loving, value-oriented partner",
    2: "a witty, communicative, intellectually curious, adaptable partner",
    3: "a caring, emotionally sensitive, family-focused partner",
    4: "a proud, warm-hearted, expressive, strong-willed partner",
    5: "a practical, analytical, detail-conscious, supportive partner",
    6: "a charming, diplomatic, relationship-focused, aesthetics-loving partner",
    7: "a deeply loyal, private, emotionally intense, transformative partner",
    8: "an optimistic, philosophical, freedom-loving, or well-educated partner",
    9: "a mature, career-focused, disciplined, steady partner (sometimes delayed or age-gap)",
    10: "an unconventional, friendly, intellectually independent partner",
    11: "an empathetic, gentle, intuitive, creative or spiritually inclined partner",
}

_PLANET_CAREER_FLAVOR: Dict[str, str] = {
    "Sun": "authority, government/corporate visibility, or independent leadership",
    "Moon": "public interaction, fluctuating roles, hospitality, or caring professions",
    "Mars": "technical execution, engineering, real estate, surgery, or competitive drive",
    "Mercury": "commerce, writing, coding, finance, teaching, or analytical communication",
    "Jupiter": "advisory, education, finance, law, or ethical leadership",
    "Venus": "design, arts, luxury, media, finance, or relationship-driven business",
    "Saturn": "structured discipline, steady rise after effort, operations, or law",
    "Rahu": "unconventional paths, foreign/MNC links, tech disruption, or sudden pivots",
    "Ketu": "specialized research, niche mastery, spiritual/healing work, or detached roles",
}

_PLANET_MARRIAGE_FLAVOR: Dict[str, str] = {
    "Sun": "a strong-willed partner and pride/ego balance in marriage",
    "Moon": "emotional closeness, nurturing, and sensitivity to partner's mood",
    "Mars": "passion and protectiveness, though impatience/arguments need conscious balance",
    "Mercury": "friendship, conversation, and shared intellectual interests in partnership",
    "Jupiter": "growth, wisdom, supportive values, and traditional protection in marriage",
    "Venus": "romance, harmony, affection, and appreciation for comfort together",
    "Saturn": "commitment and longevity, often favoring mature or slightly later marriage",
    "Rahu": "unconventional, cross-cultural, or strongly magnetic partnership dynamics",
    "Ketu": "spiritual bond or periods of emotional distance requiring clear communication",
}

_TOPIC_KEYWORDS: Dict[str, Tuple[str, ...]] = {
    "profession": (
        "profession",
        "career",
        "job",
        "work",
        "business",
        "occupation",
        "promotion",
        "company",
        "role",
        "field",
    ),
    "marriage": (
        "marriage",
        "marry",
        "married",
        "spouse",
        "wife",
        "husband",
        "partner",
        "relationship",
        "love",
        "arrange",
        "arranged",
        "wedding",
        "divorce",
    ),
    "education": (
        "education",
        "study",
        "studies",
        "stream",
        "subject",
        "branch",
        "course",
        "engineering",
        "medical",
        "commerce",
        "arts",
        "graduation",
        "college",
        "degree",
        "school",
        "exam",
        "academic",
    ),
    "finance": (
        "money",
        "wealth",
        "finance",
        "financial",
        "income",
        "salary",
        "rich",
        "property",
        "real estate",
        "earning",
        "earnings",
        "savings",
        "financial status",
        "money status",
        "asset",
        "assets",
        "debt",
        "loan",
    ),
    "relocation": (
        "abroad",
        "foreign",
        "travel",
        "relocat",
        "move",
        "city",
        "country",
        "settle",
    ),
    "children": (
        "kid",
        "kids",
        "child",
        "children",
        "son",
        "daughter",
        "baby",
        "babies",
        "progeny",
        "pregnancy",
        "conceive",
        "parenting",
        "family planning",
        "santan",
    ),
    "health": (
        "health",
        "illness",
        "sick",
        "disease",
        "fitness",
        "mental",
        "stress",
        "anxiety",
        "sleep",
        "wellbeing",
    ),
    "dasha": (
        "dasha",
        "mahadasha",
        "antardasha",
        "current period",
        "running period",
        "which period",
        "right now",
    ),
    "birth_info": (
        "birth date",
        "date of birth",
        "dob",
        "birthday",
        "birth time",
        "time of birth",
        "birth place",
        "place of birth",
        "my rashi",
        "moon sign",
        "nakshatra",
        "my lagna",
        "ascendant",
        "birth details",
        "profile details",
    ),
    "siblings": ("sibling", "brother", "sister", "parents", "mother", "father"),
    "manglik": (
        "manglik",
        "mangal dosha",
        "mangal dosh",
        "kuja dosha",
        "bhauma dosha",
        "mars dosha",
    ),
    "spirituality": (
        "spiritual",
        "spirituality",
        "moksha",
        "meditation",
        "religious",
        "dharma",
        "devotion",
        "bhakti",
        "enlightenment",
        "intuition",
        "intuitive",
        "peace of mind",
    ),
    "yogas": (
        "yoga",
        "dosha",
        "dosh",
        "kaal sarp",
        "kalsarp",
        "sade sati",
        "sadesati",
        "gajakesari",
        "budhaditya",
        "raj yoga",
        "raja yoga",
        "pitra",
    ),
    "remedies": (
        "remedy",
        "remedies",
        "gemstone",
        "ratna",
        "stone",
        "mantra",
        "puja",
        "lucky color",
        "lucky day",
        "upay",
    ),
    "personality": ("personality", "nature", "character", "appearance", "lagna"),
}

_TIMING_PHRASES: Tuple[str, ...] = (
    "when",
    "which year",
    "what year",
    "good year",
    "best year",
    "timeline",
    "dasha",
    "chances in",
    "happen in",
    "will i",
    "will my",
)


@dataclass(frozen=True)
class TopicConfig:
    label: str
    primary_house: int
    secondary_houses: Tuple[int, ...]
    karakas: Tuple[str, ...]
    dasha_lords: Tuple[str, ...]
    verification_question: str


_TOPIC_CONFIGS: Dict[str, TopicConfig] = {
    "profession": TopicConfig(
        label="Profession & Career",
        primary_house=10,
        secondary_houses=(6, 2, 11),
        karakas=("Saturn", "Sun", "Mercury"),
        dasha_lords=("Saturn", "Sun", "Mercury", "Mars", "Rahu"),
        verification_question=(
            "Does your actual work align with this 10th-house profile and career timing, "
            "or is your field or major career shift different?"
        ),
    ),
    "marriage": TopicConfig(
        label="Marriage & Partnerships",
        primary_house=7,
        secondary_houses=(2, 11, 5),
        karakas=("Venus", "Jupiter"),
        dasha_lords=("Venus", "Jupiter", "Moon", "Rahu", "Mars"),
        verification_question=(
            "Does this match your relationship or marriage timing and partner traits, "
            "or did things unfold differently?"
        ),
    ),
    "education": TopicConfig(
        label="Education & Learning",
        primary_house=4,
        secondary_houses=(5, 9),
        karakas=("Mercury", "Jupiter"),
        dasha_lords=("Mercury", "Jupiter", "Moon", "Ketu"),
        verification_question=(
            "Did your educational stream and key academic years line up with these periods?"
        ),
    ),
    "finance": TopicConfig(
        label="Wealth, Income & Property",
        primary_house=11,
        secondary_houses=(2, 4, 9),
        karakas=("Jupiter", "Venus"),
        dasha_lords=("Jupiter", "Venus", "Mercury", "Rahu"),
        verification_question=(
            "Do these income or property phases match your real financial turning points?"
        ),
    ),
    "relocation": TopicConfig(
        label="Home & Foreign Relocation",
        primary_house=12,
        secondary_houses=(4, 9, 3),
        karakas=("Rahu", "Moon"),
        dasha_lords=("Rahu", "Moon", "Saturn", "Jupiter"),
        verification_question=(
            "Did you move cities/countries or change homes around any of these Dasha windows?"
        ),
    ),
    "children": TopicConfig(
        label="Children & Family Planning",
        primary_house=5,
        secondary_houses=(9, 11, 2),
        karakas=("Jupiter", "Moon"),
        dasha_lords=("Jupiter", "Moon", "Venus", "Mercury"),
        verification_question=(
            "If you already have children or family plans, does this align with your experience?"
        ),
    ),
    "health": TopicConfig(
        label="Health & Wellbeing",
        primary_house=1,
        secondary_houses=(6, 8, 12),
        karakas=("Sun", "Moon", "Saturn"),
        dasha_lords=("Sun", "Moon", "Saturn", "Mars"),
        verification_question=(
            "Does this match your general energy levels and health patterns?"
        ),
    ),
    "dasha": TopicConfig(
        label="Current Dasha & Active Period",
        primary_house=1,
        secondary_houses=(9, 10),
        karakas=("Jupiter", "Saturn"),
        dasha_lords=("Jupiter", "Saturn", "Rahu", "Mercury", "Venus"),
        verification_question=(
            "Does the mood of your current Dasha period match what life feels like right now?"
        ),
    ),
    "birth_info": TopicConfig(
        label="Birth & Chart Details",
        primary_house=1,
        secondary_houses=(4, 9),
        karakas=("Sun", "Moon"),
        dasha_lords=("Sun", "Moon"),
        verification_question=(
            "Are these recorded birth details accurate, or should we test a time adjustment?"
        ),
    ),
    "siblings": TopicConfig(
        label="Siblings & Family",
        primary_house=3,
        secondary_houses=(11, 4, 2),
        karakas=("Mars", "Moon", "Sun"),
        dasha_lords=("Mars", "Moon", "Sun", "Jupiter"),
        verification_question=(
            "Does the 3rd/11th house placement reflect your sibling equation?"
        ),
    ),
    "manglik": TopicConfig(
        label="Manglik (Mangal Dosha) Check",
        primary_house=7,
        secondary_houses=(1, 4, 8, 12),
        karakas=("Mars", "Jupiter", "Venus"),
        dasha_lords=("Mars", "Venus", "Jupiter"),
        verification_question=(
            "If your birth time shifts slightly earlier or later, does it match your "
            "temperament and relationship experience?"
        ),
    ),
    "spirituality": TopicConfig(
        label="Spiritual Status & Inner Growth",
        primary_house=12,
        secondary_houses=(9, 8, 5),
        karakas=("Ketu", "Jupiter", "Moon"),
        dasha_lords=("Ketu", "Jupiter", "Moon", "Saturn"),
        verification_question=(
            "Does this spiritual inclination and inner mindset match your real life?"
        ),
    ),
    "yogas": TopicConfig(
        label="Key Yogas & Doshas",
        primary_house=1,
        secondary_houses=(4, 7, 9, 10),
        karakas=("Jupiter", "Mercury", "Sun", "Saturn"),
        dasha_lords=("Jupiter", "Mercury", "Venus", "Saturn"),
        verification_question=(
            "Do these yogas and strengths match the standout patterns in your life?"
        ),
    ),
    "remedies": TopicConfig(
        label="Favorable Colors, Days & Vedic Guidance",
        primary_house=1,
        secondary_houses=(5, 9),
        karakas=("Jupiter", "Sun", "Moon"),
        dasha_lords=("Jupiter", "Mercury", "Venus"),
        verification_question=(
            "Would you like to check how a time shift changes your Lagna and benefic lords?"
        ),
    ),
    "personality": TopicConfig(
        label="Core Temperament & Lagna",
        primary_house=1,
        secondary_houses=(9, 5),
        karakas=("Sun", "Moon"),
        dasha_lords=("Sun", "Moon", "Jupiter", "Saturn"),
        verification_question=(
            "Does this rising-sign temperament feel like your natural outer style?"
        ),
    ),
}


def detect_topics(message: str) -> List[str]:
    """Identify astrological life topics mentioned in a user message."""
    lower = message.lower()
    matched: List[str] = []
    for topic, keywords in _TOPIC_KEYWORDS.items():
        if any(kw in lower for kw in keywords):
            matched.append(topic)
    return matched


def extract_years(message: str) -> List[int]:
    """Extract 4-digit calendar years (1950..2099) mentioned in a message."""
    matches = re.findall(r"\b(19[5-9]\d|20\d{2})\b", message)
    seen: List[int] = []
    for m in matches:
        year = int(m)
        if year not in seen:
            seen.append(year)
    return seen


def is_timing_question(message: str) -> bool:
    """Return True when the user asks about timing, years, or when an event occurs."""
    lower = message.lower()
    return bool(extract_years(lower)) or any(p in lower for p in _TIMING_PHRASES)


_EXTRA_ASPECT_OFFSETS: Dict[str, Tuple[int, ...]] = {
    "Mars": (4, 8),
    "Jupiter": (5, 9),
    "Saturn": (3, 10),
    "Rahu": (5, 9),
    "Ketu": (5, 9),
}


def _houses_aspected_by(planet: PlanetPosition) -> List[int]:
    """Return D1 houses 1..12 aspected by a planet under Parashari rules."""
    offsets = (7,) + _EXTRA_ASPECT_OFFSETS.get(planet.name, ())
    return [((planet.house - 1 + offset - 1) % 12) + 1 for offset in offsets]


def compute_house_aspects(planets: List[PlanetPosition]) -> Dict[int, List[str]]:
    """Compute Parashari planetary aspects onto each house 1..12."""
    aspects: Dict[int, List[str]] = {h: [] for h in range(1, 13)}
    for p in planets:
        for target in _houses_aspected_by(p):
            aspects[target].append(p.name)
    return aspects


def _find_planet(chart: KundaliChartData, name: str) -> Optional[PlanetPosition]:
    return next((p for p in chart.planets if p.name == name), None)


def _find_house(houses: List[HouseInfo], house_number: int) -> HouseInfo:
    return next(h for h in houses if h.house_number == house_number)


def _lord_connections(chart: KundaliChartData, planet_name: str) -> Tuple[List[int], Optional[int]]:
    """Return houses ruled by planet_name and the house where it sits."""
    ruled = [h.house_number for h in chart.houses if RASHI_LORDS[h.rashi_index] == planet_name]
    pos = _find_planet(chart, planet_name)
    return ruled, (pos.house if pos else None)


def _score_lord_for_topic(chart: KundaliChartData, lord_name: str, cfg: TopicConfig) -> int:
    target_houses = {cfg.primary_house, *cfg.secondary_houses}
    ruled, placed = _lord_connections(chart, lord_name)
    score = 0
    if cfg.primary_house in ruled or placed == cfg.primary_house:
        score += 3
    if any(h in target_houses for h in ruled):
        score += 2
    if placed in target_houses:
        score += 2
    if lord_name in cfg.karakas:
        score += 2

    # For marriage, also check D9 7th house lord/occupants and conjunction with 7th lord / Venus
    if cfg.primary_house == 7 and chart.navamsa_houses:
        d9_7th = _find_house(chart.navamsa_houses, 7)
        d9_7th_lord = RASHI_LORDS[d9_7th.rashi_index]
        d9_occupants = {p.rstrip("*") for p in d9_7th.planets}
        if lord_name == d9_7th_lord or lord_name in d9_occupants:
            score += 2
        h7 = _find_house(chart.houses, 7)
        lord7 = RASHI_LORDS[h7.rashi_index]
        lord7_pos = _find_planet(chart, lord7)
        venus_pos = _find_planet(chart, "Venus")
        if placed is not None and (
            (lord7_pos and placed == lord7_pos.house)
            or (venus_pos and placed == venus_pos.house)
        ):
            score += 1
    return score


def _explain_window_reason(
    chart: KundaliChartData,
    m_lord: str,
    a_lord: str,
    topic: str,
    is_current: bool,
) -> str:
    """Short plain-English reason why a Dasha window activates a topic."""
    cfg = _TOPIC_CONFIGS.get(topic, _TOPIC_CONFIGS["personality"])
    notes: List[str] = []
    if is_current:
        notes.append("active now")

    target_set = {cfg.primary_house, *cfg.secondary_houses}
    for lord in (a_lord, m_lord):
        ruled, placed = _lord_connections(chart, lord)
        if cfg.primary_house in ruled:
            notes.append(f"{lord} rules House {cfg.primary_house}")
            break
        if placed == cfg.primary_house:
            notes.append(f"{lord} sits in House {cfg.primary_house}")
            break
        if lord in cfg.karakas:
            notes.append(f"{lord} is a natural indicator")
            break
        if any(h in target_set for h in ruled) or placed in target_set:
            notes.append(f"{lord} links to supporting houses")
            break

    if topic == "marriage" and chart.navamsa_houses:
        d9_7th = _find_house(chart.navamsa_houses, 7)
        if any(p.rstrip("*") == a_lord for p in d9_7th.planets):
            notes.append(f"{a_lord} sits in D9 7th house")

    return f" ({', '.join(notes)})" if notes else ""


def find_topic_timing_windows(
    chart: KundaliChartData,
    topic: str,
    max_windows: int = 5,
    upcoming_only: bool = False,
    lookback_years: int = 0,
) -> List[str]:
    """Find realistic Mahadasha/Antardasha windows activating a life topic."""
    cfg = _TOPIC_CONFIGS.get(topic, _TOPIC_CONFIGS["personality"])
    today = date.today()
    birth_year = chart.calculated_date.year
    min_age = (
        20
        if topic == "marriage"
        else 14
        if topic == "education"
        else 18
        if topic in ("profession", "finance")
        else 10
    )
    min_year = birth_year + min_age
    if lookback_years > 0:
        min_year = max(min_year, today.year - lookback_years)

    if upcoming_only:
        min_year = max(min_year, today.year)
        max_year = (
            max(birth_year + 42, today.year + 14)
            if topic == "marriage"
            else today.year + 15
        )
    elif topic == "education":
        max_year = birth_year + 30
    elif topic == "marriage":
        max_year = max(birth_year + 42, today.year + 10)
    else:
        max_year = birth_year + 65

    scored_windows: List[Tuple[int, date, str]] = []
    for m in chart.mahadashas:
        m_score = _score_lord_for_topic(chart, m.lord, cfg)
        for a in m.antardashas:
            if a.end_date.year < min_year or a.start_date.year > max_year:
                continue
            if upcoming_only and a.end_date < today:
                continue
            a_score = _score_lord_for_topic(chart, a.lord, cfg)
            total = m_score + a_score
            # Prefer recent/active and near-term windows over far-future periods
            dist_years = abs(a.start_date.year - today.year)
            nearness_bonus = (
                3 if dist_years <= 4 else 2 if dist_years <= 8 else 1 if dist_years <= 14 else 0
            )
            if a.is_current or a.start_date <= today <= a.end_date:
                nearness_bonus += 2
            rank_score = total + nearness_bonus
            if total >= 3:
                start_age = max(0, a.start_date.year - birth_year)
                end_age = max(start_age, a.end_date.year - birth_year)
                age_str = (
                    f"age {start_age}"
                    if start_age == end_age
                    else f"age {start_age}–{end_age}"
                )
                reason = _explain_window_reason(chart, m.lord, a.lord, topic, a.is_current)
                label = (
                    f"{a.start_date.strftime('%b %Y')} – {a.end_date.strftime('%b %Y')} "
                    f"({age_str}): "
                    f"{m.lord} Mahadasha / {a.lord} Antardasha{reason}"
                )
                scored_windows.append((rank_score, a.start_date, label))

    scored_windows.sort(key=lambda item: (-item[0], item[1]))
    top = sorted(scored_windows[:max_windows], key=lambda item: item[1])
    return [item[2] for item in top]


def _describe_lord_role(chart: KundaliChartData, lord_name: str) -> str:
    ruled, placed = _lord_connections(chart, lord_name)
    pos = _find_planet(chart, lord_name)
    parts: List[str] = []
    if ruled:
        parts.append(f"rules House {', '.join(str(h) for h in ruled)}")
    if pos:
        parts.append(
            f"sits in House {pos.house} ({pos.rashi_name.split(' ')[0]}, "
            f"D9 {pos.navamsa_rashi_name.split(' ')[0]})"
        )
    elif placed:
        parts.append(f"sits in House {placed}")
    return ", ".join(parts)


def analyze_year_in_chart(
    chart: KundaliChartData,
    year: int,
    topics: List[str],
) -> str:
    """Analyze a specific calendar year using active Mahadasha/Antardasha and chart houses."""
    year_start = date(year, 1, 1)
    year_end = date(year, 12, 31)
    birth_year = chart.calculated_date.year

    if year < birth_year:
        return (
            f"Year {year} is before the recorded birth date ({chart.calculated_date}), "
            f"so no Dashas apply yet."
        )

    lines: List[str] = [f"Year {year} Analysis ({chart.lagna.rashi_name} Lagna Chart)"]
    overlapping_maha = [
        m for m in chart.mahadashas
        if m.start_date <= year_end and m.end_date >= year_start
    ]
    if not overlapping_maha:
        lines.append(f"• No Mahadasha period covers {year} in the 120-year cycle.")
        return "\n".join(lines)

    active_antars: List[Tuple[str, str, date, date]] = []
    for m in overlapping_maha:
        lines.append(
            f"• Mahadasha in {year}: {m.lord} ({m.start_date.strftime('%b %Y')} – "
            f"{m.end_date.strftime('%b %Y')}) — {_describe_lord_role(chart, m.lord)}."
        )
        for a in m.antardashas:
            if a.start_date <= year_end and a.end_date >= year_start:
                active_antars.append((m.lord, a.lord, a.start_date, a.end_date))
                lines.append(
                    f"• Antardasha: {a.lord} ({a.start_date.strftime('%b %Y')} – "
                    f"{a.end_date.strftime('%b %Y')}) — {_describe_lord_role(chart, a.lord)}."
                )

    focus_topics = topics or ["personality"]
    for topic in focus_topics[:2]:
        cfg = _TOPIC_CONFIGS.get(topic, _TOPIC_CONFIGS["personality"])
        target_houses = {cfg.primary_house, *cfg.secondary_houses}
        h_info = _find_house(chart.houses, cfg.primary_house)
        h_lord = RASHI_LORDS[h_info.rashi_index]

        matching_lords: List[str] = []
        for m_lord, a_lord, _, _ in active_antars:
            for lord in (m_lord, a_lord):
                ruled, placed = _lord_connections(chart, lord)
                if (
                    any(h in target_houses for h in ruled)
                    or placed in target_houses
                    or lord in cfg.karakas
                    or lord == h_lord
                ):
                    if lord not in matching_lords:
                        matching_lords.append(lord)

        if topic != "personality":
            if matching_lords:
                lines.append(
                    f"• {cfg.label} in {year}: Strong connection via {', '.join(matching_lords)} "
                    f"(activating House {cfg.primary_house} in {h_info.rashi_name}, lord {h_lord})."
                )
            else:
                windows = find_topic_timing_windows(chart, topic, max_windows=3)
                window_text = "; ".join(windows) if windows else "adjacent Dasha transitions"
                lines.append(
                    f"• {cfg.label} in {year}: Moderate/indirect period — {year}'s Dasha lords "
                    f"do not directly rule or occupy House {cfg.primary_house} "
                    f"({h_info.rashi_name}). Stronger {cfg.label.lower()} windows in this chart: "
                    f"{window_text}."
                )

    current_year = date.today().year
    if year <= current_year:
        lines.append(
            f"• Rectification Check: Did a major event happen in {year}? If yes or no doesn't "
            f"fit your real life, tell me what happened in {year} so we can adjust the time."
        )
    else:
        primary_h = _TOPIC_CONFIGS[focus_topics[0]].primary_house
        lines.append(f"• Sensitivity: {_sensitivity_note(chart, primary_h)}")

    return "\n".join(lines)


def _sensitivity_note(chart: KundaliChartData, primary_house: int) -> str:
    lagna_deg = chart.lagna.degree_in_sign
    lagna_margin = min(lagna_deg, 30.0 - lagna_deg)
    real_transitions = [
        t
        for t in chart.nearby_transitions
        if t.rashi_name != chart.lagna.rashi_name
        or t.navamsa_rashi_name != chart.lagna.navamsa_rashi_name
    ]
    nearest = min(
        real_transitions,
        key=lambda t: abs(t.shift_minutes),
        default=None,
    )
    if nearest is None:
        return (
            f"Lagna sits at {chart.lagna.degree_formatted} in {chart.lagna.rashi_name} "
            f"({lagna_margin:.1f}° from the sign edge)."
        )

    lagna_changed = nearest.rashi_name != chart.lagna.rashi_name
    if lagna_changed:
        return (
            f"Shifting birth time by {nearest.shift_minutes:+d} min ({nearest.time_str}) "
            f"changes Lagna to {nearest.rashi_name}, rotating House {primary_house} "
            "into another sign."
        )
    return (
        f"Shifting by {nearest.shift_minutes:+d} min ({nearest.time_str}) keeps "
        f"{chart.lagna.rashi_name} Lagna but moves D9 Navamsa Lagna to "
        f"{nearest.navamsa_rashi_name}."
    )


_PLANET_EDUCATION_STREAMS: Dict[str, str] = {
    "Mercury": "Computer Science / IT, Commerce, Accounting, Data Analytics, or Communications",
    "Mars": "Engineering (Mechanical/Electrical/CS), Medicine / Surgery, or Defense",
    "Jupiter": "Law, Management / MBA, Economics, Finance, Teaching, or Humanities",
    "Venus": "Architecture, Design, Media, Arts, Hospitality, or Banking",
    "Saturn": "Systems Engineering, Operations, Law, Administration, or Applied Sciences",
    "Sun": "Political Science, Government / Civil Services, Management, or Medicine",
    "Moon": "Psychology, Medicine / Healthcare, Literature, or Hospitality",
    "Rahu": "Emerging Tech / AI, Foreign Studies, Biotechnology, or Mass Media",
    "Ketu": "Pure Mathematics, Deep Research, Specialized Tech, or Philosophy",
}


def _assess_education_stream(
    chart: KundaliChartData,
    aspects: Dict[int, List[str]],
) -> List[str]:
    h4 = _find_house(chart.houses, 4)
    h5 = _find_house(chart.houses, 5)
    h9 = _find_house(chart.houses, 9)
    lord4 = RASHI_LORDS[h4.rashi_index]
    lord5 = RASHI_LORDS[h5.rashi_index]
    lord9 = RASHI_LORDS[h9.rashi_index]
    lord4_pos = _find_planet(chart, lord4)
    lord5_pos = _find_planet(chart, lord5)
    mercury = _find_planet(chart, "Mercury")
    jupiter = _find_planet(chart, "Jupiter")

    planet_scores: Dict[str, int] = {}
    for planet, pts in ((lord5, 4), (lord4, 4), (lord9, 2), ("Mercury", 3), ("Jupiter", 2)):
        planet_scores[planet] = planet_scores.get(planet, 0) + pts
    for occ in h5.planets + h4.planets:
        clean = occ.rstrip("*")
        boost = 2 if clean == "Sun" else 3
        planet_scores[clean] = planet_scores.get(clean, 0) + boost
    for asp in aspects.get(5, []):
        planet_scores[asp] = planet_scores.get(asp, 0) + 1

    ranked_planets = [
        p
        for p, _ in sorted(planet_scores.items(), key=lambda x: (-x[1], x[0]))
        if p in _PLANET_EDUCATION_STREAMS
    ]
    stream_ideas = [_PLANET_EDUCATION_STREAMS[p] for p in ranked_planets[:2]]

    lord4_where = (
        f"placed in House {lord4_pos.house} ({lord4_pos.rashi_name.split(' ')[0]})"
        if lord4_pos
        else ""
    )
    lord5_where = (
        f"placed in House {lord5_pos.house} ({lord5_pos.rashi_name.split(' ')[0]})"
        if lord5_pos
        else ""
    )
    merc_note = (
        f"Mercury in House {mercury.house} ({mercury.rashi_name.split(' ')[0]})"
        if mercury
        else ""
    )
    jup_note = (
        f"Jupiter in House {jupiter.house} ({jupiter.rashi_name.split(' ')[0]})"
        if jupiter
        else ""
    )

    study_windows: List[str] = []
    birth_year = chart.calculated_date.year
    for m in chart.mahadashas:
        for a in m.antardashas:
            if birth_year + 15 <= a.start_date.year <= birth_year + 26:
                study_windows.append(
                    f"{a.start_date.year}–{a.end_date.year} ({m.lord}/{a.lord})"
                )

    result = [
        f"• In Simple Words: Your chart strongest fits {stream_ideas[0]}"
        + (f", with secondary alignment in {stream_ideas[1]}." if len(stream_ideas) > 1 else "."),
        f"• Likely Education Stream: {' / '.join(stream_ideas)}.",
        f"• Academic Houses: 4th (school/foundation) in {h4.rashi_name.split(' ')[0]} "
        f"(lord {lord4} {lord4_where}), 5th (degree/intellect) in {h5.rashi_name.split(' ')[0]} "
        f"(lord {lord5} {lord5_where}), 9th (higher study) in {h9.rashi_name.split(' ')[0]}.",
        f"• Intellect Karakas: {merc_note}; {jup_note}.",
    ]
    if study_windows:
        result.append(
            f"• Key College / Degree Years (Age 15–26): {', '.join(study_windows[:4])}."
        )
    return result


def _assess_marriage_type(
    chart: KundaliChartData,
    aspects: Dict[int, List[str]],
) -> Tuple[str, str]:
    h7 = _find_house(chart.houses, 7)
    h5 = _find_house(chart.houses, 5)
    lord7 = RASHI_LORDS[h7.rashi_index]
    lord5 = RASHI_LORDS[h5.rashi_index]
    lord7_pos = _find_planet(chart, lord7)
    lord5_pos = _find_planet(chart, lord5)
    venus = _find_planet(chart, "Venus")
    d9_7th = _find_house(chart.navamsa_houses, 7)

    love_reasons: List[str] = []
    arranged_reasons: List[str] = []
    love_score = 0
    arranged_score = 0

    h7_clean = [p.rstrip("*") for p in h7.planets]
    h5_clean = [p.rstrip("*") for p in h5.planets]
    h7_aspects = aspects.get(7, [])

    if lord7_pos and lord7_pos.house in (5, 11):
        love_score += 2
        love_reasons.append(f"7th lord {lord7} sits in House {lord7_pos.house}")
    if lord5_pos and lord5_pos.house in (7, 11):
        love_score += 2
        love_reasons.append(f"5th lord {lord5} sits in House {lord5_pos.house}")
    if "Venus" in h5_clean or "Venus" in h7_clean or (venus and venus.house in (5, 7, 11)):
        love_score += 1
        love_reasons.append(f"Venus links to House {venus.house if venus else 7}")
    if "Rahu" in h7_clean or "Rahu" in h7_aspects:
        love_score += 2
        love_reasons.append("Rahu influences the 7th house")
    if "Mars" in h7_clean and "Venus" in h7_clean:
        love_score += 1
        love_reasons.append("Venus-Mars link in the 7th")
    d9_love_planets = [
        p.rstrip("*") for p in d9_7th.planets if p.rstrip("*") in ("Venus", "Rahu")
    ]
    if d9_love_planets:
        love_score += 1
        love_reasons.append(f"{'/'.join(d9_love_planets)} in D9 7th house")

    if lord7_pos and lord7_pos.house in (2, 4, 9):
        arranged_score += 2
        arranged_reasons.append(f"7th lord {lord7} sits in family/dharma House {lord7_pos.house}")
    if "Jupiter" in h7_clean or "Jupiter" in h7_aspects:
        arranged_score += 2
        arranged_reasons.append("Jupiter influences the 7th house")
    if "Saturn" in h7_clean or "Saturn" in h7_aspects:
        arranged_score += 1
        arranged_reasons.append("Saturn stabilizes the 7th house")
    if lord7_pos and lord7_pos.house == 7:
        arranged_score += 1
        arranged_reasons.append(f"7th lord {lord7} occupies its own 7th house")

    d9_7th_lord = RASHI_LORDS[d9_7th.rashi_index]
    d9_5th = _find_house(chart.navamsa_houses, 5)
    d9_7th_lord_pos = next(
        (
            h.house_number
            for h in chart.navamsa_houses
            if any(p.rstrip("*") == d9_7th_lord for p in h.planets)
        ),
        None,
    )
    if d9_7th_lord_pos in (5, 11) or any(
        p.rstrip("*") == d9_7th_lord for p in d9_5th.planets
    ):
        love_score += 1
        love_reasons.append(f"D9 7th lord {d9_7th_lord} connects with love/gains houses")
    elif d9_7th_lord_pos in (2, 4, 9):
        arranged_score += 1
        arranged_reasons.append(f"D9 7th lord {d9_7th_lord} links to family/tradition")

    h9_lord = RASHI_LORDS[_find_house(chart.houses, 9).rashi_index]
    h9_lord_pos = _find_planet(chart, h9_lord)
    if h9_lord_pos and h9_lord_pos.house == 7:
        arranged_score += 1
        arranged_reasons.append(f"9th lord {h9_lord} sits in House 7")

    is_love = (love_score, len(love_reasons)) > (arranged_score, len(arranged_reasons))
    if is_love:
        verdict = "Love Marriage"
        primary_reasons = love_reasons or arranged_reasons
    else:
        verdict = "Arranged Marriage"
        primary_reasons = arranged_reasons or love_reasons

    reason_text = (
        "; ".join(primary_reasons[:3])
        if primary_reasons
        else "5th, 7th, and 9th house placements"
    )
    return verdict, reason_text


def _active_dasha_note(
    chart: KundaliChartData,
    target_houses: Tuple[int, ...],
    karakas: Tuple[str, ...],
    topic_label: str,
) -> str:
    """Summarize in plain English how the current Dasha period affects a life area."""
    active_maha = next((m for m in chart.mahadashas if m.is_current), None)
    if not active_maha:
        return ""
    active_antar = next((a for a in active_maha.antardashas if a.is_current), None)
    period_name = (
        f"{active_maha.lord} Mahadasha / {active_antar.lord} Antardasha"
        if active_antar
        else f"{active_maha.lord} Mahadasha"
    )
    target_set = set(target_houses)
    lords_to_check = (active_maha.lord, active_antar.lord) if active_antar else (active_maha.lord,)
    connected = False
    for lord in lords_to_check:
        ruled, placed = _lord_connections(chart, lord)
        if any(h in target_set for h in ruled) or placed in target_set or lord in karakas:
            connected = True
            break

    if connected:
        return (
            f"Right now you are in {period_name}, which actively supports and triggers "
            f"{topic_label.lower()} changes."
        )
    return (
        f"Right now you are in {period_name}, which is a moderate/steady phase for "
        f"{topic_label.lower()} without major sudden shifts."
    )


def _assess_finance_plain(
    chart: KundaliChartData,
    aspects: Dict[int, List[str]],
) -> List[str]:
    h2 = _find_house(chart.houses, 2)
    h4 = _find_house(chart.houses, 4)
    h11 = _find_house(chart.houses, 11)
    lord2 = RASHI_LORDS[h2.rashi_index]
    lord4 = RASHI_LORDS[h4.rashi_index]
    lord11 = RASHI_LORDS[h11.rashi_index]
    lord2_pos = _find_planet(chart, lord2)
    lord4_pos = _find_planet(chart, lord4)
    lord11_pos = _find_planet(chart, lord11)
    jupiter = _find_planet(chart, "Jupiter")

    h11_clean = [p.rstrip("*") for p in h11.planets]
    h2_clean = [p.rstrip("*") for p in h2.planets]
    h11_aspects = aspects.get(11, [])

    # Overall financial pattern in everyday English
    strength_notes: List[str] = []
    caution_notes: List[str] = []

    if len(h11_clean) >= 2:
        strength_notes.append(
            f"strong earning drive with potential for multiple income sources "
            f"({len(h11_clean)} planets active in your income house)"
        )
    elif lord11_pos and lord11_pos.house in (1, 2, 4, 5, 7, 9, 10, 11):
        strength_notes.append("steady and supportive income flow")
    elif lord11_pos and lord11_pos.house in (6, 8, 12):
        caution_notes.append(
            "earnings come through hard work or irregular/foreign channels "
            "rather than effortless flow"
        )

    if lord2_pos and lord2_pos.house in (1, 2, 4, 5, 9, 10, 11):
        strength_notes.append("good ability to save and build family wealth over time")
    elif lord2_pos and lord2_pos.house in (6, 8, 12):
        caution_notes.append("expenses can rise easily, so keeping structured savings is important")

    if any(p in h11_clean or p in h2_clean or p in h11_aspects for p in ("Rahu", "Mars")):
        caution_notes.append(
            "income and spending can swing up and down, so avoiding impulsive risks helps"
        )
    if "Saturn" in h11_clean or "Saturn" in h2_clean or (
        lord11 == "Saturn" or lord2 == "Saturn"
    ):
        strength_notes.append("wealth grows slowly at first and becomes much steadier with age")
    if jupiter and jupiter.house in (1, 2, 4, 5, 9, 10, 11):
        strength_notes.append("Jupiter supports wise financial judgment and recovery from dips")

    if not strength_notes:
        strength_notes.append("a balanced, steady financial path shaped by consistent effort")

    outlook = "In Simple Words: Your chart shows " + "; ".join(strength_notes[:2]) + "."
    if caution_notes:
        outlook += " Keep in mind that " + caution_notes[0] + "."

    # Practical money & property summary
    source_hint = _SIGN_PROFESSION_TRAITS.get(h11.rashi_index, "diverse practical work")
    property_hint = (
        "Property and vehicle comfort look well-supported"
        if (lord4_pos and lord4_pos.house in (1, 2, 4, 5, 9, 10, 11)) or h4.planets
        else "Property/real-estate gains usually happen gradually or during supportive Dasha phases"
    )
    dasha_note = _active_dasha_note(
        chart, (2, 4, 9, 11), ("Jupiter", "Venus"), "Wealth, Income & Property"
    )

    lines = [
        f"• {outlook}",
        f"• How Money & Assets Build: Best earning channels align with {source_hint}. "
        f"{property_hint}. {dasha_note}".strip(),
    ]
    finance_windows = find_topic_timing_windows(
        chart, "finance", max_windows=3, upcoming_only=True
    )
    if not finance_windows:
        finance_windows = find_topic_timing_windows(chart, "finance", max_windows=3)
    if finance_windows:
        lines.append("• Key Income / Property Phases:")
        for w in finance_windows:
            lines.append(f"  - {w}")

    lines.append(
        f"• Chart Basis: House 11 (income) in {h11.rashi_name} led by {lord11} "
        f"(in House {lord11_pos.house if lord11_pos else '?'}); "
        f"House 2 (savings) in {h2.rashi_name} led by {lord2}; "
        f"House 4 (property) in {h4.rashi_name} led by {lord4}."
    )
    return lines


def _assess_relocation_plain(
    chart: KundaliChartData,
    user_message: str = "",
) -> List[str]:
    h4 = _find_house(chart.houses, 4)
    h9 = _find_house(chart.houses, 9)
    h12 = _find_house(chart.houses, 12)
    lord4 = RASHI_LORDS[h4.rashi_index]
    lord12 = RASHI_LORDS[h12.rashi_index]
    lord4_pos = _find_planet(chart, lord4)
    lord12_pos = _find_planet(chart, lord12)
    rahu = _find_planet(chart, "Rahu")

    away_signals = 0
    reasons: List[str] = []
    if lord4_pos and lord4_pos.house in (3, 7, 9, 12):
        away_signals += 1
        reasons.append("your home planet connects with travel/distant places")
    if h12.planets:
        away_signals += 1
        reasons.append("your foreign/relocation house is active")
    if rahu and rahu.house in (4, 9, 12):
        away_signals += 1
        reasons.append("Rahu encourages living away from your birthplace")

    if away_signals >= 2:
        summary = (
            "In Simple Words: There are strong chances of moving cities or living abroad/away "
            "from your birthplace for study or work, because " + " and ".join(reasons[:2]) + "."
        )
    elif away_signals == 1:
        summary = (
            "In Simple Words: You are mostly rooted near home, though temporary relocation or "
            "work travel comes up during specific periods (" + reasons[0] + ")."
        )
    else:
        summary = (
            "In Simple Words: Your chart favors stability near your hometown or family base, "
            "with occasional travel rather than permanent foreign settlement."
        )

    reloc_windows = find_topic_timing_windows(
        chart, "relocation", max_windows=3, upcoming_only=True
    )
    lower_msg = user_message.lower()
    if (is_timing_question(user_message) or "when" in lower_msg) and reloc_windows:
        top_w = reloc_windows[0].split(":")[0]
        summary = (
            f"In Simple Words: Your strongest upcoming relocation/travel window is {top_w}"
            + (f" (followed by {reloc_windows[1].split(':')[0]})" if len(reloc_windows) > 1 else "")
            + ". "
            + summary.replace("In Simple Words: ", "")
        )

    dasha_note = _active_dasha_note(chart, (3, 4, 9, 12), ("Rahu", "Moon"), "Relocation")
    lines = [
        f"• {summary}",
        f"• Current Timing: {dasha_note}" if dasha_note else "• Current Timing: Steady.",
    ]
    if reloc_windows:
        lines.append("• Key Relocation / Travel Windows:")
        for w in reloc_windows:
            lines.append(f"  - {w}")
    lines.append(
        f"• Chart Basis: House 12 (foreign/away) in {h12.rashi_name} led by {lord12} "
        f"(in House {lord12_pos.house if lord12_pos else '?'}); "
        f"House 4 (home) in {h4.rashi_name}; House 9 (long travel) in {h9.rashi_name}."
    )
    return lines


def _assess_siblings_plain(chart: KundaliChartData) -> List[str]:
    h3 = _find_house(chart.houses, 3)
    h11 = _find_house(chart.houses, 11)
    lord3 = RASHI_LORDS[h3.rashi_index]
    lord3_pos = _find_planet(chart, lord3)
    occupants = ", ".join(h3.planets) if h3.planets else "no planets"
    return [
        f"• In Simple Words: Sibling bonding and shared support depend on your 3rd house "
        f"({h3.rashi_name}) and 11th house ({h11.rashi_name}). "
        + (
            "Having planets directly in the 3rd house makes sibling ties an active, noticeable "
            "part of your life."
            if h3.planets
            else "With no planets in the 3rd house, your relationship with siblings stays "
            "relatively independent and low-drama."
        ),
        f"• Chart Basis: House 3 in {h3.rashi_name} (led by {lord3} in House "
        f"{lord3_pos.house if lord3_pos else '?'}, occupants: {occupants}); "
        f"House 11 (elder siblings) in {h11.rashi_name}.",
    ]


def _assess_personality_plain(chart: KundaliChartData) -> List[str]:
    lagna_name = chart.lagna.rashi_name
    moon = _find_planet(chart, "Moon")
    sun = _find_planet(chart, "Sun")
    lord1 = RASHI_LORDS[chart.lagna.rashi_index]
    lord1_pos = _find_planet(chart, lord1)
    moon_str = f"{moon.rashi_name} ({moon.nakshatra})" if moon else "Unknown"
    return [
        f"• In Simple Words: With {lagna_name} rising, people first notice your {lagna_name} "
        f"style, while your inner feelings and daily mindset are guided by Moon in {moon_str}. "
        f"As you mature, your {chart.lagna.navamsa_rashi_name} Navamsa adds more of its traits.",
        f"• Chart Basis: House 1 (Lagna) in {lagna_name} at {chart.lagna.degree_formatted}, "
        f"ruled by {lord1} (in House {lord1_pos.house if lord1_pos else '?'}); "
        f"Sun in House {sun.house if sun else '?'}; D9 Navamsa Lagna in "
        f"{chart.lagna.navamsa_rashi_name}.",
    ]


def _assess_children_plain(chart: KundaliChartData, aspects: Dict[int, List[str]]) -> List[str]:
    h5 = _find_house(chart.houses, 5)
    lord5 = RASHI_LORDS[h5.rashi_index]
    lord5_pos = _find_planet(chart, lord5)
    jupiter = _find_planet(chart, "Jupiter")
    d9_5th = _find_house(chart.navamsa_houses, 5)
    h5_clean = [p.rstrip("*") for p in h5.planets]
    h5_aspects = aspects.get(5, [])

    supportive = 0
    cautious = 0
    if any(p in h5_clean or p in h5_aspects for p in ("Jupiter", "Moon", "Venus", "Mercury")):
        supportive += 1
    if lord5_pos and lord5_pos.house in (1, 2, 4, 5, 7, 9, 10, 11):
        supportive += 1
    if jupiter and jupiter.house in (1, 2, 4, 5, 7, 9, 10, 11):
        supportive += 1
    if any(p in h5_clean for p in ("Saturn", "Ketu", "Rahu")):
        cautious += 1
    if lord5_pos and lord5_pos.house in (6, 8, 12):
        cautious += 1

    if supportive >= cautious + 1:
        outlook = (
            "In Simple Words: Astrology shows supportive potential for children rather than a "
            "fixed exact number (since personal choice and a partner's chart also matter). "
            "Traditional indicators in this chart lean smoothly toward 1–2 or more children "
            "with a warm, supportive bond."
        )
    else:
        outlook = (
            "In Simple Words: Astrology does not lock in a single exact number of kids, because "
            "personal choices and a partner's chart matter too. In this chart, timing around "
            "children looks more deliberate or slightly delayed, often leaning toward 1–2 "
            "children with strong focus on their upbringing."
        )

    dasha_note = _active_dasha_note(
        chart, (5, 9, 11, 2), ("Jupiter", "Moon"), "Children & Family Planning"
    )
    lines = [
        f"• {outlook}",
        f"• Current Phase: {dasha_note}" if dasha_note else "",
    ]
    child_windows = find_topic_timing_windows(
        chart, "children", max_windows=3, upcoming_only=True
    )
    if not child_windows:
        child_windows = find_topic_timing_windows(chart, "children", max_windows=3)
    if child_windows:
        lines.append("• Supportive Family / Children Windows:")
        for w in child_windows:
            lines.append(f"  - {w}")

    lines.append(
        f"• Chart Basis: House 5 (children) in {h5.rashi_name} led by {lord5} "
        f"(in House {lord5_pos.house if lord5_pos else '?'}); "
        f"Jupiter in House {jupiter.house if jupiter else '?'}; "
        f"D9 5th house in {d9_5th.rashi_name}."
    )
    return [line for line in lines if line]


def _assess_health_plain(chart: KundaliChartData) -> List[str]:
    h1 = _find_house(chart.houses, 1)
    h6 = _find_house(chart.houses, 6)
    lord1 = RASHI_LORDS[h1.rashi_index]
    lord6 = RASHI_LORDS[h6.rashi_index]
    lord1_pos = _find_planet(chart, lord1)
    moon = _find_planet(chart, "Moon")
    sun = _find_planet(chart, "Sun")

    vitality = (
        "steady baseline energy and decent recovery"
        if lord1_pos and lord1_pos.house in (1, 4, 5, 7, 9, 10, 11)
        else "sensitivity to overwork or stress, making sleep and daily routine extra important"
    )
    mind_note = (
        f"Mental peace and rest depend heavily on Moon in House {moon.house} "
        f"({moon.rashi_name.split(' ')[0]})."
        if moon
        else ""
    )
    dasha_note = _active_dasha_note(
        chart, (1, 6, 8, 12), ("Sun", "Moon", "Saturn"), "Health & Wellbeing"
    )
    return [
        f"• In Simple Words: Your chart indicates {vitality}. {mind_note} {dasha_note}".strip(),
        f"• Chart Basis: House 1 (vitality) in {h1.rashi_name} led by {lord1} "
        f"(in House {lord1_pos.house if lord1_pos else '?'}); "
        f"House 6 (daily routine/immunity) in {h6.rashi_name} led by {lord6}; "
        f"Sun in House {sun.house if sun else '?'}. "
        "(Note: Astrology reflects general tendencies, not medical advice.)",
    ]


def _assess_dasha_plain(chart: KundaliChartData) -> List[str]:
    active_maha = next((m for m in chart.mahadashas if m.is_current), None)
    if not active_maha:
        return ["• In Simple Words: No active Dasha window found for today's date."]
    active_antar = next((a for a in active_maha.antardashas if a.is_current), None)
    m_ruled, m_placed = _lord_connections(chart, active_maha.lord)

    lines = [
        f"• In Simple Words: Right now you are running {active_maha.lord} Mahadasha "
        f"({active_maha.start_date.strftime('%b %Y')} – {active_maha.end_date.strftime('%b %Y')})"
        + (
            f" and {active_antar.lord} Antardasha "
            f"({active_antar.start_date.strftime('%b %Y')} – "
            f"{active_antar.end_date.strftime('%b %Y')})."
            if active_antar
            else "."
        ),
        f"• Main Focus Right Now: {active_maha.lord} activates House "
        f"{m_placed or '?'} (rules House {', '.join(str(h) for h in m_ruled) or '—'}), "
        f"bringing themes of {_PLANET_EVENT_FLAVOR.get(active_maha.lord, 'steady change')}.",
    ]
    if active_antar:
        a_ruled, a_placed = _lord_connections(chart, active_antar.lord)
        lines.append(
            f"• Short-Term Sub-Period ({active_antar.lord}): Activates House {a_placed or '?'} "
            f"(rules House {', '.join(str(h) for h in a_ruled) or '—'}), adding "
            f"{_PLANET_EVENT_FLAVOR.get(active_antar.lord, 'focused shifts')}."
        )
    return lines


def _assess_birth_info_plain(chart: KundaliChartData, profile_name: str = "Native") -> List[str]:
    moon = _find_planet(chart, "Moon")
    moon_str = (
        f"{moon.rashi_name} ({moon.nakshatra} Nakshatra, Pada {moon.pada})"
        if moon
        else "Unknown"
    )
    return [
        f"• In Simple Words: This Kundali for {profile_name} is calculated for "
        f"{chart.calculated_date.isoformat()} at {chart.calculated_time.strftime('%H:%M')} "
        f"in {chart.place_name} ({chart.ayanamsa} Ayanamsa).",
        f"• Core Signs: Lagna (Ascendant) is {chart.lagna.rashi_name} at "
        f"{chart.lagna.degree_formatted}, Moon Rashi is {moon_str}, and D9 Navamsa Lagna is "
        f"{chart.lagna.navamsa_rashi_name}.",
    ]


def analyze_planet_or_house(chart: KundaliChartData, message: str) -> Optional[str]:
    """Answer questions asking directly about a specific planet or house (1..12)."""
    lower = message.lower()
    for p in chart.planets:
        if re.search(rf"\b{p.name.lower()}\b", lower):
            ruled, placed = _lord_connections(chart, p.name)
            ruled_str = ", ".join(f"House {h}" for h in ruled) if ruled else "no signs (node)"
            flavor = _PLANET_EVENT_FLAVOR.get(p.name, "notable life themes")
            return (
                f"{p.name} in Your Chart ({chart.lagna.rashi_name} Lagna)\n"
                f"• In Simple Words: {p.name} sits in House {p.house} ({p.rashi_name}) and "
                f"influences {flavor}.\n"
                f"• Details: Rules {ruled_str}; sits at {p.degree_formatted} in "
                f"{p.nakshatra} Nakshatra (Pada {p.pada}); D9 Navamsa in "
                f"{p.navamsa_rashi_name}"
                f"{' (retrograde)' if p.retrograde else ''}."
            )

    house_match = re.search(
        r"\b(?:house\s*(\d{1,2})|(\d{1,2})(?:st|nd|rd|th)\s+house)\b", lower
    )
    if house_match:
        h_num = int(house_match.group(1) or house_match.group(2))
        if 1 <= h_num <= 12:
            h_info = _find_house(chart.houses, h_num)
            lord = RASHI_LORDS[h_info.rashi_index]
            lord_pos = _find_planet(chart, lord)
            occ = ", ".join(h_info.planets) if h_info.planets else "None"
            return (
                f"House {h_num} in Your Chart ({chart.lagna.rashi_name} Lagna)\n"
                f"• In Simple Words: House {h_num} falls in {h_info.rashi_name}, guided by "
                f"{lord} (placed in House {lord_pos.house if lord_pos else '?'}).\n"
                f"• Planets Inside: {occ}."
            )
    return None


def _assess_profession_plain(
    chart: KundaliChartData,
    aspects: Dict[int, List[str]],
    user_message: str = "",
) -> List[str]:
    h10 = _find_house(chart.houses, 10)
    lord10 = RASHI_LORDS[h10.rashi_index]
    lord10_pos = _find_planet(chart, lord10)
    occupants = [p.rstrip("*") for p in h10.planets]
    aspecting = aspects.get(10, [])

    conj_with_10th_lord: List[str] = []
    if lord10_pos:
        conj_with_10th_lord = [
            p.rstrip("*")
            for p in _find_house(chart.houses, lord10_pos.house).planets
            if p.rstrip("*") != lord10
        ]

    sign_trait = _SIGN_PROFESSION_TRAITS.get(h10.rashi_index, "")
    lord_flavor = _PLANET_CAREER_FLAVOR.get(lord10, "")
    extra_flavors = [
        _PLANET_CAREER_FLAVOR[p]
        for p in (occupants + conj_with_10th_lord)[:2]
        if p in _PLANET_CAREER_FLAVOR
    ]
    blend_text = (
        f" Combined influence from {', '.join(occupants + conj_with_10th_lord[:2])} adds "
        f"{' and '.join(extra_flavors)}."
        if extra_flavors
        else ""
    )

    h6 = _find_house(chart.houses, 6)
    h7 = _find_house(chart.houses, 7)
    h11 = _find_house(chart.houses, 11)
    job_score = len(h6.planets) + (1 if lord10_pos and lord10_pos.house in (6, 10, 2) else 0)
    biz_score = len(h7.planets) + len(h11.planets) + (
        1 if lord10_pos and lord10_pos.house in (3, 7, 11, 9) else 0
    )
    if "Rahu" in occupants or "Ketu" in occupants:
        biz_score += 1
    mode_hint = (
        "Business, consulting, or independent leadership roles suit you strongly alongside growth."
        if biz_score >= job_score + 2
        else "Structured salaried/corporate or specialized roles suit you best, with scope for "
        "consulting later."
        if job_score >= biz_score + 2
        else "Both structured career growth and independent consulting/business can work well."
    )

    dasha_note = _active_dasha_note(
        chart, (10, 6, 2, 11), ("Saturn", "Sun", "Mercury"), "Profession & Career"
    )
    karaka_notes = []
    for k in ("Saturn", "Sun", "Mercury"):
        kp = _find_planet(chart, k)
        if kp:
            karaka_notes.append(f"{k} in House {kp.house} ({kp.rashi_name.split(' ')[0]})")

    lower_msg = user_message.lower()
    is_switch_or_timing = is_timing_question(user_message) or any(
        kw in lower_msg
        for kw in ("switch", "change job", "job change", "new job", "promotion", "increment")
    )
    is_biz_vs_job = any(
        kw in lower_msg for kw in ("business", "startup", "self employ", "job or")
    )

    upcoming_prof = find_topic_timing_windows(
        chart, "profession", max_windows=4, upcoming_only=True
    )
    prof_windows = upcoming_prof or find_topic_timing_windows(
        chart, "profession", max_windows=4, lookback_years=5
    )

    if is_switch_or_timing and prof_windows:
        top_win = prof_windows[0].split(":")[0]
        next_win = prof_windows[1].split(":")[0] if len(prof_windows) > 1 else ""
        lead_sentence = (
            f"In Simple Words: Your strongest upcoming window for a job switch or career move is "
            f"{top_win}"
            + (f" (with {next_win} as the next key window)" if next_win else "")
            + f". {dasha_note}".strip()
        )
        lines = [f"• {lead_sentence}", "• Best Upcoming Career / Switch Windows:"]
        for w in prof_windows:
            lines.append(f"  - {w}")
        lines.append(
            f"• Career Indication: House 10 in {h10.rashi_name} (led by {lord10} in House "
            f"{lord10_pos.house if lord10_pos else '?'}, {mode_hint.lower()}). "
            f"Key indicators: {', '.join(karaka_notes)}."
        )
        return lines

    if is_biz_vs_job:
        lines = [
            f"• In Simple Words (Job vs Business): {mode_hint} "
            f"Your 10th house in {h10.rashi_name} (led by {lord10}) favors {sign_trait}, "
            f"leaning toward {lord_flavor}. {dasha_note}".strip(),
        ]
    else:
        lines = [
            f"• In Simple Words: Your chart naturally fits {sign_trait}, leaning toward "
            f"{lord_flavor}.{blend_text} {mode_hint} {dasha_note}".strip(),
        ]

    lines.append(
        f"• Career Indication: House 10 in {h10.rashi_name} (led by {lord10} in House "
        f"{lord10_pos.house if lord10_pos else '?'}"
        + (f" with {', '.join(conj_with_10th_lord)}" if conj_with_10th_lord else "")
        + f"; planets in 10th: {', '.join(h10.planets) if h10.planets else 'None'}; "
        f"aspects: {', '.join(aspecting) if aspecting else 'none'}). "
        f"Key indicators: {', '.join(karaka_notes)}."
    )
    if prof_windows:
        lines.append("• Key Career Timing Windows:")
        for w in prof_windows:
            lines.append(f"  - {w}")
    return lines


def _assess_manglik_plain(
    chart: KundaliChartData,
    aspects: Dict[int, List[str]],
) -> List[str]:
    mars = _find_planet(chart, "Mars")
    moon = _find_planet(chart, "Moon")
    venus = _find_planet(chart, "Venus")
    jupiter = _find_planet(chart, "Jupiter")
    if not mars:
        return ["• In Simple Words: Mars position could not be read."]

    dosha_houses = {1, 2, 4, 7, 8, 12}
    lagna_mars_h = mars.house
    moon_mars_h = ((mars.rashi_index - moon.rashi_index) % 12) + 1 if moon else None
    venus_mars_h = ((mars.rashi_index - venus.rashi_index) % 12) + 1 if venus else None

    from_lagna = lagna_mars_h in dosha_houses
    from_moon = moon_mars_h in dosha_houses if moon_mars_h is not None else False
    from_venus = venus_mars_h in dosha_houses if venus_mars_h is not None else False

    cancellations: List[str] = []
    if _planet_dignity_label("Mars", mars.rashi_index) in ("own sign", "exalted"):
        cancellations.append(f"Mars is in {mars.rashi_name} (strong dignity)")
    elif mars.rashi_index in (8, 11):
        cancellations.append(f"Mars is in Jupiter's sign {mars.rashi_name}")
    if jupiter and (jupiter.house == mars.house or "Jupiter" in aspects.get(mars.house, [])):
        cancellations.append("Jupiter aspects or joins Mars, softening intensity")
    if "Jupiter" in aspects.get(7, []) or "Jupiter" in [
        p.rstrip("*") for p in _find_house(chart.houses, 7).planets
    ]:
        cancellations.append("Jupiter protects the 7th house")

    if not from_lagna and not from_moon:
        status = "Not Manglik (No Mangal Dosha)"
        meaning = (
            f"Mars sits in House {lagna_mars_h} from Lagna"
            + (f" and House {moon_mars_h} from Moon" if moon_mars_h else "")
            + ", so classical Mangal Dosha is not formed from either Lagna or Moon."
        )
    elif from_lagna and cancellations:
        status = "Mild / Cancelled Mangal Dosha (Low Impact)"
        meaning = (
            f"Mars sits in House {lagna_mars_h} from Lagna"
            + (f" (House {moon_mars_h} from Moon)" if moon_mars_h else "")
            + ", which technically triggers Mangal Dosha, but it is largely neutralized because "
            + " and ".join(cancellations[:2])
            + "."
        )
    elif from_lagna:
        status = "Manglik (Mangal Dosha Present)"
        meaning = (
            f"Mars is in House {lagna_mars_h} from Lagna"
            + (f" and House {moon_mars_h} from Moon" if moon_mars_h else "")
            + ". This brings strong passion and directness in marriage, best balanced by patience "
            "and matching partner charts."
        )
    else:
        status = "Partial / Chandra-Manglik Only (Very Mild)"
        meaning = (
            f"Mars is in House {lagna_mars_h} from Lagna (safe), though House {moon_mars_h} from "
            "Moon creates only a mild emotional Mars influence."
        )

    venus_note = (
        f" House {venus_mars_h} from Venus."
        if venus_mars_h is not None and from_venus
        else ""
    )
    return [
        f"• In Simple Words: {status}. {meaning}{venus_note}",
        f"• Mars Placement: Mars in House {mars.house} ({mars.rashi_name} at "
        f"{mars.degree_formatted}, D9 {mars.navamsa_rashi_name}"
        f"{', retrograde' if mars.retrograde else ''}).",
    ]


def _assess_spirituality_plain(
    chart: KundaliChartData,
    aspects: Dict[int, List[str]],
) -> List[str]:
    h5 = _find_house(chart.houses, 5)
    h8 = _find_house(chart.houses, 8)
    h9 = _find_house(chart.houses, 9)
    h12 = _find_house(chart.houses, 12)
    ketu = _find_planet(chart, "Ketu")
    jupiter = _find_planet(chart, "Jupiter")
    moon = _find_planet(chart, "Moon")
    lord9 = RASHI_LORDS[h9.rashi_index]
    lord12 = RASHI_LORDS[h12.rashi_index]
    lord9_pos = _find_planet(chart, lord9)
    lord12_pos = _find_planet(chart, lord12)

    signals: List[str] = []
    if ketu and ketu.house in (1, 4, 5, 8, 9, 12):
        signals.append(f"Ketu in House {ketu.house} deepens inner detachment and intuition")
    if jupiter and (
        jupiter.house in (1, 4, 5, 9, 12)
        or "Jupiter" in aspects.get(9, [])
        or "Jupiter" in aspects.get(12, [])
    ):
        signals.append(f"Jupiter in House {jupiter.house} supports dharmic wisdom and faith")
    if h9.planets or h12.planets or h8.planets:
        active_h = [str(n) for n, h in ((9, h9), (12, h12), (8, h8)) if h.planets]
        signals.append(f"active placements in House {' & '.join(active_h)}")
    if moon and moon.house in (4, 8, 9, 12):
        signals.append(f"Moon in House {moon.house} adds meditative and emotional depth")

    style = (
        "strong contemplative, intuitive, and inward spiritual depth"
        if len(signals) >= 2
        else "practical ethics and steady faith that grows noticeably with maturity"
    )
    dasha_note = _active_dasha_note(
        chart, (5, 8, 9, 12), ("Ketu", "Jupiter", "Moon"), "Spiritual Growth"
    )
    reason = "; ".join(signals[:3]) if signals else "steady 9th and 12th house rulers"
    return [
        f"• In Simple Words: Your chart shows {style} ({reason}). {dasha_note}".strip(),
        f"• Spiritual Path Style: 5th house ({h5.rashi_name.split(' ')[0]}) reflects "
        f"mantra/bhakti, 9th ({h9.rashi_name.split(' ')[0]}, lord {lord9} in "
        f"H{lord9_pos.house if lord9_pos else '?'}) reflects dharma/mentorship, and 12th "
        f"({h12.rashi_name.split(' ')[0]}, lord {lord12} in "
        f"H{lord12_pos.house if lord12_pos else '?'}) reflects meditation & moksha.",
        f"• Key Indicators: Ketu in House {ketu.house if ketu else '?'} "
        f"({ketu.rashi_name.split(' ')[0] if ketu else '?'}); "
        f"Jupiter in House {jupiter.house if jupiter else '?'}; "
        f"Moon in House {moon.house if moon else '?'}.",
    ]


def _assess_yogas_plain(
    chart: KundaliChartData,
    aspects: Dict[int, List[str]],
) -> List[str]:
    found: List[str] = []
    sun = _find_planet(chart, "Sun")
    moon = _find_planet(chart, "Moon")
    mars = _find_planet(chart, "Mars")
    mercury = _find_planet(chart, "Mercury")
    jupiter = _find_planet(chart, "Jupiter")
    venus = _find_planet(chart, "Venus")
    saturn = _find_planet(chart, "Saturn")
    rahu = _find_planet(chart, "Rahu")

    if sun and mercury and sun.house == mercury.house:
        found.append(
            f"Budhaditya Yoga (Sun + Mercury in House {sun.house}): sharp intellect & communication"
        )
    if jupiter and moon and (((jupiter.rashi_index - moon.rashi_index) % 12) + 1) in (1, 4, 7, 10):
        found.append(
            "Gajakesari Yoga (Jupiter in Kendra from Moon): wisdom, respect, and resilience"
        )

    h9 = _find_house(chart.houses, 9)
    h10 = _find_house(chart.houses, 10)
    lord9 = RASHI_LORDS[h9.rashi_index]
    lord10 = RASHI_LORDS[h10.rashi_index]
    l9_pos = _find_planet(chart, lord9)
    l10_pos = _find_planet(chart, lord10)
    if l9_pos and l10_pos and (
        l9_pos.house == l10_pos.house
        or (l9_pos.house == 10 and l10_pos.house == 9)
    ):
        found.append(
            f"Dharma-Karmadhipati Raj Yoga ({lord9} & {lord10}): "
            "strong career rise linked with fortune"
        )

    mahapurusha_names = {
        "Mars": "Ruchaka",
        "Mercury": "Bhadra",
        "Jupiter": "Hamsa",
        "Venus": "Malavya",
        "Saturn": "Sasha",
    }
    for p in (mars, mercury, jupiter, venus, saturn):
        if p and p.house in (1, 4, 7, 10):
            dig = _planet_dignity_label(p.name, p.rashi_index)
            if dig in ("own sign", "exalted"):
                found.append(
                    f"{mahapurusha_names[p.name]} Mahapurusha Yoga "
                    f"({p.name} {dig} in House {p.house})"
                )

    kaal_sarp = False
    if rahu:
        seven = [p for p in (sun, moon, mars, mercury, jupiter, venus, saturn) if p]
        arcs = [((p.longitude - rahu.longitude) % 360.0) for p in seven]
        if all(0.0 <= a <= 180.0 for a in arcs) or all(180.0 <= a <= 360.0 for a in arcs):
            kaal_sarp = True

    manglik_lines = _assess_manglik_plain(chart, aspects)
    manglik_status = manglik_lines[0].replace("• In Simple Words: ", "")
    kaal_sarp_text = (
        "Kaal Sarp pattern is present (all 7 planets lie between Rahu and Ketu)"
        if kaal_sarp
        else "No Kaal Sarp Dosha"
    )

    lines = [
        "• In Simple Words: "
        + (
            f"Your chart forms {len(found)} notable Vedic Yoga(s): " + "; ".join(found[:3]) + "."
            if found
            else "Your chart works through balanced planetary placements "
            "rather than one dominant Raj Yoga."
        ),
        f"• Kaal Sarp Check: {kaal_sarp_text}.",
        f"• Manglik Check: {manglik_status}",
    ]
    for yoga in found:
        lines.append(f"  - {yoga}")
    return lines


def _assess_remedies_plain(chart: KundaliChartData) -> List[str]:
    h1 = _find_house(chart.houses, 1)
    h5 = _find_house(chart.houses, 5)
    h9 = _find_house(chart.houses, 9)
    l1 = RASHI_LORDS[h1.rashi_index]
    l5 = RASHI_LORDS[h5.rashi_index]
    l9 = RASHI_LORDS[h9.rashi_index]

    remedy_map: Dict[str, Tuple[str, str, str]] = {
        "Sun": ("Sunday", "Ruby / Warm Gold & Saffron", "morning Sun gratitude / Gayatri"),
        "Moon": ("Monday", "Pearl / White & Silver", "calm breathwork & Moon mindfulness"),
        "Mars": (
            "Tuesday",
            "Red Coral / Red & Terracotta",
            "disciplined physical activity & Hanuman Chalisa",
        ),
        "Mercury": (
            "Wednesday",
            "Emerald / Green",
            "learning, journaling, & Vishnu Sahasranama",
        ),
        "Jupiter": (
            "Thursday",
            "Yellow Sapphire / Yellow & Mustard",
            "mentorship, charity, & Guru mantra",
        ),
        "Venus": (
            "Friday",
            "Diamond or White Sapphire / Cream & Pastel",
            "gratitude, cleanliness, & creative arts",
        ),
        "Saturn": (
            "Saturday",
            "Blue Sapphire (only after chart check) / Navy & Dark Blue",
            "consistent service & patience",
        ),
    }
    day, stone_color, practice = remedy_map.get(l1, ("Thursday", "Yellow / White", "mindfulness"))
    return [
        f"• In Simple Words: Your Lagna lord is {l1}, 5th lord is {l5}, and 9th lord is {l9}. "
        f"Strengthening {l1} and {l9} supports confidence, clarity, and luck.",
        f"• Favorable Day & Colors: {day} ({stone_color}).",
        f"• Practical Vedic Practice: Focus on {practice}. "
        "(Always verify birth time before wearing strong gemstones.)",
    ]


def answer_any_kundali_question(
    chart: KundaliChartData,
    message: str,
    profile_name: str = "Native",
) -> str:
    """Answer open-ended user questions grounded in the current Kundali's houses and Dashas."""
    lower = message.lower()
    aspects = compute_house_aspects(chart.planets)

    alias_houses: List[Tuple[Tuple[str, ...], int, str]] = [
        (
            ("father", "dad", "luck", "fortune", "bhagya", "guru", "mentor"),
            9,
            "Father, Fortune & Guidance",
        ),
        (
            ("mother", "mom", "vehicle", "car", "home", "peace", "comfort"),
            4,
            "Mother, Home & Comforts",
        ),
        (
            (
                "enemy",
                "enemies",
                "court",
                "legal",
                "case",
                "litigation",
                "debt",
                "loan",
                "competit",
            ),
            6,
            "Competition, Legal & Debts",
        ),
        (
            ("friend", "friends", "network", "wish", "desire", "social"),
            11,
            "Network, Gains & Wishes",
        ),
        (
            ("secret", "longevity", "research", "occult", "inheritance", "insurance", "sudden"),
            8,
            "Research, Longevity & Sudden Shifts",
        ),
        (
            ("fame", "reputation", "image", "respect", "ego", "confidence"),
            10,
            "Reputation & Public Standing",
        ),
        (("speech", "voice", "food", "eyes", "family values"), 2, "Family, Speech & Values"),
    ]
    for keywords, h_num, label in alias_houses:
        if any(k in lower for k in keywords):
            h_info = _find_house(chart.houses, h_num)
            lord = RASHI_LORDS[h_info.rashi_index]
            lord_pos = _find_planet(chart, lord)
            occ = ", ".join(h_info.planets) if h_info.planets else "None"
            asp = ", ".join(aspects.get(h_num, [])) or "none"
            dasha_note = _active_dasha_note(chart, (h_num,), (lord,), label)
            return (
                f"{label} ({chart.lagna.rashi_name} Lagna Chart)\n"
                f"• In Simple Words: Governed by House {h_num} in {h_info.rashi_name}, "
                f"guided by {lord} sitting in House {lord_pos.house if lord_pos else '?'} "
                f"({lord_pos.rashi_name if lord_pos else '?'}). {dasha_note}\n"
                f"• Chart Details: Planets in House {h_num}: {occ}; "
                f"Aspects on House {h_num}: {asp}."
            )

    strength_keys = (
        "strongest",
        "best planet",
        "weakest",
        "powerful planet",
        "benefic",
        "malefic",
    )
    if any(k in lower for k in strength_keys):
        strong = [
            f"{p.name} ({_planet_dignity_label(p.name, p.rashi_index)} in House {p.house})"
            for p in chart.planets
            if _planet_dignity_label(p.name, p.rashi_index) in ("exalted", "own sign")
        ]
        kendra = [
            f"{p.name} in House {p.house}"
            for p in chart.planets
            if p.house in (1, 4, 7, 10)
        ]
        return (
            f"Planetary Strength for {profile_name} ({chart.lagna.rashi_name} Lagna)\n"
            "• In Simple Words: "
            + (
                f"Your standout dignified placements are {', '.join(strong)}. "
                if strong
                else "Your chart strength comes from Kendra/Trikona house balance "
                "rather than extreme exaltations. "
            )
            + (
                f"Planets in angular Kendra houses (1/4/7/10): {', '.join(kendra)}."
                if kendra
                else ""
            )
        )

    good_time_keys = (
        "good time",
        "best time",
        "good year",
        "best year",
        "upcoming",
        "future",
        "next year",
        "next 2",
        "next 5",
        "delay",
        "struggl",
        "obstacle",
        "problem",
        "bad phase",
        "tough time",
    )
    if any(k in lower for k in good_time_keys):
        growth_windows = find_topic_timing_windows(
            chart, "personality", max_windows=4, upcoming_only=True
        )
        active_maha = next((m for m in chart.mahadashas if m.is_current), None)
        active_antar = (
            next((a for a in active_maha.antardashas if a.is_current), None)
            if active_maha
            else None
        )
        now_label = (
            f"{active_maha.lord} Mahadasha / {active_antar.lord} Antardasha"
            if (active_maha and active_antar)
            else active_maha.lord
            if active_maha
            else "your active cycle"
        )
        lines = [
            f"Upcoming Phase & Timing Outlook for {profile_name} ({chart.lagna.rashi_name} Lagna)",
            f"• In Simple Words: Right now you are in {now_label}. "
            + (
                f"Your strongest upcoming supportive windows are {growth_windows[0].split(':')[0]}"
                + (
                    f" and {growth_windows[1].split(':')[0]}."
                    if len(growth_windows) > 1
                    else "."
                )
                if growth_windows
                else "Focus on steady consistency through the current cycle."
            ),
        ]
        if growth_windows:
            lines.append("• Strongest Upcoming Windows:")
            for w in growth_windows:
                lines.append(f"  - {w}")
        return "\n".join(lines)

    moon = _find_planet(chart, "Moon")
    active_maha = next((m for m in chart.mahadashas if m.is_current), None)
    active_antar = (
        next((a for a in active_maha.antardashas if a.is_current), None)
        if active_maha
        else None
    )
    lord1 = RASHI_LORDS[chart.lagna.rashi_index]
    lord1_pos = _find_planet(chart, lord1)
    dasha_text = (
        f"{active_maha.lord} Mahadasha"
        + (f" / {active_antar.lord} Antardasha" if active_antar else "")
        if active_maha
        else "current planetary cycle"
    )
    antar_lord = active_antar.lord if active_antar else lord1
    return (
        f"Kundali Reading for {profile_name} ({chart.lagna.rashi_name} Lagna)\n"
        f"• In Simple Words: Based on your current {chart.lagna.rashi_name} Lagna "
        f"(lord {lord1} in House {lord1_pos.house if lord1_pos else '?'}), "
        f"Moon in {moon.rashi_name if moon else '?'} "
        f"(House {moon.house if moon else '?'}), and active {dasha_text}, "
        f"your chart leans toward practical steady progress in the areas ruled by "
        f"{lord1} and {antar_lord}.\n"
        "• Tip: You can ask specifically about Manglik status, spiritual growth, "
        "yogas/doshas, marriage (love/arranged & years), profession, education stream, "
        "finances, health, or any year (e.g. 2026)."
    )


def analyze_topic_from_chart(
    chart: KundaliChartData,
    topic: str,
    include_timing_windows: bool = False,
    profile_name: str = "Native",
    user_message: str = "",
) -> str:
    """Build a plain-English, chart-accurate reading for a specific life topic."""
    cfg = _TOPIC_CONFIGS.get(topic, _TOPIC_CONFIGS["personality"])
    aspects = compute_house_aspects(chart.planets)

    h_info = _find_house(chart.houses, cfg.primary_house)
    lord_name = RASHI_LORDS[h_info.rashi_index]
    lord_pos = _find_planet(chart, lord_name)

    lines: List[str] = [f"{cfg.label} ({chart.lagna.rashi_name} Lagna Chart)"]

    if topic == "birth_info":
        lines.extend(_assess_birth_info_plain(chart, profile_name=profile_name))
    elif topic == "children":
        lines.extend(_assess_children_plain(chart, aspects))
    elif topic == "health":
        lines.extend(_assess_health_plain(chart))
    elif topic == "dasha":
        lines.extend(_assess_dasha_plain(chart))
    elif topic == "finance":
        lines.extend(_assess_finance_plain(chart, aspects))
    elif topic == "relocation":
        lines.extend(_assess_relocation_plain(chart, user_message=user_message))
    elif topic == "siblings":
        lines.extend(_assess_siblings_plain(chart))
    elif topic == "personality":
        lines.extend(_assess_personality_plain(chart))
    elif topic == "profession":
        lines.extend(_assess_profession_plain(chart, aspects, user_message=user_message))
    elif topic == "manglik":
        lines.extend(_assess_manglik_plain(chart, aspects))
    elif topic == "spirituality":
        lines.extend(_assess_spirituality_plain(chart, aspects))
    elif topic == "yogas":
        lines.extend(_assess_yogas_plain(chart, aspects))
    elif topic == "remedies":
        lines.extend(_assess_remedies_plain(chart))
    elif topic == "marriage":
        sign_trait = _SIGN_MARRIAGE_TRAITS.get(h_info.rashi_index, "")
        d9_7th = _find_house(chart.navamsa_houses, 7)
        d9_7th_lord = RASHI_LORDS[d9_7th.rashi_index]
        venus = _find_planet(chart, "Venus")
        jupiter = _find_planet(chart, "Jupiter")
        flavor = _PLANET_MARRIAGE_FLAVOR.get(lord_name, "")
        v_str = (
            f"Venus in House {venus.house} ({venus.rashi_name.split(' ')[0]}, "
            f"D9 {venus.navamsa_rashi_name.split(' ')[0]})"
            if venus
            else ""
        )
        j_str = (
            f"Jupiter in House {jupiter.house} ({jupiter.rashi_name.split(' ')[0]})"
            if jupiter
            else ""
        )
        verdict, reason_text = _assess_marriage_type(chart, aspects)
        marriage_windows = find_topic_timing_windows(
            chart, "marriage", max_windows=4, upcoming_only=False, lookback_years=5
        )
        if not marriage_windows:
            marriage_windows = find_topic_timing_windows(chart, "marriage", max_windows=4)

        timing_lead = ""
        if marriage_windows:
            top_window = marriage_windows[0].split(":")[0]
            timing_lead = (
                f"Your key marriage windows include {top_window}"
                + (
                    f" and {marriage_windows[1].split(':')[0]}"
                    if len(marriage_windows) > 1
                    else ""
                )
                + ". "
            )

        if include_timing_windows and timing_lead:
            lines.append(
                f"• In Simple Words: {timing_lead}Your chart points to "
                f"{verdict.lower()}, with {sign_trait}."
            )
        else:
            lines.append(
                f"• In Simple Words: {timing_lead}Partner traits lean toward {sign_trait}, "
                f"with {flavor}. Overall pattern points to {verdict.lower()}."
            )

        if marriage_windows:
            lines.append("• Likely Marriage Year Windows:")
            for w in marriage_windows:
                lines.append(f"  - {w}")

        lines.append(f"• Love vs Arranged: {verdict} ({reason_text}).")
        lines.append(
            f"• Chart & Navamsa (D9) Basis: House 7 in {h_info.rashi_name} (lord {lord_name} in "
            f"House {lord_pos.house if lord_pos else '?'}); D9 Lagna is "
            f"{chart.lagna.navamsa_rashi_name}; D9 7th house is {d9_7th.rashi_name} "
            f"(lord {d9_7th_lord}, occupants: "
            f"{', '.join(d9_7th.planets) if d9_7th.planets else 'None'}). {v_str}; {j_str}."
        )
    elif topic == "education":
        lines.extend(_assess_education_stream(chart, aspects))

    if include_timing_windows and topic not in (
        "marriage",
        "profession",
        "finance",
        "children",
        "birth_info",
        "manglik",
        "yogas",
        "remedies",
    ):
        windows = find_topic_timing_windows(chart, topic, max_windows=4)
        if windows:
            lines.append(f"• Strongest {cfg.label} Windows:")
            for w in windows:
                lines.append(f"  - {w}")

    lines.append(f"• Rectification Check: {_sensitivity_note(chart, cfg.primary_house)}")
    return "\n".join(lines)


_HOUSE_CORE_DOMAIN: Dict[int, str] = {
    1: "your personal direction, confidence, or health",
    2: "family finances, speech, or household responsibilities",
    3: "self-driven skills, short travel, or sibling matters",
    4: "your home environment, living arrangements, or mother's side",
    5: "creative pursuits, studies, romance, or children",
    6: "daily work pressure, competition, or health routines",
    7: "close relationships, marriage discussions, or partnerships",
    8: "sudden turning points, behind-the-scenes work, or deep research",
    9: "mentors, father-related matters, long travel, or beliefs",
    10: "your career direction, reputation, or major responsibilities",
    11: "income growth, close friend circles, or long-term goals",
    12: "living away from home, distant places, or rising expenses",
}

_HOUSE_YOUTH_DOMAIN: Dict[int, str] = {
    6: "competitive study, daily routine pressure, or minor health sensitivity",
    7: "close friendships, peer dynamics, or shifts in family partnerships",
    8: "sudden changes in routine or environment, deep curiosity, or minor health/injury care",
    10: "major academic/skill direction, parental work shifts, or added responsibilities",
    11: "friend circles, goals/achievements, or elder sibling milestones",
    12: "staying away from home, family travel, or heightened expenses",
}

_CONJUNCTION_SIGNATURES: Dict[frozenset[str], str] = {
    frozenset({"Sun", "Mercury"}): (
        "sharp focus on speaking, writing, or analytical work, mixed with strong opinions "
        "around elders or authority"
    ),
    frozenset({"Jupiter", "Rahu"}): (
        "questioning traditional rules and feeling drawn toward unconventional ideas or mentors"
    ),
    frozenset({"Sun", "Rahu"}): (
        "a sudden push for recognition paired with tension around father or authority figures"
    ),
    frozenset({"Sun", "Ketu"}): (
        "stepping back from the spotlight or quietly questioning authority and expectations"
    ),
    frozenset({"Moon", "Rahu"}): (
        "restless overthinking, vivid intuition, or sudden emotional shifts at home"
    ),
    frozenset({"Moon", "Ketu"}): (
        "emotional quietness, deep sensitivity, or feeling inwardly detached from surroundings"
    ),
    frozenset({"Moon", "Mars"}): (
        "intense emotional drive, quick temper, or bold action around money and home"
    ),
    frozenset({"Moon", "Jupiter"}): (
        "emotional clarity, helpful guidance from elders, and strong goodwill around you"
    ),
    frozenset({"Venus", "Saturn"}): (
        "patient, disciplined effort in creative or financial work, with serious, slow-growing ties"
    ),
    frozenset({"Venus", "Mars"}): (
        "strong passion and creative drive, alongside occasional friction in close relationships"
    ),
    frozenset({"Venus", "Rahu"}): (
        "a strong urge for lifestyle upgrades, creative appeal, or unconventional attractions"
    ),
    frozenset({"Mars", "Saturn"}): (
        "heavy physical or technical effort under pressure, where results took patience"
    ),
    frozenset({"Mars", "Rahu"}): (
        "sudden, bold moves and a sharp break from your usual routine"
    ),
    frozenset({"Mars", "Ketu"}): (
        "a sudden reset at home or in your routine, minor physical sensitivity, or cutting off "
        "something stagnant"
    ),
    frozenset({"Jupiter", "Saturn"}): (
        "steady, structured growth through hard work and taking on heavier responsibilities"
    ),
    frozenset({"Mercury", "Rahu"}): (
        "fast, unconventional problem-solving, blunt speech, or strong pull toward new/tech ideas"
    ),
}

_LORDSHIP_PLACEMENT_PATTERNS: Dict[Tuple[int, int], str] = {
    (1, 4): "personal direction tightly anchored to home, mother, or living setup",
    (1, 5): "creative or academic initiatives tied closely to personal expression",
    (1, 7): "personal focus shifting toward close partnerships and mutual commitments",
    (1, 8): "personal turning points triggered by sudden change or deep private research",
    (1, 9): "widening your worldview through mentors, study, or long-distance journeys",
    (1, 10): "identity closely tied to public role, reputation, and career output",
    (1, 11): "building momentum around ambitious personal goals and wider networks",
    (1, 12): "a pull toward living away from birthplace, solitude, or distant places",
    (2, 1): "taking personal ownership of family finances or building steady earnings",
    (2, 4): "channeling savings or family resources into home, property, or comfort",
    (2, 7): "financial decisions increasingly intertwined with partnerships or family",
    (2, 8): "unexpected swings in savings, shared money, or family financial surprises",
    (2, 10): "income and family resources rising directly through career output",
    (2, 11): "earnings and family finances reinforcing each other directly",
    (2, 12): "household or personal spending rising faster than expected",
    (3, 8): "sudden shifts in skills, short travel, sibling matters, or physical/routine resets",
    (4, 1): "major personal decisions revolving around home base, mother, or inner peace",
    (4, 2): "investments in family comfort, home setup, or household resources",
    (4, 5): "strong comfort in study, creative pursuits, or joyful learning",
    (4, 7): "home, comfort, or study/vehicle plans linked closely with close partners or family",
    (4, 9): "home/living situation connected with long travel, mentors, or higher study",
    (4, 10): "balancing home responsibilities directly alongside work ambitions",
    (4, 11): "gains around property, vehicles, or a supportive circle of acquaintances",
    (4, 12): "moving away from birthplace or feeling restless in your domestic base",
    (5, 1): "self-directed learning, creative ideas, or following personal passion",
    (5, 4): "focused study, exams, or creative growth rooted close to home",
    (5, 7): "romantic attraction or heartfelt choices influencing close relationships",
    (5, 8): "intense deep study/research or sudden changes in creative plans",
    (5, 9): "higher education, specialized mentorship, or fortunate creative breaks",
    (5, 10): "turning specialized study, intelligence, or creativity into career growth",
    (5, 11): "creative or intellectual efforts turning into tangible recognition or gains",
    (6, 7): "balancing daily work/routine stress or disagreements within close partnerships",
    (7, 1): "identity and daily life deeply shaped by a key partnership",
    (7, 2): "marriage or serious partnership connecting directly with family integration",
    (7, 4): "relationship/partnership decisions tied closely to family approval or home move",
    (7, 5): "self-chosen romantic/creative bonding rather than purely formal arrangements",
    (7, 9): "fortunate partnership support, shared values, or ceremonial milestones",
    (7, 10): "partnerships or marriage aligning closely with career status and public life",
    (7, 11): "partnerships or collaborations growing out of friends and social circles",
    (7, 12): "private, long-distance, or cross-background partnership dynamics",
    (9, 1): "strong personal conviction, long travel, or guidance reshaping your direction",
    (9, 4): "long-distance travel, mentors, or higher study reshaping home life",
    (9, 5): "academic breakthroughs, higher learning, or encouraging mentor backing",
    (9, 7): "higher study, long travel, or mentors connected with key partnerships",
    (9, 8): "questioning inherited beliefs, sudden travel changes, or father-side shifts",
    (9, 10): "mentors, ethics, or higher qualifications lifting career growth",
    (9, 11): "fortunate timing turning long-term plans and guidance into real gains",
    (10, 1): "career visibility, leadership duties, or carving out an independent role",
    (10, 2): "professional progress translating into stronger income and security",
    (10, 4): "work/ambition tied directly to home, property, or family environment",
    (10, 5): "work built around strategy, design, analysis, or creative problem-solving",
    (10, 6): "work progress coming through daily grind, competition, or handling disputes",
    (10, 7): "career growth through client work, collaborations, or key partnerships",
    (10, 8): "sudden career/direction pivot or behind-the-scenes investigative/technical work",
    (10, 9): "career/direction shaped by mentors, specialization, or long-distance links",
    (10, 11): "career milestones bringing raises, recognition, and stronger income",
    (10, 12): "work connected with distant cities, foreign/MNC teams, or behind-the-scenes roles",
    (11, 1): "personal initiative opening doors to supportive networks and gains",
    (11, 3): "gains and income tied directly to self-driven effort, media, or communication",
    (11, 4): "friendships and income supporting home upgrades or comfort",
    (11, 5): "social circles or creative efforts leading to rewarding outcomes",
    (11, 7): "supportive gains and milestones emerging through partnerships",
    (11, 9): "long-term ambitions supported by mentors, travel, or timely luck",
    (11, 10): "income, promotions, or professional rewards maturing through visible work",
    (12, 3): "effort/communication directed toward distant places, travel, or independent projects",
}

_SIGN_NATURE_TAG: Dict[int, str] = {
    0: "fast-moving, independent action",
    1: "material stability, finance, or aesthetics",
    2: "communication, analytics, or multitasking",
    3: "emotional security, care, or home roots",
    4: "visibility, pride, or leadership",
    5: "precision, problem-solving, or service",
    6: "negotiation, balance, or partnerships",
    7: "intensity, secrecy, or deep transformation",
    8: "principles, long travel, or big-picture thinking",
    9: "patience, structure, or long-term ambition",
    10: "systems, networks, or unconventional ideas",
    11: "imagination, empathy, or letting go",
}

_DIGNITY_TABLE: Dict[str, Tuple[int, Tuple[int, ...], int]] = {
    "Sun": (0, (4,), 6),
    "Moon": (1, (3,), 7),
    "Mars": (9, (0, 7), 3),
    "Mercury": (5, (2, 5), 11),
    "Jupiter": (3, (8, 11), 9),
    "Venus": (11, (1, 6), 5),
    "Saturn": (6, (9, 10), 0),
}

_PLANET_EVENT_FLAVOR: Dict[str, str] = {
    "Sun": "authority or visibility",
    "Moon": "emotional or home shifts",
    "Mars": "bold action or friction",
    "Mercury": "study, analytics, or career decisions",
    "Jupiter": "growth, guidance, or expansion",
    "Venus": "relationships, comforts, or creative style",
    "Saturn": "steady effort or structured duties",
    "Rahu": "unconventional breakthroughs or sudden shifts",
    "Ketu": "detachment, relocation away from roots, or niche focus",
}


_VIMSHOTTARI_ORDER: Tuple[str, ...] = (
    "Ketu",
    "Venus",
    "Sun",
    "Moon",
    "Mars",
    "Rahu",
    "Jupiter",
    "Saturn",
    "Mercury",
)

_NAKSHATRA_LORDS: Dict[str, str] = {
    name: _VIMSHOTTARI_ORDER[idx % 9] for idx, name in enumerate(kundali_service.NAKSHATRAS)
}


_VIMSHOTTARI_YEARS: Dict[str, float] = {
    "Ketu": 7.0,
    "Venus": 20.0,
    "Sun": 6.0,
    "Moon": 10.0,
    "Mars": 7.0,
    "Rahu": 18.0,
    "Jupiter": 16.0,
    "Saturn": 19.0,
    "Mercury": 17.0,
}


@dataclass(frozen=True)
class GocharActivations:
    jupiter_house: int
    saturn_house: int
    jupiter_active: set[int]
    saturn_active: set[int]
    double_transit: List[int]


def compute_gochar_activations(chart: KundaliChartData, target_date: date) -> GocharActivations:
    """Compute Jupiter/Saturn transit houses and K.N. Rao Double Transit houses on target_date."""
    transit_houses = kundali_service.calculate_transit_houses(chart, target_date)
    jup_h = transit_houses["Jupiter"]
    sat_h = transit_houses["Saturn"]
    jup_active = {((jup_h - 1 + off - 1) % 12) + 1 for off in (1, 5, 7, 9)}
    sat_active = {((sat_h - 1 + off - 1) % 12) + 1 for off in (1, 3, 7, 10)}
    return GocharActivations(
        jupiter_house=jup_h,
        saturn_house=sat_h,
        jupiter_active=jup_active,
        saturn_active=sat_active,
        double_transit=sorted(jup_active & sat_active),
    )


def find_dasha_stack(
    chart: KundaliChartData,
    target_date: date,
) -> Optional[Tuple[MahadashaPeriod, AntardashaPeriod, str]]:
    """Return active (Mahadasha, Antardasha, Pratyantardasha lord) on target_date."""
    for m in chart.mahadashas:
        if m.start_date <= target_date <= m.end_date:
            for a in m.antardashas:
                if a.start_date <= target_date <= a.end_date:
                    total_days = max(1, (a.end_date - a.start_date).days)
                    start_idx = _VIMSHOTTARI_ORDER.index(a.lord)
                    cursor = a.start_date
                    pratyantar_lord = a.lord
                    for offset in range(9):
                        p_lord = _VIMSHOTTARI_ORDER[(start_idx + offset) % 9]
                        span = max(1, round(total_days * (_VIMSHOTTARI_YEARS[p_lord] / 120.0)))
                        end_cursor = cursor + timedelta(days=span)
                        if target_date <= end_cursor or offset == 8:
                            pratyantar_lord = p_lord
                            break
                        cursor = end_cursor
                    return m, a, pratyantar_lord
    return None


def _age_stage(age: int) -> str:
    if age < 12:
        return "child"
    if age < 18:
        return "teen"
    return "adult"


def _planet_dignity_label(planet_name: str, rashi_index: int) -> Optional[str]:
    entry = _DIGNITY_TABLE.get(planet_name)
    if not entry:
        return None
    exalted_sign, own_signs, debil_sign = entry
    if rashi_index == exalted_sign:
        return "exalted"
    if rashi_index in own_signs:
        return "own sign"
    if rashi_index == debil_sign:
        return "debilitated"
    return None


def _planet_activated_houses(chart: KundaliChartData, planet_name: str) -> List[int]:
    """Return distinct houses activated by a planet via placement, lordship, and conjunction."""
    ruled, placed = _lord_connections(chart, planet_name)
    ordered: List[int] = []
    if placed is not None:
        ordered.append(placed)
    for h in ruled:
        if h not in ordered:
            ordered.append(h)

    if planet_name in ("Rahu", "Ketu") and placed is not None:
        house_info = _find_house(chart.houses, placed)
        dispositor = RASHI_LORDS[house_info.rashi_index]
        disp_ruled, disp_placed = _lord_connections(chart, dispositor)
        if disp_placed is not None and disp_placed not in ordered:
            ordered.append(disp_placed)
        for h in disp_ruled:
            if h not in ordered:
                ordered.append(h)
    return ordered


def _format_past_year_window(start_year: int, end_year: int, current_year: int) -> str:
    """Format a year range clamped so it never exceeds current_year."""
    bounded_start = min(start_year, current_year)
    bounded_end = min(end_year, current_year)
    if bounded_start >= bounded_end:
        return str(bounded_start)
    return f"{bounded_start}–{bounded_end}"


def _format_past_period_window(
    start_date: date,
    end_date: date,
    today: date,
) -> str:
    """Format a period window clamped so it never exceeds today."""
    current_year = today.year
    bounded_start = min(start_date, today)
    bounded_end = min(end_date, today)
    if bounded_start.year >= bounded_end.year:
        if (bounded_end - bounded_start).days >= 45:
            return (
                f"{bounded_start.strftime('%b')}–"
                f"{bounded_end.strftime('%b %Y')}"
            )
        return str(min(start_date.year, current_year))
    return f"{min(start_date.year, current_year)}–{min(end_date.year, current_year)}"


def _planet_d9_house(chart: KundaliChartData, planet: Optional[PlanetPosition]) -> Optional[int]:
    """Return planet's whole-sign house 1..12 inside D9 Navamsa."""
    if planet is None:
        return None
    return ((planet.navamsa_rashi_index - chart.lagna.navamsa_rashi_index) % 12) + 1


def _parse_feedback_notes(
    feedback_notes: Optional[Sequence[str]],
) -> Tuple[set[int], List[Tuple[set[int], str, str]]]:
    """Extract noted years and per-window feedback status/note entries."""
    noted_years: set[int] = set()
    entries: List[Tuple[set[int], str, str]] = []
    if not feedback_notes:
        return noted_years, entries
    for raw in feedback_notes:
        years_list = extract_years(raw)
        yrs: set[int] = set(years_list)
        if len(years_list) >= 2:
            lo, hi = min(years_list[0], years_list[1]), max(years_list[0], years_list[1])
            if hi - lo <= 15:
                yrs.update(range(lo, hi + 1))
        status = (
            "correct"
            if ": Correct" in raw
            else "partial"
            if ": Half Right" in raw
            else "incorrect"
            if ": Incorrect" in raw
            else "note"
        )
        note_text = raw.split("— Note:", 1)[1].strip() if "— Note:" in raw else raw.strip()
        if status != "correct" or "— Note:" in raw:
            noted_years.update(yrs)
        entries.append((yrs, status, note_text))
    return noted_years, entries


def _period_matches_topic(
    chart: KundaliChartData,
    maha_lord: str,
    antar_lord: str,
    topic: str,
    aspects: Dict[int, List[str]],
) -> Tuple[bool, bool]:
    """Return (has_d1_link, has_d9_or_aspect_or_nak_link) for topic in this Antardasha."""
    cfg = _TOPIC_CONFIGS.get(topic)
    if cfg is None:
        return False, False
    targets = {cfg.primary_house, *cfg.secondary_houses}
    d1_link = False
    extra_link = False

    for lord in (antar_lord, maha_lord):
        ruled, placed = _lord_connections(chart, lord)
        if placed in targets or any(h in targets for h in ruled):
            d1_link = True
        pos = _find_planet(chart, lord)
        if pos is not None:
            aspected = set(_houses_aspected_by(pos))
            if cfg.primary_house in aspected:
                extra_link = True
            d9_h = _planet_d9_house(chart, pos)
            if d9_h in (cfg.primary_house, 1):
                extra_link = True
            nak_lord = _NAKSHATRA_LORDS.get(pos.nakshatra)
            if nak_lord:
                n_ruled, n_placed = _lord_connections(chart, nak_lord)
                if n_placed in targets or cfg.primary_house in n_ruled:
                    extra_link = True

    if any(p in (antar_lord, maha_lord) for p in aspects.get(cfg.primary_house, [])):
        extra_link = True
    return d1_link, extra_link


def _describe_antardasha_event(
    chart: KundaliChartData,
    maha: MahadashaPeriod,
    antar: AntardashaPeriod,
    today: date,
    used_insights: Optional[set[str]] = None,
    aspects: Optional[Dict[int, List[str]]] = None,
    period_feedback: Optional[Tuple[str, str]] = None,
) -> Tuple[str, List[str]]:
    """Build a chart-unique, plain-English past-event verification line without jargon."""
    birth_year = chart.calculated_date.year
    current_year = today.year
    start_age = max(0, antar.start_date.year - birth_year)
    end_age = max(start_age, min(antar.end_date.year, current_year) - birth_year)
    mid_age = (start_age + end_age) // 2
    stage = _age_stage(mid_age)
    seen_insights = used_insights if used_insights is not None else set()
    chart_aspects = aspects if aspects is not None else compute_house_aspects(chart.planets)

    antar_pos = _find_planet(chart, antar.lord)
    maha_pos = _find_planet(chart, maha.lord)
    antar_ruled, antar_placed = _lord_connections(chart, antar.lord)
    maha_ruled, maha_placed = _lord_connections(chart, maha.lord)

    conj: List[str] = []
    if antar_placed is not None:
        conj = [
            p.rstrip("*")
            for p in _find_house(chart.houses, antar_placed).planets
            if p.rstrip("*") != antar.lord
        ]

    def _domain_for(house_num: int) -> str:
        if mid_age < 18 and house_num in _HOUSE_YOUTH_DOMAIN:
            return _HOUSE_YOUTH_DOMAIN[house_num]
        return _HOUSE_CORE_DOMAIN[house_num]

    # Collect unique chart-specific insights in plain human English
    insights: List[str] = []
    fresh_yogas: List[str] = []
    repeat_yogas: List[str] = []
    for partner in conj:
        pair = frozenset({antar.lord, partner})
        # Sun+Mercury is very common (~40% of charts); keep it secondary unless no stronger link
        if pair == frozenset({"Sun", "Mercury"}) and len(conj) >= 2:
            continue
        yoga = _CONJUNCTION_SIGNATURES.get(pair)
        if not yoga:
            continue
        if yoga not in seen_insights and yoga not in fresh_yogas:
            fresh_yogas.append(yoga)
        elif yoga not in repeat_yogas:
            repeat_yogas.append(yoga)

    fresh_patterns: List[str] = []
    # Prioritize Kendra/Trikona life houses (4,5,7,9,10) before wealth/dusthana/Lagna-lord (1).
    ordered_antar_ruled = sorted(
        antar_ruled,
        key=lambda h: (h in (6, 8, 12), h == 1, h not in (4, 5, 7, 9, 10), h),
    )

    def _age_safe_pattern(r_house: int, placed_h: int) -> Optional[str]:
        if mid_age <= 14:
            if r_house in (7, 10) or placed_h == 7 or (placed_h == 8 and r_house == 2):
                return None
            if (r_house, placed_h) in ((4, 12), (1, 12), (9, 12)):
                return "family home shifts, school changes, or travel with parents"
        elif mid_age <= 17:
            if r_house in (7, 10) or placed_h == 7 or (placed_h == 8 and r_house == 2):
                return None
            if (r_house, placed_h) in ((4, 12), (1, 12), (9, 12)):
                return "high-school study pressure, coaching shifts, or family travel"
        elif mid_age <= 21 and r_house == 7:
            return (
                "moving cities/hostel for studies or close peer friendships"
                if placed_h in (4, 9, 12)
                else "close college friendships, team collaborations, or early independence"
            )
        return _LORDSHIP_PLACEMENT_PATTERNS.get((r_house, placed_h))

    for r_house in ordered_antar_ruled:
        if antar_placed is not None:
            pattern = _age_safe_pattern(r_house, antar_placed)
            if pattern and pattern not in fresh_patterns and pattern not in seen_insights:
                fresh_patterns.append(pattern)

    maha_dignity = (
        _planet_dignity_label(maha.lord, maha_pos.rashi_index)
        if (maha_pos and maha.lord not in ("Rahu", "Ketu"))
        else None
    )
    if maha.lord != antar.lord and maha_placed is not None:
        # Highlight H7 marriage/relationship only in adult years (>= 22) when Antardasha links.
        antar_links_partner = (
            7 in antar_ruled
            or antar_placed == 7
            or antar.lord == "Venus"
            or (antar_pos is not None and 7 in _houses_aspected_by(antar_pos))
            or any(
                p == "Venus" or 7 in _lord_connections(chart, p)[0]
                for p in conj
            )
        )
        if mid_age >= 22 and antar_links_partner and (maha_placed == 7 or 7 in maha_ruled):
            partner_note = (
                "strong momentum around close relationships or marriage discussions"
                if maha_dignity in ("exalted", "own sign")
                else "important choices around close relationships or partnerships"
            )
            if partner_note not in seen_insights and partner_note not in fresh_patterns:
                insert_at = 1 if fresh_patterns else 0
                fresh_patterns.insert(insert_at, partner_note)
        ordered_maha_ruled = sorted(
            maha_ruled,
            key=lambda h: (h in (6, 8, 12), h == 1, h not in (4, 5, 7, 9, 10), h),
        )
        for r_house in ordered_maha_ruled:
            pattern = _age_safe_pattern(r_house, maha_placed)
            if pattern and pattern not in fresh_patterns and pattern not in seen_insights:
                fresh_patterns.append(pattern)
                break

    for item in fresh_patterns + fresh_yogas + repeat_yogas:
        if item not in insights:
            insights.append(item)
        if len(insights) >= 2:
            break

    # Outgoing Parashari aspects (Drishti) & Nakshatra-lord activation when < 2 core themes
    if antar_pos is not None and len(insights) < 2:
        aspected_targets = _houses_aspected_by(antar_pos)
        if antar.lord == "Jupiter":
            if mid_age >= 22 and 7 in aspected_targets:
                asp_note = "supportive momentum toward serious commitment or marriage"
                if asp_note not in seen_insights and asp_note not in insights:
                    insights.append(asp_note)
            elif mid_age >= 21 and 10 in aspected_targets and len(insights) < 2:
                asp_note = "steady mentor support and expansion in your career path"
                if asp_note not in seen_insights and asp_note not in insights:
                    insights.append(asp_note)
            elif mid_age <= 21 and 5 in aspected_targets and len(insights) < 2:
                asp_note = "encouraging growth in studies, confidence, and guidance"
                if asp_note not in seen_insights and asp_note not in insights:
                    insights.append(asp_note)

    if antar_pos is not None and len(insights) < 2:
        nak_lord = _NAKSHATRA_LORDS.get(antar_pos.nakshatra)
        if nak_lord and nak_lord != antar.lord:
            n_ruled, n_placed = _lord_connections(chart, nak_lord)
            if n_placed is not None:
                for nr in n_ruled:
                    pat = _age_safe_pattern(nr, n_placed)
                    if pat and pat not in seen_insights and pat not in insights:
                        insights.append(pat)
                        break

    # Node-specific plain English when Ketu/Rahu is active
    if antar.lord == "Ketu" and antar_placed is not None and len(insights) < 2:
        if antar_placed == 4 and mid_age >= 18:
            ketu_note = (
                "feeling an urge to step away from your usual home setup or live away from "
                "your birthplace"
            )
        else:
            ketu_note = f"a quiet pull to step back or reset around {_domain_for(antar_placed)}"
        if ketu_note not in insights:
            insights.append(ketu_note)
    elif antar.lord == "Rahu" and antar_placed is not None and len(insights) < 2:
        rahu_note = (
            f"restlessness or an unexpected push for change around {_domain_for(antar_placed)}"
        )
        if rahu_note not in insights:
            insights.append(rahu_note)

    # Fallback domain description grounded in exact sign nature & placement
    if not insights and antar_placed is not None and antar_pos is not None:
        sign_nature = _SIGN_NATURE_TAG.get(antar_pos.rashi_index, "practical adaptation")
        domain = _domain_for(antar_placed)
        if stage == "child" and antar_placed in (7, 10):
            domain = "changes in your household or parents' routines"
        insights.append(f"{domain}, colored by {sign_nature}")

    # Frame cleanly as testable real-life themes to verify (honest rectification tone)
    if antar.is_current:
        lead = f"Right now (age {end_age}), check whether you're noticing"
    elif start_age == end_age:
        lead = f"Around age {start_age}, check whether this period brought"
    else:
        lead = f"Between ages {start_age} and {end_age}, check whether you experienced"

    chosen_insights = insights[:2]
    if len(chosen_insights) == 2:
        story = f"{lead} {chosen_insights[0]}, alongside {chosen_insights[1]}."
    else:
        story = f"{lead} {chosen_insights[0]}."

    # Natural, jargon-free nuance from cluster / dignity / aspects / D9 Navamsa / feedback
    nuances: List[str] = []
    is_node = antar.lord in ("Rahu", "Ketu")
    antar_dignity = (
        None
        if is_node or not antar_pos
        else _planet_dignity_label(antar.lord, antar_pos.rashi_index)
    )
    incoming_aspects = chart_aspects.get(antar_placed, []) if antar_placed else []
    d9_house = _planet_d9_house(chart, antar_pos)

    if antar_pos and antar_pos.retrograde and not is_node:
        nuances.append(
            "Progress likely came with delays, second thoughts, or needing a second attempt."
        )
    elif antar_dignity in ("exalted", "own sign"):
        nuances.append("Things in this area tended to flow naturally and leave a lasting mark.")
    elif antar_dignity == "debilitated":
        nuances.append("Results took extra patience and effort before stabilizing.")
    elif (
        maha_pos
        and maha.lord != antar.lord
        and maha_placed is not None
        and antar_placed is not None
        and abs(maha_placed - antar_placed) == 6
    ):
        nuances.append("You may have felt pulled in two opposite directions at once.")
    elif len(conj) >= 3 and antar_placed is not None:
        nuances.append(
            f"Several areas overlapped around {_domain_for(antar_placed)}, "
            "making this a busy turning point."
        )

    # D1 aspect & D9 Navamsa nuance (keeps small time shifts meaningful even on fixed D1 Rashi)
    if "Jupiter" in incoming_aspects and antar.lord != "Jupiter" and len(nuances) < 2:
        nuances.append("Supportive guidance or timely backing helped soften any pressure.")
    elif "Saturn" in incoming_aspects and antar.lord != "Saturn" and len(nuances) < 2:
        nuances.append("Steady patience was required as responsibilities matured gradually.")

    if len(nuances) < 2 and d9_house is not None:
        if d9_house == 7 and mid_age >= 22:
            nuances.append("One-on-one commitment and partnership alignment carried extra weight.")
        elif d9_house == 10 and mid_age >= 21:
            nuances.append("Long-term standing and public career footing quietly took shape.")
        elif antar_pos and antar_pos.rashi_index == antar_pos.navamsa_rashi_index:
            nuances.append("Strong inner alignment gave developments here lasting stability.")

    # Gochar Double Transit (Jupiter + Saturn activating the same milestone houses)
    if len(nuances) < 2:
        bounded_end = min(antar.end_date, today)
        midpoint = antar.start_date + (bounded_end - antar.start_date) // 2
        gochar = compute_gochar_activations(chart, midpoint)
        dt_houses = gochar.double_transit
        story_lower = story.lower()
        if (
            mid_age >= 22
            and 7 in dt_houses
            and "marriage" not in story_lower
            and "relationship" not in story_lower
        ):
            nuances.append("Jupiter and Saturn transits also activated partnership commitments.")
        elif (
            mid_age >= 21
            and 10 in dt_houses
            and "career" not in story_lower
            and "work" not in story_lower
        ):
            nuances.append("Outer transits also placed real momentum on career growth and duties.")
        elif mid_age >= 17 and (4 in dt_houses or 9 in dt_houses):
            nuances.append(
                "Transits backed noticeable shifts around studies, travel, or living setup."
            )

    if period_feedback is not None:
        fb_status, fb_note = period_feedback
        fb_topics = detect_topics(fb_note)
        if fb_status == "correct" and not fb_topics:
            nuances.append("Confirmed by your feedback as matching real events.")
        elif fb_topics:
            topic_key = fb_topics[0]
            cfg = _TOPIC_CONFIGS.get(topic_key)
            topic_label = cfg.label.lower() if cfg else topic_key
            has_d1, has_extra = _period_matches_topic(
                chart, maha.lord, antar.lord, topic_key, chart_aspects
            )
            if has_d1 or has_extra:
                nuances.append(
                    f"Based on your note, {topic_label} themes align with this period's "
                    "planetary and Navamsa links."
                )
            else:
                nuances.append(
                    f"Your note points to {topic_label} here; this chart iteration shows "
                    "lighter backing, so another small shift can verify the fit."
                )

    window = _format_past_period_window(antar.start_date, antar.end_date, today)
    status_tag = " (Active now)" if antar.is_current else ""
    extra = f" {' '.join(nuances[:2])}" if nuances else ""

    text = f"{window} · {maha.lord}/{antar.lord} Antardasha{status_tag}: {story}{extra}"
    return text, chosen_insights


def _select_verifiable_antardashas(
    chart: KundaliChartData,
    today: Optional[date] = None,
    feedback_notes: Optional[Sequence[str]] = None,
) -> Tuple[
    List[Tuple[MahadashaPeriod, AntardashaPeriod]],
    List[Tuple[set[int], str, str]],
]:
    """Select up to 4 chart-distinctive Antardasha windows up to today for verification."""
    ref_today = today or date.today()
    birth_year = chart.calculated_date.year
    current_year = ref_today.year
    noted_years, feedback_entries = _parse_feedback_notes(feedback_notes)

    def _collect_candidates(min_days: int) -> List[Tuple[int, MahadashaPeriod, AntardashaPeriod]]:
        found: List[Tuple[int, MahadashaPeriod, AntardashaPeriod]] = []
        for m in chart.mahadashas:
            if m.start_date > ref_today:
                continue
            for a in m.antardashas:
                if a.start_date > ref_today:
                    continue
                bounded_end = min(a.end_date, ref_today)
                duration_days = (bounded_end - a.start_date).days
                if duration_days < min_days and not a.is_current:
                    continue

                a_pos = _find_planet(chart, a.lord)
                a_ruled, a_placed = _lord_connections(chart, a.lord)
                score = 0
                if a_placed is not None:
                    occ_count = len(_find_house(chart.houses, a_placed).planets)
                    if occ_count >= 3:
                        score += 4
                    elif occ_count == 2:
                        score += 2
                if a_pos and a.lord not in ("Rahu", "Ketu"):
                    if _planet_dignity_label(a.lord, a_pos.rashi_index) is not None:
                        score += 3
                    if a_pos.retrograde:
                        score += 1
                if a_pos is not None and _planet_d9_house(chart, a_pos) in (1, 4, 5, 7, 9, 10):
                    score += 2
                if a.lord in ("Rahu", "Ketu"):
                    score += 2
                if any(h in (1, 4, 7, 8, 10, 12) for h in a_ruled) or a_placed in (
                    1,
                    4,
                    7,
                    8,
                    10,
                    12,
                ):
                    score += 2
                if a.lord == m.lord:
                    # Mahadasha start marks a major 6–20 year chapter shift.
                    score += 3
                else:
                    score += 1
                if a.is_current:
                    score += 4

                antar_years = set(range(a.start_date.year, bounded_end.year + 1))
                if noted_years & antar_years:
                    score += 8
                found.append((score, m, a))
        return found

    candidates = _collect_candidates(180)
    if len(candidates) < 3:
        candidates = _collect_candidates(90)
    if not candidates:
        return [], feedback_entries

    recent_floor = max(birth_year + 10, current_year - 24)
    verifiable = [
        c for c in candidates if min(c[2].end_date.year, current_year) >= recent_floor
    ]
    if len(verifiable) < 3:
        verifiable = [
            c for c in candidates if min(c[2].end_date.year, current_year) >= birth_year + 10
        ]
    if len(verifiable) < 2:
        verifiable = candidates

    selected: List[Tuple[MahadashaPeriod, AntardashaPeriod]] = []
    current_pair = next(((m, a) for _, m, a in verifiable if a.is_current), None)
    older_pool = [c for c in verifiable if not c[2].is_current]

    target_older = 3 if current_pair else 4
    if older_pool:
        slice_count = min(target_older, len(older_pool))
        step = len(older_pool) / slice_count
        for idx in range(slice_count):
            lo = int(idx * step)
            hi = max(lo + 1, int((idx + 1) * step))
            bucket = older_pool[lo:hi]
            best = max(bucket, key=lambda item: (item[0], item[2].start_date))
            selected.append((best[1], best[2]))

    if current_pair is not None:
        selected.append(current_pair)

    selected.sort(key=lambda pair: pair[1].start_date)
    return selected[:4], feedback_entries


def build_past_testable_events(
    chart: KundaliChartData,
    today: Optional[date] = None,
    feedback_notes: Optional[Sequence[str]] = None,
) -> List[str]:
    """Select 3-4 chart-distinctive Antardasha windows up to today for verification."""
    ref_today = today or date.today()
    current_year = ref_today.year
    aspects = compute_house_aspects(chart.planets)
    selected, feedback_entries = _select_verifiable_antardashas(
        chart, today=ref_today, feedback_notes=feedback_notes
    )

    if not selected:
        moon = _find_planet(chart, "Moon")
        if moon:
            return [
                f"Moon in {moon.rashi_name} ({moon.nakshatra} Pada {moon.pada}, "
                f"House {moon.house}) shapes emotional responses."
            ]
        return ["Current Lagna and Moon placement shape overall life patterns."]

    used_insights: set[str] = set()
    descriptions: List[str] = []
    for m, a in selected:
        antar_years = set(range(a.start_date.year, min(a.end_date.year, current_year) + 1))
        matched_fb: Optional[Tuple[str, str]] = None
        for yrs, status, note_text in feedback_entries:
            if yrs & antar_years:
                matched_fb = (status, note_text)
                break
        line, picked = _describe_antardasha_event(
            chart,
            m,
            a,
            ref_today,
            used_insights=used_insights,
            aspects=aspects,
            period_feedback=matched_fb,
        )
        used_insights.update(picked)
        descriptions.append(line)
    return descriptions


def build_gemini_period_anchors(
    chart: KundaliChartData,
    today: Optional[date] = None,
    feedback_notes: Optional[Sequence[str]] = None,
) -> List[dict]:
    """Pre-compute exact D1/D9/Nakshatra/Gochar anchors for Gemini to sharpen past events."""
    ref_today = today or date.today()
    birth_year = chart.calculated_date.year
    aspects = compute_house_aspects(chart.planets)
    selected, feedback_entries = _select_verifiable_antardashas(
        chart, today=ref_today, feedback_notes=feedback_notes
    )

    def _planet_basis(lord: str) -> str:
        ruled, placed = _lord_connections(chart, lord)
        pos = _find_planet(chart, lord)
        d9_h = _planet_d9_house(chart, pos)
        nak_lord = _NAKSHATRA_LORDS.get(pos.nakshatra) if pos else None
        conj = (
            [
                p.rstrip("*")
                for p in _find_house(chart.houses, placed).planets
                if p.rstrip("*") != lord
            ]
            if placed is not None
            else []
        )
        parts = [f"rules H{'/H'.join(str(h) for h in ruled) if ruled else 'None'}"]
        if placed is not None:
            parts.append(f"sits in H{placed}")
        if conj:
            parts.append(f"with {', '.join(conj)}")
        if d9_h is not None:
            parts.append(f"D9 H{d9_h}")
        if pos is not None:
            parts.append(f"Nakshatra {pos.nakshatra} (lord {nak_lord})")
        return ", ".join(parts)

    anchors: List[dict] = []
    used_insights: set[str] = set()
    for m, a in selected:
        bounded_end = min(a.end_date, ref_today)
        midpoint = a.start_date + (bounded_end - a.start_date) // 2
        gochar = compute_gochar_activations(chart, midpoint)
        start_age = max(0, a.start_date.year - birth_year)
        end_age = max(start_age, bounded_end.year - birth_year)
        antar_years = set(range(a.start_date.year, bounded_end.year + 1))
        matched_fb = next(
            (
                (status, note_text)
                for yrs, status, note_text in feedback_entries
                if yrs & antar_years
            ),
            None,
        )
        hypothesis, picked = _describe_antardasha_event(
            chart,
            m,
            a,
            ref_today,
            used_insights=used_insights,
            aspects=aspects,
            period_feedback=matched_fb,
        )
        used_insights.update(picked)

        window = _format_past_period_window(a.start_date, a.end_date, ref_today)
        if a.is_current:
            window = f"{window} (Active now)"
        anchors.append(
            {
                "exact_window_header": f"{window} · {m.lord}/{a.lord} Antardasha",
                "age_range": f"{start_age}–{end_age}",
                "mahadasha_lord_basis": f"{m.lord}: {_planet_basis(m.lord)}",
                "antardasha_lord_basis": f"{a.lord}: {_planet_basis(a.lord)}",
                "gochar_jupiter_house": gochar.jupiter_house,
                "gochar_saturn_house": gochar.saturn_house,
                "gochar_double_transit_houses": gochar.double_transit,
                "user_feedback_note": matched_fb[1] if matched_fb else None,
                "chart_specific_baseline": hypothesis,
            }
        )
    return anchors


def build_rich_chart_context(chart: KundaliChartData) -> dict:
    """Build enriched chart context with house lords, aspects, and Dasha windows for Gemini."""
    aspects = compute_house_aspects(chart.planets)
    house_lords = []
    for h in chart.houses:
        lord_name = RASHI_LORDS[h.rashi_index]
        lord_pos = _find_planet(chart, lord_name)
        house_lords.append(
            {
                "house": h.house_number,
                "sign": h.rashi_name,
                "lord": lord_name,
                "lord_placed_in_house": lord_pos.house if lord_pos else None,
                "lord_placed_in_sign": lord_pos.rashi_name if lord_pos else None,
                "lord_d9_sign": lord_pos.navamsa_rashi_name if lord_pos else None,
                "occupants": h.planets,
                "aspected_by": aspects.get(h.house_number, []),
            }
        )

    d9_house_lords = [
        {
            "d9_house": h.house_number,
            "d9_sign": h.rashi_name,
            "lord": RASHI_LORDS[h.rashi_index],
            "occupants": h.planets,
        }
        for h in chart.navamsa_houses
    ]

    dasha_timeline = [
        {
            "lord": m.lord,
            "start": str(m.start_date),
            "end": str(m.end_date),
            "is_current": m.is_current,
            "antardashas": [
                {
                    "lord": a.lord,
                    "start": str(a.start_date),
                    "end": str(a.end_date),
                    "is_current": a.is_current,
                }
                for a in m.antardashas
            ],
        }
        for m in chart.mahadashas
        if m.start_date.year <= chart.calculated_date.year + 80
    ]

    return {
        "birth_date": str(chart.calculated_date),
        "birth_time": chart.calculated_time.strftime("%H:%M:%S"),
        "place": chart.place_name,
        "ayanamsa": chart.ayanamsa,
        "lagna": {
            "rashi": chart.lagna.rashi_name,
            "degree": chart.lagna.degree_formatted,
            "nakshatra": f"{chart.lagna.nakshatra} (Pada {chart.lagna.pada})",
            "navamsa_lagna": chart.lagna.navamsa_rashi_name,
        },
        "d1_houses_and_lords": house_lords,
        "d9_navamsa_houses": d9_house_lords,
        "planets": [
            {
                "name": p.name,
                "rashi": p.rashi_name,
                "house": p.house,
                "degree": p.degree_formatted,
                "nakshatra": f"{p.nakshatra} (Pada {p.pada})",
                "dignity": _planet_dignity_label(p.name, p.rashi_index),
                "retrograde": p.retrograde,
                "navamsa": p.navamsa_rashi_name,
            }
            for p in chart.planets
        ],
        "vimshottari_dashas_and_antardashas": dasha_timeline[:6],
        "nearby_lagna_or_navamsa_transitions": [t.model_dump() for t in chart.nearby_transitions],
        "manglik_check": _assess_manglik_plain(chart, aspects),
        "spiritual_profile": _assess_spirituality_plain(chart, aspects),
        "yogas_and_doshas": _assess_yogas_plain(chart, aspects),
    }
