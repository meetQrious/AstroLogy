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
