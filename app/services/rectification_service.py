import asyncio
import json
import logging
import re
import time
from dataclasses import dataclass
from datetime import date
from typing import Dict, List, Optional, Sequence

from google import genai
from google.genai import types
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.schemas.kundali import (
    KundaliChartData,
    KundaliSummary,
    PastEventFeedbackItem,
    RealMilestoneItem,
)
from app.services import kundali_service, vedic_analysis

logger = logging.getLogger(__name__)

_MAX_AUTO_SHIFT_MINUTES = 60
_PROGRESSIVE_OFFSET_TIERS: tuple[tuple[int, int, tuple[int, ...]], ...] = (
    # Progressive search radius from recorded birth time: 10–15m -> 30m -> 45m -> max 60m.
    (1, 15, (15, 10)),
    (16, 30, (30,)),
    (31, 45, (45,)),
    (46, 60, (60,)),
)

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
    feedback_notes: Optional[Sequence[str]] = None,
    fallback_reason: Optional[str] = None,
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

    testable_events = vedic_analysis.build_past_testable_events(
        chart, today=today, feedback_notes=feedback_notes
    )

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
        fallback_reason=fallback_reason,
    )


_FALLBACK_GEMINI_MODELS: tuple[str, ...] = (
    "gemini-3.1-flash-lite",
    "gemini-3.5-flash",
)


def _format_gemini_fallback_reason(exc: Exception) -> str:
    """Summarize Gemini API failure safely without exposing credentials."""
    err_name = type(exc).__name__
    msg = re.sub(r"AIza[0-9A-Za-z_-]+", "[redacted]", str(exc))
    if "ServerError" in err_name or "503" in msg or "500" in msg or "UNAVAILABLE" in msg:
        return (
            "Google Gemini server is temporarily overloaded/unavailable (5xx ServerError); "
            "showing Built-in Engine — click Refresh in a moment to retry."
        )
    if "429" in msg or "RESOURCE_EXHAUSTED" in msg or "quota" in msg.lower():
        return (
            "Gemini API quota or rate limit exceeded (429); showing Built-in Engine."
        )
    if "API_KEY_INVALID" in msg or "403" in msg or "PERMISSION_DENIED" in msg:
        return (
            "Gemini API key was rejected — check GEMINI_API_KEY in .env and restart server; "
            "showing Built-in Engine."
        )
    short_detail = msg.splitlines()[0][:100] if msg else err_name
    return f"Gemini unavailable ({err_name}: {short_detail}); showing Built-in Engine."


def _call_gemini_json(prompt: str, schema_model: type[BaseModel]) -> Optional[str]:
    settings = get_settings()
    if not settings.gemini_api_key:
        return None
    client = genai.Client(api_key=settings.gemini_api_key)

    models_to_try: List[str] = [settings.gemini_model]
    for fallback_model in _FALLBACK_GEMINI_MODELS:
        if fallback_model not in models_to_try:
            models_to_try.append(fallback_model)

    last_exc: Optional[Exception] = None
    for idx, model_name in enumerate(models_to_try):
        attempts = 2 if idx == 0 else 1
        for attempt in range(attempts):
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=schema_model,
                        temperature=0.2,
                    ),
                )
                return response.text
            except Exception as exc:
                last_exc = exc
                err_name = type(exc).__name__
                err_text = str(exc)
                # Do not retry fallback models when the API key itself is invalid.
                if "API_KEY_INVALID" in err_text or "403" in err_text:
                    raise
                if attempt == 0 and attempts > 1 and (
                    "ServerError" in err_name or "503" in err_text or "500" in err_text
                ):
                    logger.warning(
                        "Gemini %s transient error (%s), retrying once...",
                        model_name,
                        err_name,
                    )
                    time.sleep(1.0)
                    continue
                if idx < len(models_to_try) - 1:
                    logger.warning(
                        "Gemini %s failed (%s); switching to fallback %s.",
                        model_name,
                        err_name,
                        models_to_try[idx + 1],
                    )
                else:
                    logger.warning(
                        "Gemini %s failed (%s); all configured models exhausted.",
                        model_name,
                        err_name,
                    )
                break

    if last_exc is not None:
        raise last_exc
    return None


