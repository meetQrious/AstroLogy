import re
from datetime import date, time

from app.schemas.kundali import PastEventFeedbackItem
from app.services import kundali_service, rectification_service, vedic_analysis


def _extract_years(items: list[str]) -> list[int]:
    years: list[int] = []
    for item in items:
        years.extend(int(y) for y in re.findall(r"\b(?:19|20|21)\d{2}\b", item))
    return years


def test_past_events_are_age_aware_and_bounded_to_current_year() -> None:
    chart = kundali_service.calculate_kundali(
        birth_date=date(2001, 7, 8),
        birth_time=time(23, 50),
        place_name="Jamnagar, Gujarat, India",
        latitude=22.4707,
        longitude=70.0577,
        timezone_offset=5.5,
        ayanamsa="LAHIRI",
    )
    today = date(2026, 12, 17)
    summary = rectification_service._build_builtin_summary("Khushali", chart, today=today)

    assert 3 <= len(summary.testable_past_events) <= 4
    all_years = _extract_years(summary.testable_past_events)
    assert all(2001 <= yr <= 2026 for yr in all_years)
    assert "2040" not in " ".join(summary.testable_past_events)
    # Should pick verifiable teen/adult Antardasha windows rather than infant years (2001-2006)
    assert not summary.testable_past_events[0].startswith("2001–2006")
    assert any("Active now" in item and "2026" in item for item in summary.testable_past_events)
    assert "with Ketu*" not in " ".join(summary.testable_past_events)
    joined = " ".join(summary.testable_past_events).lower()
    for bad_phrase in (
        "middle-school",
        "growth spurt",
        "board/entrance",
        "campus placements",
        "look for:",
        "house ",
        "budhaditya",
        "retrograde",
    ):
        assert bad_phrase not in joined


def test_same_rashi_different_lagna_produces_different_past_events() -> None:
    # Same birth date & place (same Makara Rashi), different birth times -> Meena vs Simha Lagna
    chart_night = kundali_service.calculate_kundali(
        birth_date=date(2001, 7, 8),
        birth_time=time(23, 50),
        place_name="Jamnagar, Gujarat, India",
        latitude=22.4707,
        longitude=70.0577,
        timezone_offset=5.5,
        ayanamsa="LAHIRI",
    )
    chart_morning = kundali_service.calculate_kundali(
        birth_date=date(2001, 7, 8),
        birth_time=time(10, 30),
        place_name="Jamnagar, Gujarat, India",
        latitude=22.4707,
        longitude=70.0577,
        timezone_offset=5.5,
        ayanamsa="LAHIRI",
    )
    assert chart_night.lagna.rashi_name != chart_morning.lagna.rashi_name

    today = date(2026, 12, 17)
    summary_night = rectification_service._build_builtin_summary(
        "Person A", chart_night, today=today
    )
    summary_morning = rectification_service._build_builtin_summary(
        "Person B", chart_morning, today=today
    )

    assert summary_night.testable_past_events != summary_morning.testable_past_events


def test_past_events_handle_young_child_with_child_stage_themes() -> None:
    chart = kundali_service.calculate_kundali(
        birth_date=date(2023, 5, 10),
        birth_time=time(10, 15),
        place_name="Ahmedabad, India",
        latitude=23.0225,
        longitude=72.5714,
        timezone_offset=5.5,
        ayanamsa="LAHIRI",
    )
    today = date(2026, 12, 17)
    summary = rectification_service._build_builtin_summary("Child", chart, today=today)

    assert len(summary.testable_past_events) >= 2
    assert any("Antardasha" in item for item in summary.testable_past_events)
    joined = " ".join(summary.testable_past_events).lower()
    assert "marriage" not in joined
    all_years = _extract_years(summary.testable_past_events)
    assert all(2023 <= yr <= 2026 for yr in all_years)


def test_sanitize_past_events_clamps_ongoing_and_drops_future() -> None:
    chart = kundali_service.calculate_kundali(
        birth_date=date(2001, 7, 8),
        birth_time=time(23, 50),
        place_name="Jamnagar, Gujarat, India",
        latitude=22.4707,
        longitude=70.0577,
        timezone_offset=5.5,
        ayanamsa="LAHIRI",
    )
    today = date(2026, 12, 17)
    sanitized = rectification_service._sanitize_past_events(
        [
            "2006–2024 (Rahu Mahadasha): Breakthroughs.",
            "2024–2040 (Jupiter Mahadasha): Higher study.",
            "2040–2059 (Saturn Mahadasha): Future career.",
        ],
        chart,
        today=today,
    )

    assert len(sanitized) == 2
    assert sanitized[0].startswith("2006–2024")
    assert sanitized[1].startswith("2024–2026")


