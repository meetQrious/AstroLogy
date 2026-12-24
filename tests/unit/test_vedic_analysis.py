from datetime import date, time

from app.services import kundali_service, vedic_analysis


def test_profession_and_marriage_analysis_matches_chart() -> None:
    chart = kundali_service.calculate_kundali(
        birth_date=date(1995, 6, 15),
        birth_time=time(14, 30),
        place_name="Ahmedabad, India",
        latitude=23.0225,
        longitude=72.5714,
        timezone_offset=5.5,
        ayanamsa="LAHIRI",
    )

    house_10 = next(h for h in chart.houses if h.house_number == 10)
    house_7 = next(h for h in chart.houses if h.house_number == 7)
    lord_10 = vedic_analysis.RASHI_LORDS[house_10.rashi_index]
    lord_7 = vedic_analysis.RASHI_LORDS[house_7.rashi_index]

    prof_text = vedic_analysis.analyze_topic_from_chart(chart, "profession")
    assert "House 10" in prof_text
    assert house_10.rashi_name in prof_text
    assert lord_10 in prof_text

    marriage_text = vedic_analysis.analyze_topic_from_chart(chart, "marriage")
    assert "House 7" in marriage_text
    assert house_7.rashi_name in marriage_text
    assert lord_7 in marriage_text
    assert "Navamsa (D9)" in marriage_text
    assert "Love vs Arranged:" in marriage_text
    assert "Likely Marriage Year Windows:" in marriage_text

    edu_text = vedic_analysis.analyze_topic_from_chart(chart, "education")
    assert "Likely Education Stream:" in edu_text
    assert "Academic Houses:" in edu_text
    assert "**" not in edu_text

    assert vedic_analysis.detect_topics("what is the financial status of prince") == ["finance"]
    fin_text = vedic_analysis.analyze_topic_from_chart(chart, "finance")
    assert "In Simple Words:" in fin_text
    assert "How Money & Assets Build:" in fin_text
    assert "Chart Basis:" in fin_text
    assert "**" not in fin_text


def test_detect_topics_and_aspects() -> None:
    assert vedic_analysis.detect_topics("Tell me about my profession and marriage") == [
        "profession",
        "marriage",
    ]
    chart = kundali_service.calculate_kundali(
        birth_date=date(1995, 6, 15),
        birth_time=time(14, 30),
        place_name="Ahmedabad, India",
        latitude=23.0225,
        longitude=72.5714,
        timezone_offset=5.5,
        ayanamsa="LAHIRI",
    )
    aspects = vedic_analysis.compute_house_aspects(chart.planets)
    sun = next(p for p in chart.planets if p.name == "Sun")
    seventh_from_sun = ((sun.house - 1 + 6) % 12) + 1
    assert "Sun" in aspects[seventh_from_sun]


def test_year_and_timing_analysis_has_no_raw_stars() -> None:
    chart = kundali_service.calculate_kundali(
        birth_date=date(1995, 6, 15),
        birth_time=time(14, 30),
        place_name="Ahmedabad, India",
        latitude=23.0225,
        longitude=72.5714,
        timezone_offset=5.5,
        ayanamsa="LAHIRI",
    )

    assert vedic_analysis.extract_years("Will I get married in 2027 or 2028?") == [2027, 2028]
    assert vedic_analysis.is_timing_question("Which year is best for marriage?")

    year_reply = vedic_analysis.analyze_year_in_chart(chart, 2027, ["marriage"])
    assert "Year 2027 Analysis" in year_reply
    assert "Mahadasha in 2027" in year_reply
    assert "Antardasha:" in year_reply
    assert "**" not in year_reply

    windows = vedic_analysis.find_topic_timing_windows(chart, "marriage")
    assert len(windows) >= 1


def test_manglik_spiritual_yogas_and_meena_may_2026_marriage() -> None:
    chart = kundali_service.calculate_kundali(
        birth_date=date(2001, 7, 8),
        birth_time=time(23, 50),
        place_name="Jamnagar, Gujarat, India",
        latitude=22.4707,
        longitude=70.0577,
        timezone_offset=5.5,
        ayanamsa="LAHIRI",
    )

    marriage_text = vedic_analysis.analyze_topic_from_chart(
        chart, "marriage", include_timing_windows=True
    )
    # Recent May 2024 - Jul 2026 Jupiter/Jupiter window covering May 2026 must be visible
    assert "2026" in marriage_text
    assert "Venus/Rahu in D9 7th house" not in marriage_text

    manglik_text = vedic_analysis.analyze_topic_from_chart(chart, "manglik")
    assert "Mangal Dosha" in manglik_text or "Manglik" in manglik_text

    spiritual_text = vedic_analysis.analyze_topic_from_chart(chart, "spirituality")
    assert "Ketu" in spiritual_text and "12th" in spiritual_text

    yogas_text = vedic_analysis.analyze_topic_from_chart(chart, "yogas")
    assert "Budhaditya Yoga" in yogas_text
    assert "Bhadra Mahapurusha Yoga" in yogas_text

    open_answer = vedic_analysis.answer_any_kundali_question(
        chart, "How is my luck and father support?"
    )
    assert "House 9" in open_answer