async def generate_kundali_summary(
    profile_name: str,
    chart: KundaliChartData,
    feedback_notes: Optional[Sequence[str]] = None,
) -> KundaliSummary:
    """Generate a Kundali summary using Gemini if configured, else deterministic fallback."""
    settings = get_settings()
    today = date.today()
    if settings.gemini_api_key:
        period_anchors = vedic_analysis.build_gemini_period_anchors(
            chart, today=today, feedback_notes=feedback_notes
        )
        feedback_block = ""
        if feedback_notes:
            feedback_block = (
                "\nVerified user feedback from previous chart iteration:\n"
                + "\n".join(f"- {note}" for note in feedback_notes)
                + "\nUse this context when explaining how the recalculated chart aligns.\n"
            )
        prompt = (
            "You are an expert Vedic (Jyotish) astrologer helping a user verify their Kundali.\n"
            f"Native name: {profile_name}\n"
            f"Current date: {today.isoformat()} (current year: {today.year})\n"
            f"Calculated Kundali JSON:\n{json.dumps(_chart_context_dict(chart), indent=2)}\n\n"
            "Pre-computed Verifiable Period Anchors (D1 houses/lords + D9 + Nakshatra + Gochar):\n"
            f"{json.dumps(period_anchors, indent=2)}\n"
            f"{feedback_block}\n"
            "Write a clear, grounded summary in simple, everyday English so the user can "
            "verify whether this exact birth time matches their real life:\n"
            "- headline: short title with Lagna and Moon Rashi\n"
            "- core_personality: 2-3 concise sentences based on Lagna, Moon, Sun, and D9 Lagna\n"
            "- strengths_and_themes: 3-4 specific points referencing exact houses and planets\n"
            "- testable_past_events: MUST output one item for EACH entry in "
            "Pre-computed Verifiable Period Anchors above (preserving exact order, including the "
            "latest/active period up to "
            f"{today.year} — never drop recent 2023–{today.year} periods!). "
            "Format each strictly as '<exact_window_header>: <concrete testable event>'.\n"
            "  CRITICAL ANTI-GENERIC RULES for testable_past_events:\n"
            "  • DO NOT write horoscope/Barnum filler that applies to everyone at that age! "
            "BANNED phrases: 'learning discipline', 'structured study habits', 'higher education', "
            "'mentorship', 'knowledge base', 'creative hobbies', 'artistic outlets', 'expanded "
            "social circles', 'emotional awareness', 'personal reflections', 'career planning', "
            "'important communication projects'.\n"
            "  • Instead, translate the EXACT house lordships, placements, conjunctions, Nakshatra "
            "lord, D9 house, and gochar_double_transit_houses listed in each anchor into sharp, "
            "falsifiable YES/NO real-world events (example style: 'Between ages 22–25, strong "
            "momentum toward a job switch/technical role alongside serious relationship or "
            "marriage talks rather than starting a new bachelor degree' or 'Age 15–17 brought a "
            "change of school/city for coaching or parent-related travel').\n"
            "  • Use ZERO Sanskrit/technical jargon inside the description (never write 'House 9', "
            "'D9', 'Rashi', 'Nakshatra', 'retrograde', or 'exalted' inside testable_past_events).\n"
            "- rectification_note: mention how close the Lagna/Navamsa degree is to a boundary."
        )
        fallback_reason: Optional[str] = None
        try:
            raw = await asyncio.to_thread(_call_gemini_json, prompt, _GeminiSummaryPayload)
            if raw:
                parsed = _GeminiSummaryPayload.model_validate_json(raw)
                return KundaliSummary(
                    headline=parsed.headline,
                    core_personality=parsed.core_personality,
                    strengths_and_themes=parsed.strengths_and_themes,
                    testable_past_events=_sanitize_past_events(
                        parsed.testable_past_events, chart, today=today
                    ),
                    rectification_note=parsed.rectification_note,
                    generated_by="gemini",
                )
            fallback_reason = (
                "Gemini returned an empty response; showing Built-in Engine summary."
            )
        except Exception as exc:
            logger.warning("Gemini summary generation failed (%s): %s", type(exc).__name__, exc)
            fallback_reason = _format_gemini_fallback_reason(exc)

        return _build_builtin_summary(
            profile_name,
            chart,
            today=today,
            feedback_notes=feedback_notes,
            fallback_reason=fallback_reason,
        )

    return _build_builtin_summary(
        profile_name, chart, today=today, feedback_notes=feedback_notes
    )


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


