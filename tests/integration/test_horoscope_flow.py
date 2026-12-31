import asyncio

import pytest

from app.services import horoscope_service


async def _auth_headers(client, email: str = "horoscope@example.com") -> dict:
    resp = await client.post(
        "/api/auth/register",
        json={"email": email, "password": "strongpassword123"},
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


@pytest.mark.asyncio
async def test_horoscope_endpoints_and_caching(client, monkeypatch):
    from app.core import config

    settings = config.get_settings()
    monkeypatch.setattr(settings, "gemini_api_key", None)
    horoscope_service._MEMORY_CACHE.clear()

    headers = await _auth_headers(client)

    # First call computes & persists to DB cache
    r1 = await client.get("/api/horoscope/daily?sign=0", headers=headers)
    assert r1.status_code == 200, r1.text
    body1 = r1.json()
    assert body1["rashi_index"] == 0
    assert body1["period_type"] == "daily"
    assert body1["cached"] is False
    assert body1["prediction"]["generated_by"] == "builtin"
    for cat in ("love", "career", "health", "finance"):
        assert 0 <= body1["prediction"][cat]["score"] <= 100
    assert 1 <= body1["prediction"]["lucky"]["number"] <= 9

    # Second call hits memory cache
    r2 = await client.get("/api/horoscope/daily?sign=0", headers=headers)
    assert r2.status_code == 200
    assert r2.json()["cached"] is True

    # Clearing memory cache still hits shared DB cache
    horoscope_service._MEMORY_CACHE.clear()
    r3 = await client.get("/api/horoscope/daily?sign=0", headers=headers)
    assert r3.status_code == 200
    assert r3.json()["cached"] is True

    # All 4 timeframes work
    for period in ("weekly", "monthly", "yearly"):
        rp = await client.get(f"/api/horoscope/{period}?sign=3", headers=headers)
        assert rp.status_code == 200
        assert rp.json()["period_type"] == period

    # Overview returns all 12 signs in one fast call
    ov = await client.get("/api/horoscope/overview?period=daily", headers=headers)
    assert ov.status_code == 200
    signs = ov.json()["signs"]
    assert len(signs) == 12
    assert signs[0]["cached"] is True

    # Concurrent requests for the same uncached sign succeed safely without errors
    responses = await asyncio.gather(
        *[client.get("/api/horoscope/daily?sign=7", headers=headers) for _ in range(5)]
    )
    assert all(r.status_code == 200 for r in responses)

    # Profile Moon-sign resolution works
    prof = await client.post(
        "/api/profiles",
        headers=headers,
        json={
            "name": "Meera",
            "birth_date": "1995-06-15",
            "birth_time": "10:30:00",
            "place_name": "Ahmedabad",
            "ayanamsa": "LAHIRI",
        },
    )
    assert prof.status_code == 201
    profile_id = prof.json()["id"]
    rp_prof = await client.get(
        f"/api/horoscope/daily?profile_id={profile_id}",
        headers=headers,
    )
    assert rp_prof.status_code == 200
    assert 0 <= rp_prof.json()["rashi_index"] <= 11


@pytest.mark.asyncio
async def test_horoscope_stats_and_rate_limiting(client, monkeypatch):
    from app.core import config
    from app.services.horoscope_rate_limit import horoscope_rate_limiter

    settings = config.get_settings()
    monkeypatch.setattr(settings, "gemini_api_key", None)
    monkeypatch.setattr(settings, "horoscope_rate_limit_per_minute", 3)
    monkeypatch.setattr(settings, "horoscope_prewarm_enabled", False)
    horoscope_service._MEMORY_CACHE.clear()
    horoscope_service.reset_metrics()
    horoscope_rate_limiter.reset()

    headers = await _auth_headers(client, email="stats@example.com")

    # 3 allowed calls (1 miss + 2 memory hits)
    r1 = await client.get("/api/horoscope/daily?sign=2", headers=headers)
    r2 = await client.get("/api/horoscope/daily?sign=2", headers=headers)
    r3 = await client.get("/api/horoscope/daily?sign=2", headers=headers)
    assert r1.status_code == r2.status_code == r3.status_code == 200

    # 4th call within 60s hits per-user rate limit (429)
    r4 = await client.get("/api/horoscope/daily?sign=2", headers=headers)
    assert r4.status_code == 429
    assert "retry-after" in {k.lower() for k in r4.headers.keys()}

    # Stats endpoint tracks hits, misses, rate limits, and prewarm state
    stats_resp = await client.get("/api/horoscope/stats", headers=headers)
    assert stats_resp.status_code == 200
    stats = stats_resp.json()
    assert stats["cache_misses"] == 1
    assert stats["memory_hits"] == 2
    assert stats["rate_limited_count"] == 1
    assert stats["cache_hit_rate_pct"] > 60.0
    assert stats["redis_hits"] == 0
    assert stats["cache_backend"]["backend"] in ("memory", "redis")
    assert stats["prewarm"]["enabled"] is False
