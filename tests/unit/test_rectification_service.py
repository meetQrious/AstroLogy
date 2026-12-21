import re
from datetime import date, time

from app.services import kundali_service, rectification_service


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
