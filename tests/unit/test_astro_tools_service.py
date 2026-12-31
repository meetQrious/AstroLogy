from datetime import date, time
from uuid import uuid4

import pytest

from app.schemas.kundali import HouseInfo, KundaliChartData, PlanetPosition
from app.services import astro_tools_service, kundali_service


def _make_chart(
    planet_specs: dict[str, tuple[int, float, int]],
    lagna_rashi: int = 0,
) -> KundaliChartData:
    """Build a synthetic Vedic chart for deterministic Dosha/Yoga unit tests.

    planet_specs maps planet name -> (rashi_index, degree_in_rashi, house_number).
    """
    lagna_sa, lagna_en = kundali_service.RASHIS[lagna_rashi]
    lagna = PlanetPosition(
        name="Lagna",
        sanskrit_name="Lagna",
        longitude=lagna_rashi * 30.0 + 10.0,
        rashi_index=lagna_rashi,
        rashi_name=f"{lagna_sa} ({lagna_en})",
        degree_in_sign=10.0,
        degree_formatted="10°00'",
        house=1,
        nakshatra="Ashwini",
        pada=1,
        retrograde=False,
        navamsa_rashi_index=lagna_rashi,
        navamsa_rashi_name=f"{lagna_sa} ({lagna_en})",
    )
    planets = []
    house_planets: dict[int, list[str]] = {i: [] for i in range(1, 13)}
    for name, (rashi, deg, house) in planet_specs.items():
        lon = (rashi * 30.0 + deg) % 360.0
        r_label = f"{kundali_service.RASHIS[rashi][0]} ({kundali_service.RASHIS[rashi][1]})"
        planets.append(
            PlanetPosition(
                name=name,
                sanskrit_name=name,
                longitude=lon,
                rashi_index=rashi,
                rashi_name=r_label,
                degree_in_sign=deg,
                degree_formatted=f"{int(deg):02d}°00'",
                house=house,
                nakshatra="Ashwini",
                pada=1,
                retrograde=name in ("Rahu", "Ketu"),
                navamsa_rashi_index=rashi,
                navamsa_rashi_name=r_label,
            )
        )
        house_planets[house].append(name)

    houses = []
    for h in range(1, 13):
        hr = (lagna_rashi + h - 1) % 12
        sa, en = kundali_service.RASHIS[hr]
        houses.append(
            HouseInfo(
                house_number=h,
                rashi_index=hr,
                rashi_name=f"{sa} ({en})",
                planets=house_planets[h],
            )
        )
    return KundaliChartData(
        ayanamsa="LAHIRI",
        ayanamsa_degrees=24.1,
        calculated_date=date(1995, 5, 15),
        calculated_time=time(8, 30),
        place_name="Test City",
        latitude=23.02,
        longitude=72.57,
        timezone_offset=5.5,
        lagna=lagna,
        planets=planets,
        houses=houses,
        navamsa_houses=houses,
        mahadashas=[],
    )


@pytest.mark.parametrize(
    ("moon_rashi", "expected_status", "expected_kind"),
    [
        (0, "sade_sati", "rising"),  # Aries Moon, Saturn in Pisces (12th)
        (11, "sade_sati", "peak"),  # Pisces Moon, Saturn in Pisces (1st)
        (10, "sade_sati", "setting"),  # Aquarius Moon, Saturn in Pisces (2nd)
        (8, "dhaiya", "dhaiya_4"),  # Sagittarius Moon, Saturn in Pisces (4th)
        (4, "dhaiya", "dhaiya_8"),  # Leo Moon, Saturn in Pisces (8th)
        (1, "none", None),  # Taurus Moon, Saturn in Pisces (11th)
    ],
)
def test_sade_sati_states_for_saturn_in_pisces_2026(
    moon_rashi: int, expected_status: str, expected_kind: str | None
):
    chart = _make_chart(
        {
            "Sun": (0, 10.0, 1),
            "Moon": (moon_rashi, 12.0, ((moon_rashi) % 12) + 1),
            "Mars": (2, 10.0, 3),
            "Mercury": (0, 14.0, 1),
            "Jupiter": (3, 10.0, 4),
            "Venus": (1, 10.0, 2),
            "Saturn": (9, 10.0, 10),
            "Rahu": (11, 10.0, 12),
            "Ketu": (5, 10.0, 6),
        },
        lagna_rashi=0,
    )
    report = astro_tools_service._compute_sade_sati_sync(
        profile_id=uuid4(),
        profile_name="Tester",
        birth_date=date(1995, 5, 15),
        chart=chart,
        today=date(2026, 12, 30),
    )
    assert "Meena" in report.saturn_current_sign
    assert report.current_status == expected_status
    if expected_kind is None:
        assert report.current_phase is None
    else:
        assert report.current_phase is not None
        assert report.current_phase.kind == expected_kind
    assert len(report.personal_transits) == 9
    assert len(report.cycles) >= 2