def _side_visited(
    visited: set[int],
    min_abs: int,
    max_abs: int,
    sign: int,
) -> bool:
    if sign < 0:
        return any(-max_abs <= off <= -min_abs for off in visited)
    return any(min_abs <= off <= max_abs for off in visited)


def _progressive_candidate_shifts(
    chart: KundaliChartData,
    total_shift_minutes: int,
    already_tried_shifts: Sequence[int],
    prefer_lagna_change: bool = False,
) -> List[int]:
    """Return unvisited relative shifts from the earliest progressive offset tier (<= 60m)."""
    visited = _visited_cumulative_offsets(already_tried_shifts)
    visited.add(total_shift_minutes)

    last_step = already_tried_shifts[-1] if already_tried_shifts else 0
    if total_shift_minutes != 0:
        first_sign = 1 if total_shift_minutes > 0 else -1
    else:
        first_sign = 1 if last_step < 0 else -1

    for min_abs, max_abs, magnitudes in _PROGRESSIVE_OFFSET_TIERS:
        tier_candidates: List[int] = []
        lagna_first: List[int] = []
        other_transitions: List[int] = []

        for t in sorted(chart.nearby_transitions, key=lambda item: abs(item.shift_minutes)):
            if t.shift_minutes == 0:
                continue
            changes_d1 = t.rashi_name != chart.lagna.rashi_name
            changes_d9 = t.navamsa_rashi_name != chart.lagna.navamsa_rashi_name
            if not changes_d1 and not changes_d9:
                continue
            target = total_shift_minutes + t.shift_minutes
            if target == 0 or not (min_abs <= abs(target) <= max_abs) or target in visited:
                continue
            sign = 1 if target > 0 else -1
            if _side_visited(visited, min_abs, max_abs, sign):
                continue
            if prefer_lagna_change and changes_d1:
                if t.shift_minutes not in lagna_first:
                    lagna_first.append(t.shift_minutes)
            elif t.shift_minutes not in other_transitions:
                other_transitions.append(t.shift_minutes)

        tier_candidates.extend(lagna_first)
        tier_candidates.extend(other_transitions)

        for sign in (first_sign, -first_sign):
            if _side_visited(visited, min_abs, max_abs, sign):
                continue
            for mag in magnitudes:
                target = sign * mag
                rel = target - total_shift_minutes
                if rel != 0 and target not in visited and rel not in tier_candidates:
                    tier_candidates.append(rel)

        if tier_candidates:
            return tier_candidates

    # If all progressive tiers within ±60m are visited, probe remaining 5-min slots inside ±60m.
    fallback_candidates: List[int] = []
    for mag in range(5, _MAX_AUTO_SHIFT_MINUTES + 1, 5):
        for sign in (first_sign, -first_sign):
            target = sign * mag
            rel = target - total_shift_minutes
            if rel != 0 and target not in visited and rel not in fallback_candidates:
                fallback_candidates.append(rel)
    fallback_candidates.sort(key=lambda s: abs(s))
    return fallback_candidates


def _clamp_auto_shift(
    proposed_shift: int,
    chart: KundaliChartData,
    total_shift_minutes: int,
    already_tried_shifts: Sequence[int],
) -> int:
    """Keep automatic LLM shifts progressive (10–15m -> 30m -> max 60m cumulative)."""
    if proposed_shift == 0:
        return 0
    candidates = _progressive_candidate_shifts(chart, total_shift_minutes, already_tried_shifts)
    if not candidates:
        return 0

    tier_radius = min(
        _MAX_AUTO_SHIFT_MINUTES,
        max(abs(total_shift_minutes + cand) for cand in candidates),
    )
    visited = _visited_cumulative_offsets(already_tried_shifts)
    proposed_target = total_shift_minutes + proposed_shift
    if (
        proposed_target != 0
        and abs(proposed_target) <= tier_radius
        and proposed_target not in visited
    ):
        return proposed_shift

    same_sign = [c for c in candidates if (c > 0) == (proposed_shift > 0)]
    return same_sign[0] if same_sign else candidates[0]