def test_marriage_timing_windows_are_realistic_and_sensitivity_differs() -> None:
    chart = kundali_service.calculate_kundali(
        birth_date=date(2001, 7, 8),
        birth_time=time(23, 50),
        place_name="Jamnagar, Gujarat, India",
        latitude=22.4707,
        longitude=70.0577,
        timezone_offset=5.5,
        ayanamsa="LAHIRI",
    )
    marriage_reply = vedic_analysis.analyze_topic_from_chart(
        chart, "marriage", include_timing_windows=True
    )
    assert "Your key marriage windows include" in marriage_reply
    assert "2059" not in marriage_reply
    assert "2066" not in marriage_reply
    assert "moves D9 Navamsa Lagna to Kanya" not in marriage_reply


def test_birth_info_children_health_dasha_and_planet_questions() -> None:
    chart = kundali_service.calculate_kundali(
        birth_date=date(2001, 7, 8),
        birth_time=time(23, 50),
        place_name="Jamnagar, Gujarat, India",
        latitude=22.4707,
        longitude=70.0577,
        timezone_offset=5.5,
        ayanamsa="LAHIRI",
    )

    assert vedic_analysis.detect_topics("what is my birth date.?") == ["birth_info"]
    birth_reply = vedic_analysis.analyze_topic_from_chart(
        chart, "birth_info", profile_name="Khushali"
    )
    assert "2001-07-08" in birth_reply
    assert "23:50" in birth_reply
    assert "Khushali" in birth_reply

    assert vedic_analysis.detect_topics("how many kids i will have.?") == ["children"]
    kids_reply = vedic_analysis.analyze_topic_from_chart(chart, "children")
    assert "In Simple Words:" in kids_reply
    assert "House 5" in kids_reply

    assert vedic_analysis.detect_topics("how is my health?") == ["health"]
    health_reply = vedic_analysis.analyze_topic_from_chart(chart, "health")
    assert "In Simple Words:" in health_reply

    planet_reply = vedic_analysis.analyze_planet_or_house(chart, "where is my jupiter?")
    assert planet_reply is not None
    assert "Jupiter in Your Chart" in planet_reply


def test_job_switch_and_open_timing_questions_lead_with_direct_answer() -> None:
    chart = kundali_service.calculate_kundali(
        birth_date=date(2001, 7, 8),
        birth_time=time(23, 35),
        place_name="Jamnagar, Gujarat, India",
        latitude=22.4707,
        longitude=70.0577,
        timezone_offset=5.5,
        ayanamsa="LAHIRI",
    )
    switch_reply = vedic_analysis.analyze_topic_from_chart(
        chart,
        "profession",
        include_timing_windows=True,
        user_message="which year is the best for job switching.?",
    )
    first_bullet = switch_reply.splitlines()[1]
    assert "job switch" in first_bullet.lower()
    assert "2026" in first_bullet or "2027" in first_bullet or "2028" in first_bullet

    good_time_reply = vedic_analysis.answer_any_kundali_question(
        chart, "when will my good time start?", profile_name="Khushali"
    )
    assert "Strongest Upcoming Windows:" in good_time_reply


def test_marriage_verdict_is_strictly_love_or_arranged() -> None:
    for birth_dt, birth_tm in (
        (date(2001, 7, 8), time(23, 50)),
        (date(2001, 5, 20), time(15, 32)),
        (date(2004, 10, 11), time(16, 45)),
        (date(1995, 6, 15), time(14, 30)),
    ):
        chart = kundali_service.calculate_kundali(
            birth_date=birth_dt,
            birth_time=birth_tm,
            place_name="Ahmedabad, India",
            latitude=23.0225,
            longitude=72.5714,
            timezone_offset=5.5,
            ayanamsa="LAHIRI",
        )
        reply = vedic_analysis.analyze_topic_from_chart(
            chart, "marriage", include_timing_windows=True
        )
        lower = reply.lower()
        assert "semi-arranged" not in lower
        assert "love-cum-arranged" not in lower
        assert ("love marriage" in lower) ^ ("arranged marriage" in lower)
