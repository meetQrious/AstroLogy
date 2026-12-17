import re
from dataclasses import dataclass
from datetime import date
from typing import Dict, List, Optional, Tuple

from app.schemas.kundali import (
    AntardashaPeriod,
    HouseInfo,
    KundaliChartData,
    MahadashaPeriod,
    PlanetPosition,
)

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
    "siblings": ("sibling", "brother", "sister", "family", "parents", "mother", "father"),
    "personality": ("personality", "nature", "character", "appearance", "health", "lagna"),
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


def compute_house_aspects(planets: List[PlanetPosition]) -> Dict[int, List[str]]:
    """Compute Parashari planetary aspects onto each house 1..12."""
    aspects: Dict[int, List[str]] = {h: [] for h in range(1, 13)}
    extra_offsets: Dict[str, Tuple[int, ...]] = {
        "Mars": (4, 8),
        "Jupiter": (5, 9),
        "Saturn": (3, 10),
        "Rahu": (5, 9),
        "Ketu": (5, 9),
    }
    for p in planets:
        offsets = (7,) + extra_offsets.get(p.name, ())
        for offset in offsets:
            target = ((p.house - 1 + offset - 1) % 12) + 1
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
    return score


def find_topic_timing_windows(
    chart: KundaliChartData,
    topic: str,
    max_windows: int = 5,
) -> List[str]:
    """Find past and upcoming Mahadasha/Antardasha windows activating a life topic."""
    cfg = _TOPIC_CONFIGS.get(topic, _TOPIC_CONFIGS["personality"])
    birth_year = chart.calculated_date.year
    min_year = birth_year + (18 if topic in ("marriage", "profession", "finance") else 10)
    max_year = birth_year + 70

    scored_windows: List[Tuple[int, date, str]] = []
    for m in chart.mahadashas:
        m_score = _score_lord_for_topic(chart, m.lord, cfg)
        for a in m.antardashas:
            if a.end_date.year < min_year or a.start_date.year > max_year:
                continue
            a_score = _score_lord_for_topic(chart, a.lord, cfg)
            total = m_score + a_score
            if total >= 3:
                tag = " (Active now)" if a.is_current else ""
                label = (
                    f"{a.start_date.strftime('%b %Y')} – {a.end_date.strftime('%b %Y')}: "
                    f"{m.lord} Mahadasha / {a.lord} Antardasha{tag}"
                )
                scored_windows.append((total, a.start_date, label))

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
    nearest = min(
        chart.nearby_transitions,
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
    lord5 = RASHI_LORDS[h5.rashi_index]
    lord5_pos = _find_planet(chart, lord5)
    mercury = _find_planet(chart, "Mercury")
    jupiter = _find_planet(chart, "Jupiter")

    influencers: List[str] = [lord5]
    for occ in h5.planets + h4.planets:
        clean = occ.rstrip("*")
        if clean not in influencers:
            influencers.append(clean)
    for asp in aspects.get(5, []):
        if asp not in influencers:
            influencers.append(asp)
    if "Mercury" not in influencers:
        influencers.append("Mercury")

    stream_ideas = [
        _PLANET_EDUCATION_STREAMS[p]
        for p in influencers[:2]
        if p in _PLANET_EDUCATION_STREAMS
    ]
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
        f"• Likely Education Stream: {' / '.join(stream_ideas)}.",
        f"• Academic Houses: 4th in {h4.rashi_name.split(' ')[0]}, "
        f"5th in {h5.rashi_name.split(' ')[0]} (lord {lord5} {lord5_where}), "
        f"9th (higher study) in {h9.rashi_name.split(' ')[0]}.",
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
    if any(p.rstrip("*") in ("Venus", "Rahu") for p in d9_7th.planets):
        love_score += 1
        love_reasons.append("Venus/Rahu in D9 7th house")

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

    if love_score >= arranged_score + 2:
        verdict = "Love / Self-Choice Marriage (strong indicators)"
    elif arranged_score >= love_score + 2:
        verdict = "Arranged / Family-Guided Marriage (strong indicators)"
    else:
        verdict = "Semi-Arranged / Love-cum-Arranged (mixed indicators)"

    reasons = love_reasons + arranged_reasons
    reason_text = "; ".join(reasons[:4]) if reasons else "balanced 5th/7th/9th placements"
    return verdict, reason_text


def analyze_topic_from_chart(
    chart: KundaliChartData,
    topic: str,
    include_timing_windows: bool = False,
) -> str:
    """Build a clean, chart-accurate reading for a specific topic to aid rectification."""
    cfg = _TOPIC_CONFIGS.get(topic, _TOPIC_CONFIGS["personality"])
    aspects = compute_house_aspects(chart.planets)

    h_info = _find_house(chart.houses, cfg.primary_house)
    lord_name = RASHI_LORDS[h_info.rashi_index]
    lord_pos = _find_planet(chart, lord_name)
    occupants = h_info.planets or ["None"]
    aspecting = aspects.get(cfg.primary_house, [])

    lines: List[str] = [f"{cfg.label} (Current {chart.lagna.rashi_name} Lagna Chart)"]

    if lord_pos:
        lines.append(
            f"• House {cfg.primary_house}: {h_info.rashi_name}, ruled by {lord_name} "
            f"(placed in House {lord_pos.house} in {lord_pos.rashi_name} at "
            f"{lord_pos.degree_formatted}, D9 Navamsa: {lord_pos.navamsa_rashi_name}"
            f"{', retrograde' if lord_pos.retrograde else ''})."
        )
    else:
        lines.append(f"• House {cfg.primary_house}: {h_info.rashi_name} (lord {lord_name}).")

    aspect_text = ", ".join(aspecting) if aspecting else "none"
    lines.append(
        f"• Planets in House {cfg.primary_house}: {', '.join(occupants)} | "
        f"Aspects on House {cfg.primary_house}: {aspect_text}."
    )

    if topic == "profession":
        sign_trait = _SIGN_PROFESSION_TRAITS.get(h_info.rashi_index, "")
        karaka_notes = []
        for k in cfg.karakas:
            kp = _find_planet(chart, k)
            if kp:
                karaka_notes.append(f"{k} in House {kp.house} ({kp.rashi_name.split(' ')[0]})")
        lord_flavor = _PLANET_CAREER_FLAVOR.get(lord_name, "")
        lines.append(
            f"• Career Indication: {h_info.rashi_name} on the 10th favors {sign_trait}. "
            f"10th lord {lord_name} brings {lord_flavor}. "
            f"Key indicators: {', '.join(karaka_notes)}."
        )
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
        lines.append(f"• Love vs Arranged: {verdict} ({reason_text}).")
        lines.append(
            f"• Marriage Indication: 7th in {h_info.rashi_name} suggests {sign_trait}, "
            f"and 7th lord {lord_name} points to {flavor}."
        )
        lines.append(
            f"• Navamsa (D9) & Karakas: D9 Lagna is {chart.lagna.navamsa_rashi_name}; "
            f"D9 7th house is {d9_7th.rashi_name} (lord {d9_7th_lord}, occupants: "
            f"{', '.join(d9_7th.planets) if d9_7th.planets else 'None'}). {v_str}; {j_str}."
        )
        marriage_windows = find_topic_timing_windows(chart, "marriage", max_windows=4)
        if marriage_windows:
            lines.append("• Likely Marriage Year Windows:")
            for w in marriage_windows:
                lines.append(f"  - {w}")
    elif topic == "education":
        lines.extend(_assess_education_stream(chart, aspects))

    if include_timing_windows and topic != "marriage":
        windows = find_topic_timing_windows(chart, topic, max_windows=4)
        if windows:
            lines.append(f"• Strongest {cfg.label} Windows:")
            for w in windows:
                lines.append(f"  - {w}")

    lines.append(f"• Rectification Check: {_sensitivity_note(chart, cfg.primary_house)}")
    return "\n".join(lines)


_HOUSE_STAGE_THEMES: Dict[int, Dict[str, str]] = {
    1: {
        "child": "early health, physical growth, and family attention",
        "teen": "confidence, health, and personal independence",
        "young_adult": "self-direction, health/fitness, and a fresh personal start",
        "adult": "personal identity, health focus, and self-initiated changes",
    },
    2: {
        "child": "early family environment and schooling",
        "teen": "family focus, speech/communication, and school expenses",
        "young_adult": "first earnings, family finances, or speech/communication roles",
        "adult": "income/savings shifts, family responsibilities, or asset decisions",
    },
    3: {
        "child": "siblings, curiosity, and local travel",
        "teen": "sibling milestones, hands-on skills, and short trips",
        "young_adult": "self-started projects, communication/tech skills, and short travel",
        "adult": "entrepreneurial effort, media/communication work, or sibling events",
    },
    4: {
        "child": "home changes, mother's care, and early schooling",
        "teen": "school/board exams, home environment shifts, or mother-related focus",
        "young_adult": "college/degree studies, moving homes, or vehicle/comfort upgrades",
        "adult": "home/property move or purchase, vehicle upgrade, and domestic stability",
    },
    5: {
        "child": "early learning and creative play",
        "teen": "academic exams, creative talents, or competitive interests",
        "young_adult": "higher/specialized study, romance/dating, or creative work",
        "adult": "creative/advisory projects, speculation, or children-related milestones",
    },
    6: {
        "child": "daily routine adjustments or minor health sensitivity",
        "teen": "competitive exams, sports discipline, or routine health care",
        "young_adult": "competitive interviews/exams, heavy workload, or health discipline",
        "adult": "service/work pressure, overcoming rivals/disputes, or health management",
    },
    7: {
        "child": "early social play and family outings",
        "teen": "close friendships and peer/public interactions",
        "young_adult": "serious relationship/partnership or early marriage discussions",
        "adult": "marriage/committed partnership milestone, business tie-up, or client growth",
    },
    8: {
        "child": "sudden family routine shifts or minor health sensitivity",
        "teen": "unexpected environment changes or deep analytical interests",
        "young_adult": "sudden pivot in study/residence or deep technical/research focus",
        "adult": "major life/career reset, research depth, or shared/tax/inheritance matters",
    },
    9: {
        "child": "father/elder guidance and family travels",
        "teen": "mentorship, father-related milestone, or long-distance travel",
        "young_adult": "university/higher study, mentors, or long-distance/foreign travel",
        "adult": "higher learning, advisory roles, long travel, or father-related events",
    },
    10: {
        "child": "parental career/status changes affecting the home",
        "teen": "school leadership, career stream choice, or parental work shifts",
        "young_adult": "first job/internship, career launch, or public recognition",
        "adult": "job change, promotion, leadership responsibility, or public status shift",
    },
    11: {
        "child": "elder sibling milestones and family gains",
        "teen": "friend circle expansion, school awards, or elder sibling events",
        "young_adult": "social/professional networking, side income, or achieving key goals",
        "adult": "income growth, promotions/gains, influential network, or major goals met",
    },
    12: {
        "child": "family travel/relocation or sleep/health sensitivity",
        "teen": "staying away/hostel life, foreign interest, or heightened expenses",
        "young_adult": "relocation away from hometown/abroad, high expenses, or quiet study",
        "adult": "foreign relocation/MNC links, major expenses, or introspective retreat",
    },
}

_PLANET_EVENT_FLAVOR: Dict[str, str] = {
    "Sun": "authority or visibility",
    "Moon": "emotional or home shifts",
    "Mars": "bold action or friction",
    "Mercury": "study, analytics, or trade",
    "Jupiter": "growth, guidance, or expansion",
    "Venus": "relationships, comforts, or creative style",
    "Saturn": "steady effort or delayed rewards",
    "Rahu": "unconventional breakthroughs or sudden shifts",
    "Ketu": "detachment, closures, or niche focus",
}


def _age_stage(age: int) -> str:
    if age < 12:
        return "child"
    if age < 18:
        return "teen"
    if age < 25:
        return "young_adult"
    return "adult"


def _planet_activated_houses(chart: KundaliChartData, planet_name: str) -> List[int]:
    """Return distinct houses activated by a planet via placement, lordship, and conjunction."""
    ruled, placed = _lord_connections(chart, planet_name)
    ordered: List[int] = []
    if placed is not None:
        ordered.append(placed)
    for h in ruled:
        if h not in ordered:
            ordered.append(h)

    # Rahu/Ketu channel their sign dispositor heavily in addition to their occupied house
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


def _describe_antardasha_event(
    chart: KundaliChartData,
    maha: MahadashaPeriod,
    antar: AntardashaPeriod,
    today: date,
) -> str:
    """Build a Lagna-specific, age-appropriate past-event verification line."""
    birth_year = chart.calculated_date.year
    current_year = today.year
    bounded_end_year = min(antar.end_date.year, current_year)
    mid_age = max(0, ((antar.start_date.year + bounded_end_year) // 2) - birth_year)
    stage = _age_stage(mid_age)

    antar_pos = _find_planet(chart, antar.lord)
    antar_ruled, antar_placed = _lord_connections(chart, antar.lord)
    maha_ruled, maha_placed = _lord_connections(chart, maha.lord)

    # Combine activated houses, prioritizing Antardasha planet's placement & lordships
    combined_houses: List[int] = []
    for h in _planet_activated_houses(chart, antar.lord) + _planet_activated_houses(
        chart, maha.lord
    ):
        if h not in combined_houses:
            combined_houses.append(h)

    # Pick top 2 distinct house themes tailored to native's age stage
    priority_order = (10, 7, 4, 9, 11, 12, 5, 8, 6, 3, 2, 1)
    chosen_houses = [h for h in combined_houses if h in priority_order][:2]
    if not chosen_houses:
        chosen_houses = [1]

    themes = [_HOUSE_STAGE_THEMES[h][stage] for h in chosen_houses]
    theme_text = " alongside ".join(themes) if len(themes) == 2 else themes[0]

    # Build concise chart-grounding note (Lagna-dependent house & conjunctions)
    grounding_parts: List[str] = []
    if antar_ruled:
        ruled_str = "/".join(f"H{h}" for h in antar_ruled)
        grounding_parts.append(f"{antar.lord} ({ruled_str} lord in H{antar_placed or '?'})")
    elif antar_placed is not None:
        conj = [
            p
            for p in _find_house(chart.houses, antar_placed).planets
            if p.rstrip("*") != antar.lord
        ]
        conj_str = f" with {', '.join(conj[:2])}" if conj else ""
        grounding_parts.append(f"{antar.lord} in H{antar_placed}{conj_str}")

    if maha.lord != antar.lord:
        if maha_ruled:
            m_ruled_str = "/".join(f"H{h}" for h in maha_ruled)
            grounding_parts.append(f"{maha.lord} {m_ruled_str}->H{maha_placed or '?'}")
        elif maha_placed is not None:
            grounding_parts.append(f"{maha.lord} in H{maha_placed}")

    if antar_pos and antar_pos.retrograde:
        grounding_parts.append("retrograde")

    grounding = "; ".join(grounding_parts)
    flavor = _PLANET_EVENT_FLAVOR.get(antar.lord, "notable shifts")
    window = _format_past_year_window(antar.start_date.year, antar.end_date.year, current_year)
    status_tag = " · Active now" if antar.is_current else ""

    return (
        f"{window} ({maha.lord}/{antar.lord} Antardasha{status_tag} · {grounding}): "
        f"Age ~{mid_age} phase pointing to {theme_text}, marked by {flavor}."
    )


def build_past_testable_events(
    chart: KundaliChartData,
    today: Optional[date] = None,
) -> List[str]:
    """Select 3-4 well-spaced, Lagna-specific Antardasha windows up to today for verification."""
    ref_today = today or date.today()
    birth_year = chart.calculated_date.year
    current_year = ref_today.year

    candidates: List[Tuple[int, MahadashaPeriod, AntardashaPeriod]] = []
    high_signal_houses = {1, 4, 5, 7, 9, 10, 11, 12}

    for m in chart.mahadashas:
        if m.start_date > ref_today:
            continue
        for a in m.antardashas:
            if a.start_date > ref_today:
                continue
            bounded_end = min(a.end_date, ref_today)
            duration_days = (bounded_end - a.start_date).days
            if duration_days < 90 and not a.is_current:
                continue

            activated = set(_planet_activated_houses(chart, a.lord))
            score = len(activated & high_signal_houses) * 2
            if m.lord != a.lord:
                score += 1
            if a.is_current:
                score += 3
            candidates.append((score, m, a))

    if not candidates:
        moon = _find_planet(chart, "Moon")
        if moon:
            return [
                f"Moon in {moon.rashi_name} ({moon.nakshatra} Pada {moon.pada}, "
                f"House {moon.house}) shapes emotional responses."
            ]
        return ["Current Lagna and Moon placement shape overall life patterns."]

    # Prefer verifiable age >= 12 and within recent 24 years when enough candidates exist
    recent_floor = max(birth_year + 12, current_year - 24)
    verifiable = [
        c for c in candidates if min(c[2].end_date.year, current_year) >= recent_floor
    ]
    if len(verifiable) < 3:
        verifiable = [
            c for c in candidates if min(c[2].end_date.year, current_year) >= birth_year + 12
        ]
    if len(verifiable) < 2:
        verifiable = candidates

    selected: List[Tuple[MahadashaPeriod, AntardashaPeriod]] = []
    current_pair = next(((m, a) for _, m, a in verifiable if a.is_current), None)
    older_pool = [c for c in verifiable if not c[2].is_current]

    # Divide earlier verifiable timeline into 3 slices so events span distinct life phases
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
    return [_describe_antardasha_event(chart, m, a, ref_today) for m, a in selected[:4]]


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
                "retrograde": p.retrograde,
                "navamsa": p.navamsa_rashi_name,
            }
            for p in chart.planets
        ],
        "vimshottari_dashas_and_antardashas": dasha_timeline[:6],
        "nearby_lagna_or_navamsa_transitions": [t.model_dump() for t in chart.nearby_transitions],
    }