def _pick_candidate_shift_and_chart(
    chart: KundaliChartData,
    uncertainty_minutes: int,
    total_shift_minutes: int,
    already_tried_shifts: Sequence[int],
    prefer_lagna_change: bool,
    topics: Sequence[str] = (),
    years: Sequence[int] = (),
) -> tuple[int, Optional[KundaliChartData]]:
    del uncertainty_minutes  # Auto-rectification progresses 10–15m -> 30m -> max 60m.
    ordered_shifts = _progressive_candidate_shifts(
        chart,
        total_shift_minutes=total_shift_minutes,
        already_tried_shifts=already_tried_shifts,
        prefer_lagna_change=prefer_lagna_change,
    )

    if not ordered_shifts:
        return 0, None

    if topics and years:
        target_topic = topics[0]
        target_year = years[0]
        best_shift = ordered_shifts[0]
        best_chart: Optional[KundaliChartData] = None
        best_score = -1
        for cand_shift in ordered_shifts[:10]:
            cand_chart = _build_shifted_chart(chart, cand_shift)
            score = _score_chart_for_event(cand_chart, target_topic, target_year)
            if score > best_score:
                best_score = score
                best_shift = cand_shift
                best_chart = cand_chart
        return best_shift, best_chart

    chosen = ordered_shifts[0]
    return chosen, _build_shifted_chart(chart, chosen)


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
        "not showing",
        "didn't show",
        "did not show",
        "doesn't show",
        "already done",
        "already married",
        "already happened",
        "got married",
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
                        user_message=user_message,
                    )
                )
        elif not years:
            planet_or_house = vedic_analysis.analyze_planet_or_house(chart, user_message)
            if planet_or_house:
                sections.append(planet_or_house)
            else:
                sections.append(
                    vedic_analysis.answer_any_kundali_question(
                        chart, user_message, profile_name=profile_name
                    )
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

    shift, new_chart = _pick_candidate_shift_and_chart(
        chart,
        uncertainty_minutes=uncertainty_minutes,
        total_shift_minutes=total_shift_minutes,
        already_tried_shifts=tried_shifts,
        prefer_lagna_change=is_negative,
        topics=topics,
        years=years,
    )
    mode_label = (
        "since the summary didn't match your past events"
        if is_negative
        else "since parts of the summary were only half right"
        if is_partial
        else "based on your feedback"
    )

    direction_label = "earlier" if shift < 0 else "later"
    topic_note = ""
    if topics and new_chart is not None:
        topic_note = (
            f"\n\nUpdated {topics[0].title()} View ({new_chart.lagna.rashi_name} Lagna, "
            f"D9 {new_chart.lagna.navamsa_rashi_name}):\n"
            + vedic_analysis.analyze_topic_from_chart(
                new_chart,
                topics[0],
                include_timing_windows=True,
                profile_name=profile_name,
            )
        )

    return RectificationDecision(
        assistant_reply=(
            f"Thanks for sharing that—{mode_label}, I adjusted the birth time {abs(shift)} minutes "
            f"{direction_label} ({shift:+d} min; total offset {total_shift_minutes + shift:+d} "
            f"min) to {new_chart.calculated_time.strftime('%H:%M') if new_chart else 'updated'} "
            f"({new_chart.lagna.rashi_name if new_chart else ''} Lagna, "
            f"D9 {new_chart.lagna.navamsa_rashi_name if new_chart else ''}) and updated your "
            f"Kundali & summary.{topic_note}\n\n"
            f"To narrow down the exact birth time, please verify:\n"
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
            "0. Style: Always write in warm, clear, easy-to-understand everyday English. Answer "
            "the user's EXACT question directly in your very first sentence (e.g. if they ask "
            "'which year is best for job switching?', lead immediately with the exact upcoming "
            "years and why—never dump a generic category overview). Never dump raw "
            "degree/Navamsa telemetry without explaining what it means.\n"
            "1. Handle ANY question the user asks—not just preset categories (job switching, "
            "promotion, business vs job, marriage timing & type, love, kids, abroad/visa, "
            "health, delays, good/bad phases, remedies, or any calendar year). Ground every "
            "answer in the CURRENT Kundali's houses, lords (D1 & D9), aspects, and "
            "vimshottari_dashas_and_antardashas. Keep proposed_time_shift_minutes = 0 unless they "
            "say it doesn't match or ask to shift.\n"
            "2. If the user says the summary/events are wrong or half right, acknowledge what "
            "didn't fit, ask 2-3 sharp factual past-event questions, and when shifting time, "
            "ALWAYS start small: propose ±10 to ±15 minutes first, then ±30 minutes if earlier "
            "attempts failed, and NEVER exceed ±60 minutes total offset from the original recorded "
            "birth time. If you need answers first, set proposed_time_shift_minutes = 0.\n"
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
                shift = parsed.proposed_time_shift_minutes
                if shift != 0 and _parse_explicit_shift(user_message) is None:
                    shift = _clamp_auto_shift(
                        shift,
                        chart=chart,
                        total_shift_minutes=total_shift_minutes,
                        already_tried_shifts=tried_shifts,
                    )
                return RectificationDecision(
                    assistant_reply=parsed.assistant_reply,
                    proposed_time_shift_minutes=shift,
                    follow_up_questions=parsed.follow_up_questions,
                    ready_to_confirm=parsed.ready_to_confirm,
                    used_gemini=True,
                )
        except Exception as exc:
            logger.warning("Gemini chat turn failed (%s): %s", type(exc).__name__, exc)

    return _builtin_rectification_turn(
        chart=chart,
        uncertainty_minutes=uncertainty_minutes,
        total_shift_minutes=total_shift_minutes,
        user_message=user_message,
        tried_shifts=tried_shifts,
        profile_name=profile_name,
    )


def _visited_cumulative_offsets(tried_shifts: Sequence[int]) -> set[int]:
    visited = {0}
    cursor = 0
    for s in tried_shifts:
        cursor += s
        visited.add(cursor)
    return visited


def _score_chart_for_event(
    chart: KundaliChartData,
    topic: str,
    year: int,
) -> int:
    cfg = vedic_analysis._TOPIC_CONFIGS.get(topic)
    if cfg is None:
        return 0
    year_start = date(year, 1, 1)
    year_end = date(year, 12, 31)
    best = 0
    for m in chart.mahadashas:
        if m.start_date <= year_end and m.end_date >= year_start:
            m_score = vedic_analysis._score_lord_for_topic(chart, m.lord, cfg)
            m_pos = vedic_analysis._find_planet(chart, m.lord)
            m_d9_h = vedic_analysis._planet_d9_house(chart, m_pos)
            for a in m.antardashas:
                if a.start_date <= year_end and a.end_date >= year_start:
                    a_score = vedic_analysis._score_lord_for_topic(chart, a.lord, cfg)
                    a_pos = vedic_analysis._find_planet(chart, a.lord)
                    a_d9_h = vedic_analysis._planet_d9_house(chart, a_pos)
                    d9_bonus = 0
                    if a_d9_h == cfg.primary_house or m_d9_h == cfg.primary_house:
                        d9_bonus += 2
                    elif a_d9_h in cfg.secondary_houses or a_d9_h == 1:
                        d9_bonus += 1
                    best = max(best, m_score + a_score + d9_bonus)
    windows = vedic_analysis.find_topic_timing_windows(
        chart, topic, max_windows=5, lookback_years=6
    )
    if any(str(year) in w for w in windows):
        best += 3
    return best


def _build_shifted_chart(chart: KundaliChartData, shift_minutes: int) -> KundaliChartData:
    new_date, new_time = kundali_service.apply_time_shift(
        chart.calculated_date,
        chart.calculated_time,
        shift_minutes,
    )
    return kundali_service.calculate_kundali(
        birth_date=new_date,
        birth_time=new_time,
        place_name=chart.place_name,
        latitude=chart.latitude,
        longitude=chart.longitude,
        timezone_offset=chart.timezone_offset,
        ayanamsa=chart.ayanamsa,
    )


def _extract_period_years(period_text: str) -> List[int]:
    years = vedic_analysis.extract_years(period_text)
    if len(years) >= 2:
        start_y, end_y = min(years[0], years[1]), max(years[0], years[1])
        return [start_y, (start_y + end_y) // 2, end_y]
    return years


def _score_chart_against_feedback(
    cand_chart: KundaliChartData,
    base_chart: KundaliChartData,
    events: Sequence[PastEventFeedbackItem],
) -> int:
    """Score how well a candidate shifted chart fits verified correct & corrected events."""
    score = 0
    lagna_changed = cand_chart.lagna.rashi_name != base_chart.lagna.rashi_name
    d9_changed = cand_chart.lagna.navamsa_rashi_name != base_chart.lagna.navamsa_rashi_name
    has_confirmed = any(ev.status == "correct" for ev in events)

    for ev in events:
        years = _extract_period_years(f"{ev.period} {ev.user_note or ''}")
        note_topics = vedic_analysis.detect_topics(ev.user_note or "")
        pred_topics = vedic_analysis.detect_topics(ev.predicted_text)

        if ev.status == "correct":
            target_topics = note_topics or pred_topics
            if years and target_topics:
                score += _score_chart_for_event(cand_chart, target_topics[0], years[0])
            elif not lagna_changed:
                score += 2
        else:
            weight = 2 if ev.status == "incorrect" else 1
            if note_topics and years:
                score += _score_chart_for_event(cand_chart, note_topics[0], years[0]) * weight
            elif note_topics:
                cfg = vedic_analysis._TOPIC_CONFIGS.get(note_topics[0])
                if cfg:
                    h_info = vedic_analysis._find_house(cand_chart.houses, cfg.primary_house)
                    score += (2 + len(h_info.planets)) * weight
            if d9_changed and not lagna_changed:
                score += (2 if has_confirmed else 1) * weight
            elif lagna_changed and not has_confirmed:
                score += 2 * weight
            elif d9_changed:
                score += 1 * weight

    return score


async def analyze_past_events_feedback(
    profile_name: str,
    chart: KundaliChartData,
    uncertainty_minutes: int,
    total_shift_minutes: int,
    tried_shifts: Sequence[int],
    events: Sequence[PastEventFeedbackItem],
) -> RectificationDecision:
    """Evaluate per-event user ratings & notes and pick the best rectified birth time."""
    needs_change = [ev for ev in events if ev.status in ("incorrect", "partial")]
    if not needs_change:
        return RectificationDecision(
            assistant_reply=(
                f"Wonderful — every verified past event aligns with {profile_name}'s current "
                f"chart ({chart.lagna.rashi_name} Lagna, D9 {chart.lagna.navamsa_rashi_name} at "
                f"{chart.calculated_time.strftime('%H:%M')}). Click 'Confirm & Save Time' "
                "whenever you're ready to lock this in."
            ),
            proposed_time_shift_minutes=0,
            follow_up_questions=[],
            ready_to_confirm=True,
            used_gemini=False,
        )

    del uncertainty_minutes  # Auto-rectification progresses 10–15m -> 30m -> max 60m.
    candidates = _progressive_candidate_shifts(
        chart,
        total_shift_minutes=total_shift_minutes,
        already_tried_shifts=tried_shifts,
        prefer_lagna_change=False,
    )
    if not candidates:
        candidates = [-15 if total_shift_minutes >= 0 else 15]

    best_shift = candidates[0]
    best_chart = _build_shifted_chart(chart, best_shift)
    best_score = _score_chart_against_feedback(best_chart, chart, events)

    for cand_shift in candidates[1:12]:
        cand_chart = _build_shifted_chart(chart, cand_shift)
        sc = _score_chart_against_feedback(cand_chart, chart, events)
        if sc > best_score or (sc == best_score and abs(cand_shift) < abs(best_shift)):
            best_score = sc
            best_shift = cand_shift
            best_chart = cand_chart

    direction = "earlier" if best_shift < 0 else "later"
    kept_count = sum(1 for ev in events if ev.status == "correct")
    note_hints = [
        f"{ev.period}: {ev.user_note.strip()}"
        for ev in needs_change
        if ev.user_note and ev.user_note.strip()
    ]
    hint_summary = (
        " Taking into account your notes (" + "; ".join(note_hints[:3]) + "),"
        if note_hints
        else ""
    )

    reply = (
        f"Based on your past-event feedback ({kept_count} matched, {len(needs_change)} "
        f"adjusted),{hint_summary} I shifted the birth time {abs(best_shift)} minutes "
        f"{direction} ({best_shift:+d} min; total offset {total_shift_minutes + best_shift:+d} "
        f"min) to {best_chart.calculated_time.strftime('%H:%M')} "
        f"({best_chart.lagna.rashi_name} Lagna, D9 {best_chart.lagna.navamsa_rashi_name}) "
        f"and regenerated the Past Events to Verify.\n\n"
        "Please check the updated Past Events cards—let me know which ones match now!"
    )

    settings = get_settings()
    if settings.gemini_api_key:
        feedback_lines = [
            f"- {ev.period} [{ev.status.upper()}]: {ev.predicted_text}"
            + (f" | User actual life note: {ev.user_note}" if ev.user_note else "")
            for ev in events
        ]
        prompt = (
            "You are an expert Vedic astrologer explaining a birth-time rectification update.\n"
            f"Native: {profile_name}\n"
            f"Previous Lagna: {chart.lagna.rashi_name} "
            f"({chart.calculated_time.strftime('%H:%M')})\n"
            f"New Rectified Lagna: {best_chart.lagna.rashi_name}, D9 "
            f"{best_chart.lagna.navamsa_rashi_name} "
            f"({best_chart.calculated_time.strftime('%H:%M')}, shift {best_shift:+d} min)\n"
            "User's per-event verification:\n"
            + "\n".join(feedback_lines)
            + "\n\nNew Kundali context:\n"
            + json.dumps(_chart_context_dict(best_chart), indent=2)
            + "\n\nExplain clearly in plain everyday English (no '**' or '#' markdown) why "
            f"shifting {best_shift:+d} min fits their corrections better, and invite them to "
            "verify the regenerated Past Events. Keep proposed_time_shift_minutes = "
            f"{best_shift}."
        )
        try:
            raw = await asyncio.to_thread(_call_gemini_json, prompt, _GeminiRectificationPayload)
            if raw:
                parsed = _GeminiRectificationPayload.model_validate_json(raw)
                return RectificationDecision(
                    assistant_reply=parsed.assistant_reply,
                    proposed_time_shift_minutes=best_shift,
                    follow_up_questions=parsed.follow_up_questions or [
                        "Yes, the new past events match now",
                        "Still partially off — test another time",
                    ],
                    ready_to_confirm=False,
                    used_gemini=True,
                )
        except Exception as exc:
            logger.warning("Gemini verify-events failed (%s): %s", type(exc).__name__, exc)

    return RectificationDecision(
        assistant_reply=reply,
        proposed_time_shift_minutes=best_shift,
        follow_up_questions=[
            "Yes, the new past events match now",
            "Still partially off — test another time",
        ],
        ready_to_confirm=False,
        used_gemini=False,
    )


def _parse_milestone_date(raw: str) -> date:
    """Parse 'YYYY', 'YYYY-MM', or 'YYYY-MM-DD' cleanly into a representative date."""
    cleaned = raw.strip()
    full_match = re.search(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", cleaned)
    if full_match:
        yr, mo, dy = int(full_match.group(1)), int(full_match.group(2)), int(full_match.group(3))
        return date(yr, max(1, min(12, mo)), max(1, min(28, dy)))
    ym_match = re.search(r"\b(\d{4})-(\d{1,2})\b", cleaned)
    if ym_match:
        return date(int(ym_match.group(1)), max(1, min(12, int(ym_match.group(2)))), 15)
    yr_match = re.search(r"\b((?:19|20|21)\d{2})\b", cleaned)
    if yr_match:
        return date(int(yr_match.group(1)), 7, 1)
    return date.today()


def _score_milestone_on_chart(
    cand_chart: KundaliChartData,
    target_date: date,
    topic: str,
) -> tuple[int, str]:
    """Score Dasha+Pratyantardasha+D9+Gochar Double Transit support for one real milestone."""
    resolved_topic = topic if topic != "general" else "profession"
    cfg = vedic_analysis._TOPIC_CONFIGS.get(resolved_topic)
    stack = vedic_analysis.find_dasha_stack(cand_chart, target_date)
    gochar = vedic_analysis.compute_gochar_activations(cand_chart, target_date)
    dt_houses = gochar.double_transit
    jup_active = gochar.jupiter_active
    sat_active = gochar.saturn_active

    score = 0
    reasons: List[str] = []
    if stack is not None:
        maha, antar, praty = stack
        if cfg is not None:
            m_s = vedic_analysis._score_lord_for_topic(cand_chart, maha.lord, cfg)
            a_s = vedic_analysis._score_lord_for_topic(cand_chart, antar.lord, cfg)
            p_s = vedic_analysis._score_lord_for_topic(cand_chart, praty, cfg)
            score += m_s + a_s + p_s
            for lord in (maha.lord, antar.lord, praty):
                pos = vedic_analysis._find_planet(cand_chart, lord)
                d9_h = vedic_analysis._planet_d9_house(cand_chart, pos)
                if d9_h == cfg.primary_house:
                    score += 2
                elif d9_h in cfg.secondary_houses or d9_h == 1:
                    score += 1
        reasons.append(f"Dasha: {maha.lord}/{antar.lord}/{praty}")
    else:
        reasons.append("Dasha window outside natal range")

    if cfg is not None:
        if cfg.primary_house in dt_houses:
            score += 4
            reasons.append(
                f"Jupiter+Saturn Double Transit activated your {cfg.label.lower()} house"
            )
        elif any(h in dt_houses for h in cfg.secondary_houses):
            score += 2
            reasons.append(f"Double Transit activated supporting {cfg.label.lower()} houses")
        elif cfg.primary_house in jup_active or cfg.primary_house in sat_active:
            score += 1
            reasons.append(
                f"Jupiter (H{gochar.jupiter_house}) / Saturn (H{gochar.saturn_house}) transit"
            )

    summary_line = " · ".join(reasons) if reasons else f"Gochar H{gochar.jupiter_house}"
    return score, summary_line


def analyze_real_milestones(
    profile_name: str,
    chart: KundaliChartData,
    total_shift_minutes: int,
    tried_shifts: Sequence[int],
    milestones: Sequence[RealMilestoneItem],
) -> tuple[RectificationDecision, List[str]]:
    """Anchor rectification & Past Events against concrete real-life dated milestones."""
    progressive = _progressive_candidate_shifts(
        chart,
        total_shift_minutes=total_shift_minutes,
        already_tried_shifts=tried_shifts,
        prefer_lagna_change=False,
    )
    cand_shifts = [0, *progressive[:8]]

    parsed_milestones: List[tuple[RealMilestoneItem, date, str]] = []
    feedback_notes: List[str] = []
    for item in milestones:
        m_date = _parse_milestone_date(item.year_or_date)
        inferred = vedic_analysis.detect_topics(item.note or "")
        effective_topic = (
            item.topic
            if item.topic != "general"
            else (inferred[0] if inferred else "general")
        )
        parsed_milestones.append((item, m_date, effective_topic))
        label_text = item.note.strip() or f"{effective_topic.title()} milestone"
        feedback_notes.append(f"{item.year_or_date}: Incorrect — Note: {label_text}")

    best_shift = 0
    best_chart = chart
    best_score = -1
    best_details: List[str] = []

    for cand_shift in cand_shifts:
        cand_chart = chart if cand_shift == 0 else _build_shifted_chart(chart, cand_shift)
        total_cand = 0
        details: List[str] = []
        for item, m_date, eff_topic in parsed_milestones:
            sc, explain = _score_milestone_on_chart(cand_chart, m_date, eff_topic)
            total_cand += sc
            label = item.note.strip() or eff_topic.title()
            details.append(f"• {item.year_or_date} ({label}): {explain}")

        # Keep 0 min (verified current chart) unless an adjacent shift scores strictly higher.
        if total_cand > best_score:
            best_score = total_cand
            best_chart = cand_chart
            best_shift = cand_shift
            best_details = details

    if best_shift != 0:
        direction = "earlier" if best_shift < 0 else "later"
        header = (
            f"Matched your real milestones for {profile_name} with a gentle "
            f"{abs(best_shift)} min {direction} shift ({best_shift:+d} min; total offset "
            f"{total_shift_minutes + best_shift:+d} min) to "
            f"{best_chart.calculated_time.strftime('%H:%M')} "
            f"({best_chart.lagna.rashi_name} Lagna, D9 {best_chart.lagna.navamsa_rashi_name}):"
        )
    else:
        header = (
            f"Matched your real milestones directly on {profile_name}'s current chart "
            f"({best_chart.calculated_time.strftime('%H:%M')}, {best_chart.lagna.rashi_name} "
            f"Lagna, D9 {best_chart.lagna.navamsa_rashi_name}) and anchored Past Events to them:"
        )

    reply = (
        header
        + "\n\n"
        + "\n".join(best_details)
        + "\n\nPast Events to Verify have been updated around these real dates."
    )
    decision = RectificationDecision(
        assistant_reply=reply,
        proposed_time_shift_minutes=best_shift,
        follow_up_questions=[
            "Yes, this chart & milestone alignment matches my life",
            "Ask about marriage or career in my updated chart",
        ],
        ready_to_confirm=False,
        used_gemini=False,
    )
    return decision, feedback_notes
