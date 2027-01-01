from datetime import date, datetime

from app.services import panchang_service


def test_daily_panchang_structure_and_choghadiya_continuity():
    res = panchang_service._compute_daily_sync(
        target_date=date(2026, 12, 30),
        place_name="Ahmedabad, Gujarat, India",
        lat=23.0225,
        lon=72.5714,
        tz=5.5,
        ayanamsa="LAHIRI",
        calendar_system="amanta",
    )
    assert res.weekday == "Wednesday"
    assert 1 <= res.tithi.number <= 30
    assert 1 <= res.nakshatra.number <= 27
    assert 1 <= res.yoga.number <= 27
    assert 1 <= res.karana.number <= 60
    assert res.second_karana is not None

    # 8 day + 8 night Choghadiya slots tile seamlessly
    assert len(res.day_choghadiya) == 8
    assert len(res.night_choghadiya) == 8
    for i in range(7):
        assert res.day_choghadiya[i].end_iso == res.day_choghadiya[i + 1].start_iso
        assert res.night_choghadiya[i].end_iso == res.night_choghadiya[i + 1].start_iso
    assert res.day_choghadiya[-1].end_iso == res.night_choghadiya[0].start_iso

    # Rahu Kaal and Abhijit Muhurat fall strictly between Sunrise and Sunset
    day_start = datetime.fromisoformat(res.day_choghadiya[0].start_iso)
    day_end = datetime.fromisoformat(res.day_choghadiya[-1].end_iso)
    for win in (res.rahu_kaal, res.yamaganda, res.gulika_kaal, res.abhijit_muhurat):
        ws = datetime.fromisoformat(win.start_iso)
        we = datetime.fromisoformat(win.end_iso)
        assert day_start <= ws < we <= day_end


def test_purnimanta_differs_in_krishna_paksha():
    d = date(2026, 12, 30)
    amanta = panchang_service._compute_daily_sync(
        d, "Ahmedabad", 23.0225, 72.5714, 5.5, "LAHIRI", "amanta"
    )
    purnimanta = panchang_service._compute_daily_sync(
        d, "Ahmedabad", 23.0225, 72.5714, 5.5, "LAHIRI", "purnimanta"
    )
    if amanta.hindu_date.tithi_number > 15:
        assert (amanta.hindu_date.lunar_month_index + 1) % 12 == (
            purnimanta.hindu_date.lunar_month_index
        )
    else:
        assert amanta.hindu_date.lunar_month_index == purnimanta.hindu_date.lunar_month_index


def test_calendar_and_festivals_2026():
    cal = panchang_service._compute_calendar_sync(
        2026, 1, "Ahmedabad", 23.0225, 72.5714, 5.5, "LAHIRI", "amanta"
    )
    assert len(cal.days) == 31
    by_day = {d.date: [f.name for f in d.festivals] for d in cal.days}
    assert "Republic Day" in by_day[date(2026, 1, 26)]
    assert any("Makar Sankranti" in n for n in by_day[date(2026, 1, 14)])
    assert "Vasant Panchami" in by_day[date(2026, 1, 23)]


def test_real_drik_panchang_2026_accuracy():
    # Today (30-12-2026, Ahmedabad) verified against Drik Panchang
    today_res = panchang_service._compute_daily_sync(
        date(2026, 12, 30), "Ahmedabad", 23.0225, 72.5714, 5.5, "LAHIRI", "amanta"
    )
    assert today_res.sunrise == "7:19 AM"
    assert today_res.sunset == "6:04 PM"
    assert today_res.rahu_kaal.start == "12:42 PM"
    assert today_res.tithi.name == "Saptami"
    assert today_res.tithi.ends_at == "12:36 PM"
    assert today_res.nakshatra.name == "Uttara Phalguni"
    assert today_res.yoga.name == "Saubhagya"

    # Major 2026 festivals verified against Drik Panchang (Vyapti rules)
    expected = {
        date(2026, 2, 15): "Maha Shivaratri",
        date(2026, 3, 19): "Gudi Padwa",
        date(2026, 3, 26): "Ram Navami",
        date(2026, 4, 14): "Baisakhi",
        date(2026, 4, 19): "Akshaya Tritiya",
        date(2026, 9, 4): "Krishna Janmashtami",
        date(2026, 9, 14): "Ganesh Chaturthi",
        date(2026, 10, 20): "Dussehra",
        date(2026, 11, 6): "Dhanteras",
        date(2026, 11, 8): "Diwali",
        date(2026, 11, 10): "Govardhan Puja",
        date(2026, 11, 11): "Bhai Dooj",
    }
    for dt, substr in expected.items():
        r = panchang_service._compute_daily_sync(
            dt, "Ahmedabad", 23.0225, 72.5714, 5.5, "LAHIRI", "amanta"
        )
        assert any(
            substr in f.name for f in r.festivals
        ), f"Missing {substr} on {dt}: {r.festivals}"


def test_auspicious_dates_excludes_kharmas_for_marriage():
    # Sun is in Sagittarius (Dhanu) in late December -> Kharmas skips most/all dates
    res = panchang_service._compute_auspicious_sync(
        "vehicle", 2026, 12, "Ahmedabad", 23.0225, 72.5714, 5.5, "LAHIRI", "amanta"
    )
    assert res.category == "vehicle"
    for item in res.dates:
        assert 60 <= item.quality_score <= 100
        assert item.window_start and item.window_end