def test_kanya_lagna_stellium_events_are_distinct_and_non_contradictory() -> None:
    # Kanya Lagna: Su/Me/Ju/Sa in H9, Mo in H8, Ma/Ke in H4, Ve in H7
    chart = kundali_service.calculate_kundali(
        birth_date=date(2001, 5, 20),
        birth_time=time(15, 32),
        place_name="Ahmedabad, India",
        latitude=23.0225,
        longitude=72.5714,
        timezone_offset=5.5,
        ayanamsa="LAHIRI",
    )
    today = date(2026, 12, 18)
    summary = rectification_service._build_builtin_summary("Native", chart, today=today)
    joined = "\n".join(summary.testable_past_events)

    assert len(summary.testable_past_events) == 4
    # Must not repeat identical "school/board exams" text across different eras
    assert joined.count("board/entrance prep") <= 1
    assert joined.count("middle-school shift") <= 1
    # Must be written in plain human English (no raw House/sign/dignity/retrograde jargon)
    assert "domestic stability" not in joined
    assert "House " not in joined
    assert "retrograde" not in joined
    assert "exalted" not in joined
    assert "Look for:" not in joined
    # 2023-2026 Venus/Mercury (age ~23, H10 lord with H7 lord Jupiter, strong Venus in H7)
    merc_line = next(line for line in summary.testable_past_events if "Venus/Mercury" in line)
    assert "career" in merc_line or "job" in merc_line
    assert "relationship" in merc_line or "marriage" in merc_line
    assert "university/higher degree" not in merc_line


def test_2004_kumbha_lagna_avoids_teen_shared_finances_and_budhaditya_spam() -> None:
    chart = kundali_service.calculate_kundali(
        birth_date=date(2004, 10, 11),
        birth_time=time(16, 45),
        place_name="Kapadwanj, Gujarat, India",
        latitude=23.02,
        longitude=73.07,
        timezone_offset=5.5,
        ayanamsa="LAHIRI",
    )
    today = date(2026, 12, 21)
    summary = rectification_service._build_builtin_summary("Meet", chart, today=today)
    joined = "\n".join(summary.testable_past_events).lower()

    assert len(summary.testable_past_events) == 4
    assert "shared finances" not in joined
    assert "opinions around elders" not in joined
    # Moon/Venus (Yogakaraka 4th & 9th lord) should mention home/study/comfort or higher study
    venus_line = next(
        line for line in summary.testable_past_events if "Moon/Venus" in line
    ).lower()
    assert "home" in venus_line or "study" in venus_line or "travel" in venus_line


async def test_progressive_rectification_starts_small_and_caps_at_one_hour() -> None:
    # Lagna at 17°01' Virgo where nearest D1 Lagna change is far (>90 min away).
    base_chart = kundali_service.calculate_kundali(
        birth_date=date(2001, 5, 20),
        birth_time=time(15, 32),
        place_name="Ahmedabad, India",
        latitude=23.0225,
        longitude=72.5714,
        timezone_offset=5.5,
        ayanamsa="LAHIRI",
    )

    # 1. Verify-events first shift must start small (<= 15 min) even with uncertainty=120.
    events_decision = await rectification_service.analyze_past_events_feedback(
        profile_name="Native",
        chart=base_chart,
        uncertainty_minutes=120,
        total_shift_minutes=0,
        tried_shifts=[],
        events=[
            PastEventFeedbackItem(
                period="2023–2026",
                title="Venus/Mercury Antardasha",
                predicted_text="Career rise",
                status="incorrect",
                user_note="Married in 2025",
            )
        ],
    )
    assert 1 <= abs(events_decision.proposed_time_shift_minutes) <= 15

    # 2. Repeated chat mismatches step through 10–15m -> 30m -> 45m -> max 60m cumulative.
    total = 0
    tried: list[int] = []
    seen_offsets: list[int] = []
    chart = base_chart
    for _ in range(8):
        decision = rectification_service._builtin_rectification_turn(
            chart=chart,
            uncertainty_minutes=120,
            total_shift_minutes=total,
            user_message="Not right, try another time.",
            tried_shifts=tried,
            profile_name="Native",
        )
        shift = decision.proposed_time_shift_minutes
        assert shift != 0
        tried.append(shift)
        total += shift
        seen_offsets.append(total)
        assert abs(total) <= 60
        chart = rectification_service._build_shifted_chart(chart, shift)

    # First two offsets stay inside ±15m; next two stay in half-hour band (±16..30m); max <= ±60m.
    assert all(1 <= abs(off) <= 15 for off in seen_offsets[:2])
    assert all(16 <= abs(off) <= 30 for off in seen_offsets[2:4])
    assert max(abs(off) for off in seen_offsets) <= 60

    # 3. Auto-clamping keeps a large Gemini suggestion small on turn 1.
    assert (
        rectification_service._clamp_auto_shift(
            -110, chart=base_chart, total_shift_minutes=0, already_tried_shifts=[]
        )
        == -15
    )


