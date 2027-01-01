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


def test_venus_vedha_brihat_samhita_fix():
    venus_vedha = horoscope_service._VEDHA_TABLE["Venus"]
    assert venus_vedha[11] == 3
    assert venus_vedha[12] == 6


def test_combustion_asta_and_panchang_auspicious_window():
    # On 2027-01-01, Mercury is < 1 deg from the Sun in Dhanu -> must be flagged combust (Asta)
    details = horoscope_service._compute_sky_details(date(2027, 1, 1), "LAHIRI")
    assert "Mercury" in details["combust"]

    # Combustion lowers score slightly vs clean sky
    sky = horoscope_service._compute_sky_positions(date(2027, 1, 1), "LAHIRI")
    tr = horoscope_service._build_transits_for_sign(sky, 6)  # Libra
    sc_clean = horoscope_service._compute_scores(tr, "daily", 6, date(2027, 1, 1))
    sc_comb = horoscope_service._compute_scores(
        tr, "daily", 6, date(2027, 1, 1), combust_planets=["Mercury"]
    )
    assert sc_comb["career"] <= sc_clean["career"]
    assert sc_comb["finance"] <= sc_clean["finance"]

    # Flags and basis notes surface Combustion (Asta)
    flags, basis, _, _ = horoscope_service._analyze_gochar_factors(
        tr, 6, combust_planets=["Mercury"]
    )
    assert any("Mercury Combust" in f for f in flags)
    assert any("Asta" in b for b in basis)

    # Real Panchang auspicious window on Friday 2027-01-01 avoids Rahu Kaal (11:22 AM - 12:43 PM)
    ctx_fri = horoscope_service._get_daily_panchang_context(date(2027, 1, 1), "LAHIRI")
    assert ctx_fri["auspicious_window"] != ctx_fri["rahu_kaal"]
    assert "8:41 AM" in ctx_fri["auspicious_window"]  # Labh Choghadiya outside Rahu Kaal

    # Wednesday (2026-12-30) avoids Abhijit Muhurat classically
    ctx_wed = horoscope_service._get_daily_panchang_context(date(2026, 12, 30), "LAHIRI")
    assert ctx_wed["auspicious_window"] != ctx_wed["abhijit_muhurat"]


def test_midday_moon_rashi_shift_detection():
    # Scan Jan 1..4, 2027 -> Moon moves from Tula to Vrishchika inside one of these days
    shifts = [
        horoscope_service._compute_sky_details(date(2027, 1, d), "LAHIRI")["moon_shift"]
        for d in range(1, 5)
    ]
    found = [s for s in shifts if s is not None]
    assert len(found) >= 1
    first = found[0]
    assert "IST" in first["time_ist"]
    assert first["from_rashi"] != first["to_rashi"]


@pytest.mark.asyncio
async def test_gemini_prompt_includes_panchang_and_asta(monkeypatch):
    import json
    from app.core import config
    from app.services import rectification_service

    settings = config.get_settings()
    monkeypatch.setattr(settings, "gemini_api_key", "dummy-test-key")

    captured = {}

    def fake_gemini(prompt, schema):
        captured["prompt"] = prompt
        return json.dumps(
            {
                "headline": "Steady progress with mindful pacing",
                "overview": "A balanced day shaped by grounded effort and clear communication.",
                "mood": "Calm & Steady",
                "love": {"summary": "Listen patiently and keep evening plans light."},
                "career": {"summary": "Double-check messages and prioritize core tasks."},
                "health": {"summary": "Stay hydrated and take short breaks."},
                "finance": {"summary": "Avoid impulse spending and verify bills."},
                "remedy": "Take ten quiet minutes before evening.",
                "tip_of_period": "Act during your morning auspicious window.",
            }
        )

    monkeypatch.setattr(rectification_service, "_call_gemini_json", fake_gemini)

    ref = date(2027, 1, 1)
    sky = horoscope_service._compute_sky_positions(ref, "LAHIRI")
    tr = horoscope_service._build_transits_for_sign(sky, 6)
    sc = horoscope_service._compute_scores(tr, "daily", 6, ref, combust_planets=["Mercury"])
    pctx = horoscope_service._get_daily_panchang_context(ref, "LAHIRI")
    lucky = horoscope_service._compute_lucky(
        6, "daily", ref, sc["overall"], auspicious_override=pctx["auspicious_window"]
    )
    pred, is_fb = await horoscope_service._generate_prediction(
        6, "daily", "1 Jan 2027", ref, tr, sc, lucky, combust_planets=["Mercury"], panchang_ctx=pctx
    )
    assert is_fb is False
    assert pred.generated_by == "gemini"
    assert "Verified Daily Panchang" in captured["prompt"]
    assert "Rahu Kaal" in captured["prompt"]
    assert "Mercury Combust (Asta)" in captured["prompt"]
    assert "Score-to-Tone Rubric" in captured["prompt"]


def test_builtin_overview_grammar_for_needs_care():
    ref = date(2027, 1, 2)
    sky = horoscope_service._compute_sky_positions(ref, "LAHIRI")
    det = horoscope_service._compute_sky_details(ref, "LAHIRI")
    tr = horoscope_service._build_transits_for_sign(sky, 11)  # Pisces (Needs Care, 56%)
    sc = horoscope_service._compute_scores(tr, "daily", 11, ref, combust_planets=det["combust"])
    lk = horoscope_service._compute_lucky(11, "daily", ref, sc["overall"])
    pred = horoscope_service._build_builtin_prediction(
        11, "daily", ref, tr, sc, lk, combust_planets=det["combust"]
    )
    assert sc["overall"] < 58
    assert "A needs care" not in pred.overview
    assert pred.overview.startswith("A cautious ")
