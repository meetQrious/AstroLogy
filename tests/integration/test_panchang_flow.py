import pytest

from app.services import panchang_service


async def _auth_headers(client, email: str = "panchang@example.com") -> dict:
    resp = await client.post(
        "/api/auth/register",
        json={"email": email, "password": "strongpassword123"},
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


@pytest.mark.asyncio
async def test_panchang_all_endpoints_and_caching(client):
    panchang_service._L1_CACHE.clear()
    headers = await _auth_headers(client)

    # Daily Panchang (miss then cache hit)
    r1 = await client.get(
        "/api/panchang/daily?date=2026-12-30&lat=23.0225&lon=72.5714&tz=5.5",
        headers=headers,
    )
    assert r1.status_code == 200, r1.text
    d1 = r1.json()
    assert d1["cached"] is False
    assert len(d1["day_choghadiya"]) == 8
    assert len(d1["night_choghadiya"]) == 8

    # Nearby coordinate inside same 2-decimal bucket hits L1 cache
    r2 = await client.get(
        "/api/panchang/daily?date=2026-12-30&lat=23.024&lon=72.573&tz=5.5",
        headers=headers,
    )
    assert r2.status_code == 200
    assert r2.json()["cached"] is True

    # Monthly Hindu Calendar
    cal = await client.get(
        "/api/panchang/calendar?year=2026&month=12&system=amanta",
        headers=headers,
    )
    assert cal.status_code == 200
    assert len(cal.json()["days"]) == 31

    # Yearly Festivals & category filter
    fest = await client.get("/api/panchang/festivals?year=2026", headers=headers)
    assert fest.status_code == 200
    all_names = [f["name"] for f in fest.json()["festivals"]]
    assert any("Diwali" in n for n in all_names)
    assert any("Holi" in n for n in all_names)
    assert any("Makar Sankranti" in n for n in all_names)

    fest_hol = await client.get(
        "/api/panchang/festivals?year=2026&category=holiday", headers=headers
    )
    assert fest_hol.status_code == 200
    assert all(f["category"] == "holiday" for f in fest_hol.json()["festivals"])

    # Auspicious Dates
    aus = await client.get(
        "/api/panchang/auspicious?category=vehicle&year=2026&month=12",
        headers=headers,
    )
    assert aus.status_code == 200
    assert aus.json()["category"] == "vehicle"
