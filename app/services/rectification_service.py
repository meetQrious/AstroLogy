import asyncio
import json
import re
from dataclasses import dataclass
from datetime import date
from typing import Dict, List, Optional, Sequence

from google import genai
from google.genai import types
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.schemas.kundali import KundaliChartData, KundaliSummary
from app.services import vedic_analysis

_RASHI_TRAITS: Dict[int, str] = {
    0: "action-oriented, pioneering, and quick to initiate new paths",
    1: "steady, practical, value-driven, and persistent under pressure",
    2: "curious, communicative, adaptable, and intellectually agile",
    3: "intuitive, protective, emotionally perceptive, and family-oriented",
    4: "expressive, proud, creative, and naturally drawn to leadership",
    5: "analytical, detail-focused, methodical, and service-minded",
    6: "diplomatic, partnership-oriented, aesthetic, and balance-seeking",
    7: "intense, investigative, resilient, and private about inner motives",
    8: "philosophical, optimistic, independent, and drawn to higher learning",
    9: "disciplined, ambitious, structured, and focused on long-term mastery",
    10: "unconventional, systems-minded, idealistic, and socially aware",
    11: "imaginative, empathetic, contemplative, and spiritually receptive",
}


class _GeminiSummaryPayload(BaseModel):
    headline: str
    core_personality: str
    strengths_and_themes: List[str] = Field(min_length=2, max_length=5)
    testable_past_events: List[str] = Field(min_length=2, max_length=5)
    rectification_note: str


class _GeminiRectificationPayload(BaseModel):
    assistant_reply: str
    proposed_time_shift_minutes: int = Field(default=0, ge=-360, le=360)
    follow_up_questions: List[str] = Field(default_factory=list, max_length=4)
    ready_to_confirm: bool = False


@dataclass
class RectificationDecision:
    assistant_reply: str
    proposed_time_shift_minutes: int
    follow_up_questions: List[str]
    ready_to_confirm: bool
    used_gemini: bool


def _chart_context_dict(chart: KundaliChartData) -> dict:
    return vedic_analysis.build_rich_chart_context(chart)


def _sanitize_past_events(
    events: Sequence[str],
    chart: KundaliChartData,
    today: Optional[date] = None,
) -> List[str]:
    """Clamp any ongoing end-years to current_year and drop purely future event lines."""
    ref_today = today or date.today()
    current_year = ref_today.year
    cleaned: List[str] = []

    range_pattern = re.compile(r"\b((?:19|20|21)\d{2})\s*[–-]\s*((?:19|20|21)\d{2})\b")
    year_pattern = re.compile(r"\b((?:19|20|21)\d{2})\b")

    for raw_item in events:
        skip_item = False

        def _clamp_range(match: re.Match[str]) -> str:
            nonlocal skip_item
            start_yr = int(match.group(1))
            end_yr = int(match.group(2))
            if start_yr > current_year:
                skip_item = True
                return match.group(0)
            return vedic_analysis._format_past_year_window(start_yr, end_yr, current_year)

        updated = range_pattern.sub(_clamp_range, raw_item)
        if skip_item:
            continue
        if any(int(yr) > current_year for yr in year_pattern.findall(updated)):
            continue
        cleaned.append(updated)

    if len(cleaned) < 2:
        return vedic_analysis.build_past_testable_events(chart, ref_today)
    return cleaned[:4]


