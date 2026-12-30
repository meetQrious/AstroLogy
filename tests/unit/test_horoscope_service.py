from datetime import date

import pytest
from fastapi import HTTPException

from app.services import horoscope_service
from app.services.horoscope_cache_backend import SharedCacheBackend
from app.services.horoscope_rate_limit import SlidingWindowRateLimiter


@pytest.mark.asyncio
async def test_shared_cache_gracefully_falls_back_without_redis(monkeypatch):
    from app.core import config

    settings = config.get_settings()
    monkeypatch.setattr(settings, "redis_url", None)

    backend = SharedCacheBackend()
    connected = await backend.connect()
    assert connected is False
    assert backend.status()["backend"] == "memory"
    assert await backend.get_json("missing") is None
    assert await backend.set_json("k", {"a": 1}, 60) is False
    assert await backend.check_rate_limit("u", 5) is None
    assert await backend.acquire_lock("lk", 30) is None


@pytest.mark.asyncio
async def test_rate_limiter_enforces_limit_and_isolates_users():
    limiter = SlidingWindowRateLimiter()
    await limiter.check("user-a", limit=2)
    await limiter.check("user-a", limit=2)
    with pytest.raises(HTTPException) as exc:
        await limiter.check("user-a", limit=2)
    assert exc.value.status_code == 429
    assert "Retry-After" in (exc.value.headers or {})

    # Separate user is unaffected
    await limiter.check("user-b", limit=2)


def test_resolve_period_keys():
    ref = date(2026, 12, 29)
    key_d, d_date, _ = horoscope_service._resolve_period("daily", date_offset=0, today=ref)
    assert key_d == "2026-12-29"
    assert d_date == ref

    key_y, y_date, _ = horoscope_service._resolve_period("daily", date_offset=-1, today=ref)
    assert key_y == "2026-12-28"
    assert y_date == date(2026, 12, 28)

    key_w, _, _ = horoscope_service._resolve_period("weekly", date_offset=0, today=ref)
    assert key_w.startswith("2026-W")

    key_m, _, _ = horoscope_service._resolve_period("monthly", date_offset=0, today=ref)
    assert key_m == "2026-12"

    key_yr, _, _ = horoscope_service._resolve_period("yearly", date_offset=0, today=ref)
    assert key_yr == "2026"


def test_sky_positions_and_scores_valid_for_all_12_signs():
    ref = date(2026, 12, 29)
    sky = horoscope_service._compute_sky_positions(ref, "LAHIRI")
    assert len(sky) == 9
    planets = {p for p, _, _ in sky}
    assert {"Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "Rahu", "Ketu"} == (
        planets
    )

    for sign in range(12):
        transits = horoscope_service._build_transits_for_sign(sky, sign)
        assert len(transits) == 9
        for period in ("daily", "weekly", "monthly", "yearly"):
            scores = horoscope_service._compute_scores(transits, period, sign, ref)
            for key in ("love", "career", "health", "finance", "overall"):
                assert 0 <= scores[key] <= 100
            lucky = horoscope_service._compute_lucky(sign, period, ref, scores["overall"])
            assert 1 <= lucky.number <= 9
            assert lucky.color_hex.startswith("#")


def test_real_gochar_flags_chandrashtama_and_sade_sati():
    # On 30-12-2026 (Lahiri): Moon in Virgo (5), Saturn in Pisces (11), Venus in Libra (6)
    sky = horoscope_service._compute_sky_positions(date(2026, 12, 30), "LAHIRI")

    # Aquarius (10): Moon in 8th -> Chandrashtama + Saturn in 2nd -> Sade Sati (Setting)
    aq_transits = horoscope_service._build_transits_for_sign(sky, 10)
    aq_flags, aq_basis, _, _ = horoscope_service._analyze_gochar_factors(aq_transits, 10)
    assert any("Chandrashtama" in f for f in aq_flags)
    assert any("Sade Sati" in f for f in aq_flags)
    assert len(aq_basis) >= 2

    # Pisces (11): Saturn in 1st -> Sade Sati (Peak)
    pi_transits = horoscope_service._build_transits_for_sign(sky, 11)
    pi_flags, _, _, _ = horoscope_service._analyze_gochar_factors(pi_transits, 11)
    assert any("Peak" in f for f in pi_flags)

    # Zero artificial hash jitter: identical sky produces identical scores regardless of date arg
    sc_a = horoscope_service._compute_scores(pi_transits, "daily", 11, date(2026, 12, 30))
    sc_b = horoscope_service._compute_scores(pi_transits, "daily", 11, date(2027, 5, 1))
    assert sc_a == sc_b
