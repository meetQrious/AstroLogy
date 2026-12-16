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