def _build_builtin_summary(
    profile_name: str,
    chart: KundaliChartData,
    today: Optional[date] = None,
) -> KundaliSummary:
    lagna_trait = _RASHI_TRAITS.get(chart.lagna.rashi_index, "balanced and observant")
    moon = next((p for p in chart.planets if p.name == "Moon"), chart.lagna)
    sun = next((p for p in chart.planets if p.name == "Sun"), chart.lagna)
    tenth_house = next((h for h in chart.houses if h.house_number == 10), None)
    seventh_house = next((h for h in chart.houses if h.house_number == 7), None)
    tenth_lord = (
        vedic_analysis.RASHI_LORDS[tenth_house.rashi_index] if tenth_house else "Unknown"
    )
    seventh_lord = (
        vedic_analysis.RASHI_LORDS[seventh_house.rashi_index] if seventh_house else "Unknown"
    )
    tenth_lord_pos = next((p for p in chart.planets if p.name == tenth_lord), None)
    seventh_lord_pos = next((p for p in chart.planets if p.name == seventh_lord), None)

    tenth_text = (
        f"10th house in {tenth_house.rashi_name} "
        f"(lord {tenth_lord} in House {tenth_lord_pos.house if tenth_lord_pos else '?'}"
        + (f", hosts {', '.join(tenth_house.planets)}" if tenth_house.planets else "")
        + ")"
        if tenth_house
        else "10th house career axis"
    )
    seventh_text = (
        f"7th house in {seventh_house.rashi_name} "
        f"(lord {seventh_lord} in House {seventh_lord_pos.house if seventh_lord_pos else '?'}"
        + (f", hosts {', '.join(seventh_house.planets)}" if seventh_house.planets else "")
        + ")"
        if seventh_house
        else "7th house partnership axis"
    )

    testable_events = vedic_analysis.build_past_testable_events(chart, today=today)

    strengths = [
        f"Lagna in {chart.lagna.rashi_name} at {chart.lagna.degree_formatted} "
        f"with D9 Navamsa Lagna in {chart.lagna.navamsa_rashi_name}.",
        f"Moon in {moon.rashi_name} ({moon.nakshatra} Nakshatra, House {moon.house}) "
        f"and Sun in {sun.rashi_name} (House {sun.house}).",
        f"Career & public path: {tenth_text}.",
        f"Relationships & partnerships: {seventh_text}.",
    ]

    nearest = chart.nearby_transitions[0] if chart.nearby_transitions else None
    rect_note = (
        f"Lagna sits at {chart.lagna.degree_formatted} in {chart.lagna.rashi_name}. "
        + (
            f"A birth-time shift of {nearest.shift_minutes:+d} min ({nearest.time_str}) "
            f"changes Lagna/Navamsa to {nearest.rashi_name} / {nearest.navamsa_rashi_name}."
            if nearest
            else (
                "Tell me which past events feel accurate or off so we can verify "
                "or adjust the birth time."
            )
        )
    )

    return KundaliSummary(
        headline=f"{profile_name} — {chart.lagna.rashi_name} Lagna · {moon.rashi_name} Rashi",
        core_personality=(
            f"With {chart.lagna.rashi_name} rising and Moon in {moon.rashi_name} "
            f"({moon.nakshatra} Nakshatra), you tend to be {lagna_trait}. "
            f"Your D9 Navamsa Lagna in {chart.lagna.navamsa_rashi_name} refines how "
            f"relationships, inner conviction, and mid-life direction unfold."
        ),
        strengths_and_themes=strengths,
        testable_past_events=testable_events[:4],
        rectification_note=rect_note,
        generated_by="builtin",
    )


def _call_gemini_json(prompt: str, schema_model: type[BaseModel]) -> Optional[str]:
    settings = get_settings()
    if not settings.gemini_api_key:
        return None
    client = genai.Client(api_key=settings.gemini_api_key)
    response = client.models.generate_content(
        model=settings.gemini_model,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=schema_model,
            temperature=0.4,
        ),
    )
    return response.text


async def generate_kundali_summary(
    profile_name: str,
    chart: KundaliChartData,
) -> KundaliSummary:
    """Generate a Kundali summary using Gemini if configured, else deterministic fallback."""
    settings = get_settings()
    today = date.today()
    if settings.gemini_api_key:
        prompt = (
            "You are an expert Vedic (Jyotish) astrologer helping a user verify their Kundali.\n"
            f"Native name: {profile_name}\n"
            f"Current date: {today.isoformat()} (current year: {today.year})\n"
            f"Calculated Kundali JSON:\n{json.dumps(_chart_context_dict(chart), indent=2)}\n\n"
            "Write a clear, grounded summary in simple, everyday English (avoid heavy Sanskrit "
            "jargon without explaining what it means in real life) so the user can fact-check:\n"
            "- headline: short title with Lagna and Moon Rashi\n"
            "- core_personality: 2-3 concise sentences based on Lagna, Moon, Sun, and D9 Lagna\n"
            "- strengths_and_themes: 3-4 specific points referencing houses and planets\n"
            "- testable_past_events: 3-4 specific dated Antardasha windows from "
            "vimshottari_dashas_and_antardashas strictly between birth year "
            f"({chart.calculated_date.year}) and current year ({today.year}) — NEVER include "
            f"any year after {today.year} (clamp active periods to {today.year}). Format each "
            "as '<years> · <Maha>/<Antar> Antardasha: <natural plain-English description>'. "
            "Write the description in 100% easy, everyday human English (NO astrological jargon "
            "like 'House 9', 'Vrishabha', 'retrograde', 'exalted', 'Budhaditya', or 'Look for:'), "
            "and NEVER write generic milestones ('went to school', 'board exams', 'growth spurt'). "
            "Translate THIS chart's unique conjunctions, dignities, and house-lordship links "
            "into specific real-life turning points\n"
            "- rectification_note: mention how close the Lagna/Navamsa degree is to a boundary."
        )
        try:
            raw = await asyncio.to_thread(_call_gemini_json, prompt, _GeminiSummaryPayload)
            if raw:
                parsed = _GeminiSummaryPayload.model_validate_json(raw)
                data = parsed.model_dump()
                data["testable_past_events"] = _sanitize_past_events(
                    data["testable_past_events"], chart, today=today
                )
                return KundaliSummary(**data, generated_by="gemini")
        except Exception:
            pass

    return _build_builtin_summary(profile_name, chart, today=today)