def test_builtin_past_events_use_feedback_notes_and_d9_shifts_on_same_d1() -> None:
    # Kanya Lagna 15:32 vs 15:47 shares the same North Indian D1 Rashi (Virgo) but changes D9.
    chart_base = kundali_service.calculate_kundali(
        birth_date=date(2001, 5, 20),
        birth_time=time(15, 32),
        place_name="Ahmedabad, India",
        latitude=23.0225,
        longitude=72.5714,
        timezone_offset=5.5,
        ayanamsa="LAHIRI",
    )
    chart_plus15 = rectification_service._build_shifted_chart(chart_base, 15)
    assert chart_base.lagna.rashi_name == chart_plus15.lagna.rashi_name
    assert chart_base.lagna.navamsa_rashi_name != chart_plus15.lagna.navamsa_rashi_name

    today = date(2026, 12, 21)
    events_base = rectification_service._build_builtin_summary(
        "Native", chart_base, today=today
    ).testable_past_events
    events_plus15 = rectification_service._build_builtin_summary(
        "Native", chart_plus15, today=today
    ).testable_past_events
    # D9 change on same D1 Lagna should produce differentiated Past Events nuances/windows.
    assert events_base != events_plus15

    # Built-in summary also adapts to verified user feedback notes when Gemini isn't used.
    summary_with_notes = rectification_service._build_builtin_summary(
        "Native",
        chart_base,
        today=today,
        feedback_notes=["2023–2026: Incorrect — Note: Married in May 2025"],
    )
    joined_notes = "\n".join(summary_with_notes.testable_past_events).lower()
    assert "marriage" in joined_notes or "partnership" in joined_notes
    assert "based on your note" in joined_notes or "your note" in joined_notes


def test_age_calibrated_major_periods_avoid_short_noise_and_teen_marriage() -> None:
    chart = kundali_service.calculate_kundali(
        birth_date=date(2002, 12, 10),
        birth_time=time(10, 45),
        place_name="Ahmedabad, India",
        latitude=23.0225,
        longitude=72.5714,
        timezone_offset=5.5,
        ayanamsa="LAHIRI",
    )
    today = date(2026, 12, 21)
    events = vedic_analysis.build_past_testable_events(chart, today=today)
    joined = "\n".join(events).lower()

    assert 3 <= len(events) <= 4
    # Must avoid teen cross-background partnership predictions and short <= 4 month windows
    assert "cross-background partnership" not in joined
    assert "jun–oct" not in joined
    # Gochar & Pratyantardasha helpers return valid astronomical data
    gochar = vedic_analysis.compute_gochar_activations(chart, today)
    assert 1 <= gochar.jupiter_house <= 12
    assert 1 <= gochar.saturn_house <= 12
    stack = vedic_analysis.find_dasha_stack(chart, today)
    assert stack is not None


def test_format_gemini_fallback_reason_distinguishes_server_error_from_key_error() -> None:
    class ServerError(Exception):
        pass

    server_msg = rectification_service._format_gemini_fallback_reason(
        ServerError("503 UNAVAILABLE: model overloaded")
    )
    assert "5xx ServerError" in server_msg
    assert "GEMINI_API_KEY" not in server_msg

    key_msg = rectification_service._format_gemini_fallback_reason(
        Exception("400 INVALID_ARGUMENT: API_KEY_INVALID for AIzaFakeSecret123")
    )
    assert "GEMINI_API_KEY" in key_msg
    assert "AIzaFakeSecret123" not in key_msg


def test_gemini_period_anchors_include_active_window_and_house_gochar_basis() -> None:
    chart = kundali_service.calculate_kundali(
        birth_date=date(2001, 5, 20),
        birth_time=time(15, 32),
        place_name="Ahmedabad, India",
        latitude=23.0225,
        longitude=72.5714,
        timezone_offset=5.5,
        ayanamsa="LAHIRI",
    )
    today = date(2026, 12, 22)
    anchors = vedic_analysis.build_gemini_period_anchors(chart, today=today)
    assert len(anchors) == 4
    assert any("Active now" in a["exact_window_header"] for a in anchors)
    for item in anchors:
        assert "rules H" in item["antardasha_lord_basis"]
        assert "D9 H" in item["antardasha_lord_basis"]
        assert "Nakshatra" in item["antardasha_lord_basis"]
        assert isinstance(item["gochar_double_transit_houses"], list)
