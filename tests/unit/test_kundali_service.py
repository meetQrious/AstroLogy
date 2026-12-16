from datetime import date, time

from app.services import kundali_service, place_service


def test_calculate_kundali_structure_and_dashas() -> None:
    chart = kundali_service.calculate_kundali(
        birth_date=date(1995, 6, 15),
        birth_time=time(14, 30),
        place_name="Ahmedabad, India",
        latitude=23.0225,
        longitude=72.5714,
        timezone_offset=5.5,
        ayanamsa="LAHIRI",
    )

    assert chart.ayanamsa == "LAHIRI"
    assert 0.0 <= chart.lagna.longitude < 360.0
    assert chart.lagna.house == 1
    assert len(chart.planets) == 9
    assert {p.name for p in chart.planets} == {
        "Sun",
        "Moon",
        "Mars",
        "Mercury",
        "Jupiter",
        "Venus",
        "Saturn",
        "Rahu",
        "Ketu",
    }
    assert len(chart.houses) == 12
    assert len(chart.navamsa_houses) == 12
    assert len(chart.mahadashas) == 9
    total_years = sum(m.years for m in chart.mahadashas)
    assert 100.0 <= total_years <= 120.5


def test_apply_time_shift_midnight_rollover() -> None:
    next_date, next_time = kundali_service.apply_time_shift(date(1995, 6, 15), time(23, 50), 20)
    assert next_date == date(1995, 6, 16)
    assert next_time == time(0, 10)

    prev_date, prev_time = kundali_service.apply_time_shift(date(1995, 6, 15), time(0, 10), -25)
    assert prev_date == date(1995, 6, 14)
    assert prev_time == time(23, 45)


async def test_builtin_place_search() -> None:
    results = await place_service.search_places("Ahmedabad", target_date=date(1995, 6, 15))
    assert len(results) >= 1
    assert results[0].timezone_offset == 5.5
    assert 22.0 < results[0].latitude < 24.0