def _parse_explicit_shift(message: str) -> Optional[int]:
    lower = message.lower()
    match = re.search(r"([+-]?\d+)\s*(min|mins|minute|minutes|hr|hrs|hour|hours)", lower)
    if not match:
        return None
    value = int(match.group(1))
    unit = match.group(2)
    minutes = value * 60 if unit.startswith("h") else value
    if "earlier" in lower or "back" in lower or "before" in lower:
        minutes = -abs(minutes)
    elif "later" in lower or "forward" in lower or "after" in lower:
        minutes = abs(minutes)
    return max(-360, min(360, minutes))


def _pick_candidate_shift(
    chart: KundaliChartData,
    uncertainty_minutes: int,
    already_tried_shifts: Sequence[int],
    prefer_lagna_change: bool,
) -> int:
    limit = max(uncertainty_minutes, 60)
    candidates = [
        t for t in chart.nearby_transitions
        if abs(t.shift_minutes) <= limit and t.shift_minutes != 0
    ]
    if prefer_lagna_change:
        lagna_changes = [
            t for t in candidates if t.rashi_name != chart.lagna.rashi_name
        ]
        if lagna_changes:
            candidates = lagna_changes

    candidates.sort(key=lambda t: abs(t.shift_minutes))
    for cand in candidates:
        if cand.shift_minutes not in already_tried_shifts:
            return cand.shift_minutes

    if candidates:
        return candidates[0].shift_minutes

    default_step = -15 if -15 not in already_tried_shifts else 15
    return default_step