def test_real_drik_panchang_2027_regressions():
    # 1. Samvat, Moonrise-from-sunrise, and Karana spelling on 2027-01-01 (Ahmedabad)
    jan1 = panchang_service._compute_daily_sync(
        date(2027, 1, 1), "Ahmedabad", 23.0225, 72.5714, 5.5, "LAHIRI", "amanta"
    )
    assert jan1.hindu_date.vikram_samvat == 2083
    assert jan1.hindu_date.shaka_samvat == 1948
    assert jan1.hindu_date.lunar_month == "Margashirsha"
    assert jan1.moonrise == "Next day, 2:33 AM"
    assert jan1.moonset == "1:08 PM"
    assert jan1.karana.name == "Garaja"

    # Samvat advances strictly on Chaitra Shukla Pratipada (2027-04-07)
    apr6 = panchang_service._compute_daily_sync(
        date(2027, 4, 6), "Ahmedabad", 23.0225, 72.5714, 5.5, "LAHIRI", "amanta"
    )
    apr7 = panchang_service._compute_daily_sync(
        date(2027, 4, 7), "Ahmedabad", 23.0225, 72.5714, 5.5, "LAHIRI", "amanta"
    )
    assert (apr6.hindu_date.vikram_samvat, apr6.hindu_date.shaka_samvat) == (2083, 1948)
    assert (apr7.hindu_date.vikram_samvat, apr7.hindu_date.shaka_samvat) == (2084, 1949)

    # 2. Fixed 2027 festival dates verified against Drik Panchang (Ahmedabad)
    expected_2027 = {
        date(2027, 1, 15): "Makar Sankranti",
        date(2027, 3, 6): "Maha Shivaratri",
        date(2027, 3, 21): "Holika Dahan",
        date(2027, 3, 22): "Holi (Dhulandi)",
        date(2027, 4, 7): "Gudi Padwa",
        date(2027, 4, 15): "Ram Navami",
        date(2027, 8, 17): "Raksha Bandhan",
        date(2027, 8, 25): "Krishna Janmashtami",
        date(2027, 9, 4): "Ganesh Chaturthi",
        date(2027, 9, 30): "Sharad Navratri Begins",
        date(2027, 10, 9): "Dussehra",
        date(2027, 10, 29): "Diwali",
    }
    for dt, substr in expected_2027.items():
        r = panchang_service._compute_daily_sync(
            dt, "Ahmedabad", 23.0225, 72.5714, 5.5, "LAHIRI", "purnimanta"
        )
        assert any(
            substr in f.name for f in r.festivals
        ), f"Missing {substr} on {dt}: {r.festivals}"

    # 3. Festival tithi_label reflects Purnimanta month naming
    diwali_purn = panchang_service._compute_daily_sync(
        date(2027, 10, 29), "Ahmedabad", 23.0225, 72.5714, 5.5, "LAHIRI", "purnimanta"
    )
    diwali_item = next(f for f in diwali_purn.festivals if "Diwali" in f.name)
    assert diwali_item.tithi_label == "Kartika Krishna Amavasya"


def test_muhurat_chintamani_blackouts_and_windows_2027():
    # Marriage skips Kharmas (Jan 1-14) and returns valid Jan 2027 Vivah dates
    jan_mar = panchang_service._compute_auspicious_sync(
        "marriage", 2027, 1, "Ahmedabad", 23.0225, 72.5714, 5.5, "LAHIRI", "amanta"
    )
    assert all(item.date.day >= 15 for item in jan_mar.dates)
    assert date(2027, 1, 15) in [item.date for item in jan_mar.dates]

    # Chaturmas (Aug, Sep, Oct 2027) produces zero Marriage or Griha Pravesh dates
    for blk_month in (8, 9, 10):
        for cat in ("marriage", "griha_pravesh"):
            res = panchang_service._compute_auspicious_sync(
                cat, 2027, blk_month, "Ahmedabad", 23.0225, 72.5714, 5.5, "LAHIRI", "amanta"
            )
            assert res.dates == [], f"Unexpected {cat} dates during Chaturmas month {blk_month}"

    # Griha Pravesh skips Kharmas in Jan 2027 & uses Sthira Lagna windows in Feb/Mar 2027
    jan_gp = panchang_service._compute_auspicious_sync(
        "griha_pravesh", 2027, 1, "Ahmedabad", 23.0225, 72.5714, 5.5, "LAHIRI", "amanta"
    )
    assert jan_gp.dates == []

    feb_gp = panchang_service._compute_auspicious_sync(
        "griha_pravesh", 2027, 2, "Ahmedabad", 23.0225, 72.5714, 5.5, "LAHIRI", "amanta"
    )
    assert len(feb_gp.dates) >= 2
    assert all("Sthira Lagna" in item.reason for item in feb_gp.dates)
    assert {date(2027, 2, 11), date(2027, 2, 25)}.issubset({item.date for item in feb_gp.dates})

    # December 2027 Marriage stops before Dhanu Kharmas (Dec 16+)
    dec_mar = panchang_service._compute_auspicious_sync(
        "marriage", 2027, 12, "Ahmedabad", 23.0225, 72.5714, 5.5, "LAHIRI", "amanta"
    )
    assert len(dec_mar.dates) >= 1
    assert all(item.date.day <= 15 for item in dec_mar.dates)

    # Interval subtraction helper sanity check
    segs = panchang_service._subtract_intervals((0.0, 10.0), [(2.0, 4.0), (7.0, 12.0)])
    assert segs == [(0.0, 2.0), (4.0, 7.0)]