def test_dosha_and_yoga_scanner_rules():
    # All 7 planets between Rahu (House 1, Aries 10°) and Ketu (House 7, Libra 10°)
    # -> Full Anant Kaal Sarp Dosha, Gajakesari (Jupiter in 4th from Moon),
    # Budhaditya (Sun+Mercury in H2), Hamsa Mahapurusha (Jupiter exalted in Cancer H4)
    chart = _make_chart(
        {
            "Rahu": (0, 10.0, 1),
            "Sun": (1, 15.0, 2),
            "Mercury": (1, 18.0, 2),
            "Venus": (2, 5.0, 3),
            "Jupiter": (3, 12.0, 4),
            "Mars": (4, 8.0, 5),
            "Saturn": (5, 12.0, 6),
            "Ketu": (6, 10.0, 7),
            "Moon": (6, 5.0, 7),
        },
        lagna_rashi=0,
    )
    res = astro_tools_service._scan_doshas_and_yogas(uuid4(), "Demo", chart)
    by_dosha = {d.key: d for d in res.doshas}
    by_yoga = {y.key: y for y in res.yogas}

    assert by_dosha["kaal_sarp"].present is True
    assert by_dosha["kaal_sarp"].subtype == "Anant Kaal Sarp (Full)"
    assert by_dosha["mangal"].present is False
    # Moon in H7 (Libra), adjacent signs Virgo(Saturn)/Scorpio(empty) -> Saturn supports Moon
    assert by_dosha["kemadruma"].present is False

    assert "gajakesari" in by_yoga
    assert "budhaditya" in by_yoga
    assert "mp_jupiter" in by_yoga
    assert by_yoga["mp_jupiter"].name == "Hamsa Mahapurusha Yoga"


def test_kemadruma_and_bhanga_detection():
    # Moon alone in Aries (H1); no planet in Pisces(12) or Taurus(2).
    # Jupiter in Cancer (H4, Kendra from Moon/Lagna) triggers Kemadruma Bhanga!
    chart = _make_chart(
        {
            "Moon": (0, 10.0, 1),
            "Sun": (5, 10.0, 6),
            "Mars": (7, 10.0, 8),
            "Mercury": (5, 14.0, 6),
            "Jupiter": (3, 10.0, 4),
            "Venus": (8, 10.0, 9),
            "Saturn": (9, 10.0, 10),
            "Rahu": (2, 10.0, 3),
            "Ketu": (8, 10.0, 9),
        },
        lagna_rashi=0,
    )
    res = astro_tools_service._scan_doshas_and_yogas(uuid4(), "Demo", chart)
    kem = next(d for d in res.doshas if d.key == "kemadruma")
    assert kem.present is True
    assert kem.cancelled is True
    assert kem.cancellation_reason is not None


def test_numerology_core_kua_lo_shu_and_names():
    # Birth date 14-05-1990:
    # Moolank = 1+4 = 5
    # Bhagyank = 1+4+0+5+1+9+9+0 = 29 -> 2+9 = 11 -> 2
    # Personal Year for 2026 = 14 + 5 + 2026 = 2045 -> 2+0+4+5 = 11 -> 2
    # Male Kua for 1990: y_sum=1+9+9+0=19->1; 11-1=10->1
    res = astro_tools_service.compute_numerology(
        subject_name="Aarav",
        birth_date=date(1990, 5, 14),
        gender="male",
        include_kua=True,
        full_name="Aarav Mehta",
        check_names=["Aarav", "Rohan", "Kabir"],
        ref_year=2026,
    )
    assert res.moolank.number == 5
    assert res.bhagyank.number == 2
    assert res.personal_year.number == 2
    assert res.kua_number == 1

    # Lo Shu grid authentic order: 4-9-2 / 3-5-7 / 8-1-6
    assert [c.number for c in res.lo_shu_cells] == [4, 9, 2, 3, 5, 7, 8, 1, 6]
    assert len(res.lo_shu_planes) == 8

    # Name checks ranked descending, first is best pick
    assert len(res.name_checks) == 3
    assert res.name_checks[0].is_best_pick is True
    assert res.name_checks[0].rank == 1
    assert res.name_checks[0].harmony_score >= res.name_checks[1].harmony_score


def test_kua_five_conversion():
    # 1986: 1+9+8+6=24->6; male 11-6=5 -> must convert to 2
    assert astro_tools_service._compute_kua(1986, "male") == 2
    # 1990: 1+9+9+0=19->1; female 4+1=5 -> must convert to 8
    assert astro_tools_service._compute_kua(1990, "female") == 8


def test_real_chart_mangal_parity_with_match_service():
    from app.services import kundali_match_service

    chart = kundali_service.calculate_kundali(
        birth_date=date(1996, 8, 22),
        birth_time=time(9, 30),
        place_name="Ahmedabad, Gujarat, India",
        latitude=23.0225,
        longitude=72.5714,
        timezone_offset=5.5,
        ayanamsa="LAHIRI",
    )
    match_manglik = kundali_match_service._evaluate_manglik(chart)
    scan = astro_tools_service._scan_doshas_and_yogas(uuid4(), "Parity", chart)
    scan_mangal = next(d for d in scan.doshas if d.key == "mangal")
    assert scan_mangal.present == match_manglik.is_manglik
    assert scan_mangal.cancelled == match_manglik.is_cancelled