def _builtin_rectification_turn(
    chart: KundaliChartData,
    uncertainty_minutes: int,
    total_shift_minutes: int,
    user_message: str,
    tried_shifts: Sequence[int],
    profile_name: str = "Native",
) -> RectificationDecision:
    lower = user_message.lower()
    topics = vedic_analysis.detect_topics(user_message)
    years = vedic_analysis.extract_years(user_message)
    timing_asked = vedic_analysis.is_timing_question(user_message)
    is_question = (
        "?" in lower
        or timing_asked
        or any(
            lower.startswith(prefix)
            for prefix in ("what ", "when ", "which ", "how ", "will ", "can ", "tell me", "check ")
        )
    )

    negative_markers = (
        "not right",
        "wrong",
        "incorrect",
        "doesn't match",
        "does not match",
        "didn't match",
        "did not match",
        "doesn't fit",
        "does not fit",
        "not matching",
        "not accurate",
        "is different",
        "was different",
        "quite different",
    )
    partial_markers = ("half", "partial", "somewhat", "partly", "some right")
    positive_markers = (
        "satisfied",
        "looks right",
        "accurate",
        "matches",
        "perfect",
        "correct",
        "this is right",
    )

    is_negative = any(m in lower for m in negative_markers) or bool(
        re.search(r"\bno\b", lower)
    )
    is_partial = any(m in lower for m in partial_markers)
    is_positive = (
        any(m in lower for m in positive_markers) and not is_negative and not is_partial
    )

    if is_positive:
        return RectificationDecision(
            assistant_reply=(
                f"Great — your current chart at {chart.calculated_time.strftime('%H:%M')} "
                f"({chart.lagna.rashi_name} Lagna, Navamsa {chart.lagna.navamsa_rashi_name}) "
                f"aligns with your life events. Click 'Confirm & Save Rectified Time' whenever "
                f"you're ready to lock this in."
            ),
            proposed_time_shift_minutes=0,
            follow_up_questions=[],
            ready_to_confirm=True,
            used_gemini=False,
        )

    explicit_shift = _parse_explicit_shift(user_message)
    if explicit_shift is not None and explicit_shift != 0:
        return RectificationDecision(
            assistant_reply=(
                f"I've shifted the birth time by {explicit_shift:+d} minutes and recalculated the "
                f"Kundali chart and summary. Please review the updated Lagna, houses, and Dasha "
                f"periods—do these past event windows fit better now?"
            ),
            proposed_time_shift_minutes=explicit_shift,
            follow_up_questions=[
                "Yes, this matches much better now",
                "Tell me about my profession based on this updated chart",
                "What does this updated chart say about marriage?",
            ],
            ready_to_confirm=False,
            used_gemini=False,
        )

    # Pure topic, year, or timing inquiry -> answer from current chart without shifting time
    if (years or topics or is_question) and not is_negative and not is_partial:
        sections: List[str] = []
        if years:
            for yr in years[:2]:
                sections.append(vedic_analysis.analyze_year_in_chart(chart, yr, topics))
        if topics:
            for t in topics[:2]:
                sections.append(
                    vedic_analysis.analyze_topic_from_chart(
                        chart,
                        t,
                        include_timing_windows=timing_asked and not years,
                        profile_name=profile_name,
                    )
                )
        elif not years:
            planet_or_house = vedic_analysis.analyze_planet_or_house(chart, user_message)
            if planet_or_house:
                sections.append(planet_or_house)
            else:
                active_maha = next((m for m in chart.mahadashas if m.is_current), None)
                active_antar = (
                    next((a for a in active_maha.antardashas if a.is_current), None)
                    if active_maha
                    else None
                )
                dasha_line = (
                    f"Active period: {active_maha.lord} Mahadasha"
                    + (f" / {active_antar.lord} Antardasha" if active_antar else "")
                    if active_maha
                    else "Current Dasha active"
                )
                sections.append(
                    f"Chart Overview for {profile_name} ({chart.lagna.rashi_name} Lagna, "
                    f"Navamsa {chart.lagna.navamsa_rashi_name})\n"
                    f"• {dasha_line}.\n"
                    "• I didn't recognize a specific topic in that question. Ask about: "
                    "birth details (date, time, Rashi, Lagna), profession, marriage & timing, "
                    "kids/children, education, money/property, health, relocation, siblings, "
                    "current Dasha, any planet/house, or a year (e.g. 'How is 2027?')."
                )

        verify_prompts = [
            f"• {vedic_analysis._TOPIC_CONFIGS[t].verification_question}"
            for t in topics[:2]
            if t in vedic_analysis._TOPIC_CONFIGS and t != "birth_info"
        ]
        reply = "\n\n".join(sections)
        if verify_prompts:
            reply += "\n\nHelp verify this chart:\n" + "\n".join(verify_prompts)

        return RectificationDecision(
            assistant_reply=reply,
            proposed_time_shift_minutes=0,
            follow_up_questions=[
                "Yes, this matches my real life",
                "Not right — my actual experience was different",
                "Half right — let's test an adjacent time",
            ],
            ready_to_confirm=False,
            used_gemini=False,
        )

    # Disputed / half-right feedback -> shift birth time and explain relevant houses
    questions: List[str] = []
    if "profession" in topics or "education" in topics:
        questions.append(
            "In which exact year did your biggest career or education pivot happen, "
            "and what is your field of work?"
        )
    if "marriage" in topics:
        questions.append(
            "Did a major relationship or marriage milestone happen, and in which year?"
        )
    if "relocation" in topics:
        questions.append(
            "Did you relocate cities/countries or change homes during any Dasha period above?"
        )

    if len(questions) < 3:
        defaults = [
            "Which 1–2 years had your biggest turning points (career, study, or family)?",
            (
                "Would people close to you describe your first impression as "
                "reserved/analytical or bold/expressive?"
            ),
            (
                "Roughly how uncertain is your recorded birth time "
                "(e.g., ±10 mins, ±30 mins, or ±1 hour)?"
            ),
        ]
        for q in defaults:
            if q not in questions and len(questions) < 3:
                questions.append(q)

    shift = _pick_candidate_shift(
        chart,
        uncertainty_minutes=uncertainty_minutes,
        already_tried_shifts=tried_shifts,
        prefer_lagna_change=is_negative,
    )
    mode_label = (
        "since the summary didn't match your past events"
        if is_negative
        else "since parts of the summary were only half right"
        if is_partial
        else "based on your feedback"
    )

    topic_note = ""
    if topics:
        topic_note = (
            "\n\nBefore shifting, note that in your current chart:\n"
            + vedic_analysis.analyze_topic_from_chart(chart, topics[0])
        )

    return RectificationDecision(
        assistant_reply=(
            f"Thanks for sharing that—{mode_label}, I tested a {shift:+d} minute adjustment "
            f"(total offset {total_shift_minutes + shift:+d} min) to move toward the next "
            f"Lagna/Navamsa boundary and updated your Kundali & summary.{topic_note}\n\n"
            f"To narrow down the exact birth time, please answer any of these:\n"
            + "\n".join(f"{idx}. {q}" for idx, q in enumerate(questions, start=1))
        ),
        proposed_time_shift_minutes=shift,
        follow_up_questions=questions,
        ready_to_confirm=False,
        used_gemini=False,
    )


