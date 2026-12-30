from datetime import date, time

import pytest

from app.services import kundali_match_service, kundali_service


def _chart(bdate: date, btime: time, lat: float = 23.0225, lon: float = 72.5714):
    return kundali_service.calculate_kundali(
        birth_date=bdate,
        birth_time=btime,
        place_name="Ahmedabad, Gujarat, India",
        latitude=lat,
        longitude=lon,
        timezone_offset=5.5,
        ayanamsa="LAHIRI",
    )


def test_ashtakoota_lookup_tables_complete():
    assert len(kundali_match_service._YONI_BY_NAK) == 27
    assert len(kundali_match_service._YONI_ORDER) == 14
    assert len(kundali_match_service._YONI_SCORES) == 14
    for row in kundali_match_service._YONI_SCORES:
        assert len(row) == 14
    assert len(kundali_match_service._GANA_DEVA) == 9
    assert len(kundali_match_service._GANA_MANUSHYA) == 9
    assert len(kundali_match_service._GANA_RAKSHASA) == 9
    assert (
        kundali_match_service._GANA_DEVA
        | kundali_match_service._GANA_MANUSHYA
        | kundali_match_service._GANA_RAKSHASA
    ) == set(range(27))
    assert (
        kundali_match_service._NADI_ADI
        | kundali_match_service._NADI_MADHYA
        | kundali_match_service._NADI_ANTYA
    ) == set(range(27))


def test_compute_gunas_sums_to_max_36():
    boy = _chart(date(1995, 6, 15), time(10, 30))
    girl = _chart(date(1997, 3, 22), time(16, 15), lat=19.0760, lon=72.8777)

    gunas, doshas = kundali_match_service._compute_gunas(boy, girl)
    assert len(gunas) == 8
    assert sum(g.max_points for g in gunas) == 36.0
    total = sum(g.obtained_points for g in gunas)
    assert 0.0 <= total <= 36.0
    for g in gunas:
        assert 0.0 <= g.obtained_points <= g.max_points
    assert any(d.name == "Nadi Dosha" for d in doshas)
    assert any(d.name == "Bhakoot Dosha" for d in doshas)


def test_same_chart_triggers_nadi_dosha_without_pada_cancellation():
    chart = _chart(date(1995, 6, 15), time(10, 30))
    gunas, doshas = kundali_match_service._compute_gunas(chart, chart)
    by_key = {g.key: g for g in gunas}

    assert by_key["nadi"].obtained_points == 0.0
    assert by_key["nadi"].has_dosha is True
    assert by_key["nadi"].dosha_cancelled is False
    nadi_dosha = next(d for d in doshas if d.name == "Nadi Dosha")
    assert nadi_dosha.present is True
    assert nadi_dosha.cancelled is False
    assert nadi_dosha.severity == "high"
    # Same sign & lord -> Bhakoot 7, Graha Maitri 5, Varna 1, Gana 6, Yoni 4
    assert by_key["bhakoot"].obtained_points == 7.0
    assert by_key["maitri"].obtained_points == 5.0
    assert by_key["gana"].obtained_points == 6.0
    assert by_key["yoni"].obtained_points == 4.0


@pytest.mark.asyncio
async def test_build_match_report_builtin_fallback(monkeypatch):
    from app.core import config

    settings = config.get_settings()
    monkeypatch.setattr(settings, "gemini_api_key", None)

    boy = _chart(date(1995, 6, 15), time(10, 30))
    girl = _chart(date(1997, 3, 22), time(16, 15), lat=19.0760, lon=72.8777)

    report = await kundali_match_service.build_match_report("Rohan", "Ananya", boy, girl)
    assert report.max_score == 36.0
    assert len(report.gunas) == 8
    assert report.analysis.generated_by == "builtin"
    assert "Rohan" in report.analysis.headline
    assert "Ananya" in report.analysis.headline
    assert len(report.analysis.remedies_and_guidance) >= 2


@pytest.mark.asyncio
async def test_match_is_100_percent_deterministic_for_same_pair(monkeypatch):
    from app.core import config

    settings = config.get_settings()
    monkeypatch.setattr(settings, "gemini_api_key", None)

    boy = _chart(date(1995, 6, 15), time(10, 30))
    girl = _chart(date(1997, 3, 22), time(16, 15), lat=19.0760, lon=72.8777)

    r1 = await kundali_match_service.build_match_report("Rohan", "Ananya", boy, girl)
    r2 = await kundali_match_service.build_match_report("Rohan", "Ananya", boy, girl)
    assert r1.model_dump() == r2.model_dump()