async def analyze_rectification_turn(
    profile_name: str,
    chart: KundaliChartData,
    summary: KundaliSummary,
    uncertainty_minutes: int,
    total_shift_minutes: int,
    history: Sequence[dict],
    user_message: str,
    tried_shifts: Sequence[int],
) -> RectificationDecision:
    """Analyze user chat feedback, ask verification questions, and propose birth-time shifts."""
    settings = get_settings()
    if settings.gemini_api_key:
        prompt = (
            "You are an expert Vedic astrologer doing interactive Birth Time Rectification.\n"
            f"Native: {profile_name}\n"
            f"Recorded time uncertainty window: ±{uncertainty_minutes} minutes "
            f"(already shifted by {total_shift_minutes:+d} minutes).\n"
            f"Current Kundali:\n{json.dumps(_chart_context_dict(chart), indent=2)}\n\n"
            f"Current Summary:\n{summary.model_dump_json(indent=2)}\n\n"
            f"Recent conversation:\n{json.dumps(list(history[-8:]), indent=2)}\n\n"
            f"User's latest message: {user_message}\n\n"
            "Instructions:\n"
            "0. Style: Always write in warm, clear, easy-to-understand everyday English. Lead with "
            "the practical real-life answer first ('In Simple Words: ...') before briefly citing "
            "the supporting houses/planets, and never dump raw degree/Navamsa telemetry without "
            "explaining what it means.\n"
            "1. If the user asks about a specific topic—profession (10th house), marriage (7th & "
            "D9: explicitly specify Love vs Arranged vs Semi-Arranged indicators from 5th/7th/9th/"
            "11th/Venus/Rahu/Jupiter links AND likely marriage year windows), education (4th/5th/"
            "9th & Mercury/Jupiter: explicitly specify likely academic stream/fields like "
            "Engineering/IT, Medical, Commerce/Finance, Law/Management, or Arts/Design plus study "
            "years), finance, relocation, or siblings—OR asks about a specific year, answer "
            "directly from the CURRENT Kundali's houses, lords (D1 & D9), aspects, and "
            "vimshottari_dashas_and_antardashas. Keep proposed_time_shift_minutes = 0 unless they "
            "say it doesn't match or ask to shift.\n"
            "2. If the user says the summary/events are wrong or half right, acknowledge what "
            "didn't fit, ask 2-3 sharp factual past-event questions, and if nearby transitions or "
            "clues warrant testing a different Lagna/Navamsa, set proposed_time_shift_minutes "
            "(integer, e.g. -20 or +15). If you need answers first, set it to 0.\n"
            "3. If the user explicitly requests a shift, honor proposed_time_shift_minutes.\n"
            "4. If the user confirms they are satisfied and the chart matches, set "
            "ready_to_confirm = true and proposed_time_shift_minutes = 0.\n"
            "5. Format assistant_reply in clean plain readable text with line breaks and '•' "
            "bullets—do NOT use '**' or '#' markdown syntax."
        )
        try:
            raw = await asyncio.to_thread(_call_gemini_json, prompt, _GeminiRectificationPayload)
            if raw:
                parsed = _GeminiRectificationPayload.model_validate_json(raw)
                return RectificationDecision(
                    assistant_reply=parsed.assistant_reply,
                    proposed_time_shift_minutes=parsed.proposed_time_shift_minutes,
                    follow_up_questions=parsed.follow_up_questions,
                    ready_to_confirm=parsed.ready_to_confirm,
                    used_gemini=True,
                )
        except Exception:
            pass

    return _builtin_rectification_turn(
        chart=chart,
        uncertainty_minutes=uncertainty_minutes,
        total_shift_minutes=total_shift_minutes,
        user_message=user_message,
        tried_shifts=tried_shifts,
        profile_name=profile_name,
    )
