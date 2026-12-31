import pytest

from app.services import astro_tools_service


async def _auth_headers(client, email: str = "tools@example.com") -> dict:
    resp = await client.post(
        "/api/auth/register",
        json={"email": email, "password": "strongpassword123"},
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


async def _create_profile(client, headers: dict) -> str:
    resp = await client.post(
        "/api/profiles",
        headers=headers,
        json={
            "name": "Neel Test",
            "birth_date": "1995-07-18",
            "birth_time": "08:45:00",
            "place_name": "Ahmedabad, Gujarat, India",
            "latitude": 23.0225,
            "longitude": 72.5714,
            "timezone_offset": 5.5,
            "ayanamsa": "LAHIRI",
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


@pytest.mark.asyncio
async def test_tools_endpoints_require_auth(client):
    r1 = await client.get("/api/tools/sade-sati/00000000-0000-0000-0000-000000000001")
    r2 = await client.get("/api/tools/dosha-yoga/00000000-0000-0000-0000-000000000001")
    r3 = await client.post("/api/tools/numerology", json={"birth_date": "1995-07-18"})
    assert r1.status_code == 401
    assert r2.status_code == 401
    assert r3.status_code == 401


@pytest.mark.asyncio
async def test_tools_full_flow_and_caching(client):
    astro_tools_service._L1_CACHE.clear()
    headers = await _auth_headers(client)
    profile_id = await _create_profile(client, headers)

    # 1. Sade Sati & Personal Transits (miss then L1 cache hit)
    s1 = await client.get(f"/api/tools/sade-sati/{profile_id}", headers=headers)
    assert s1.status_code == 200, s1.text
    d1 = s1.json()
    assert d1["cached"] is False
    assert d1["current_status"] in ("none", "sade_sati", "dhaiya")
    assert len(d1["personal_transits"]) == 9
    assert len(d1["cycles"]) >= 2

    s2 = await client.get(f"/api/tools/sade-sati/{profile_id}", headers=headers)
    assert s2.status_code == 200
    assert s2.json()["cached"] is True

    # 2. Dosha & Yoga Scanner
    dy = await client.get(f"/api/tools/dosha-yoga/{profile_id}", headers=headers)
    assert dy.status_code == 200, dy.text
    dy_data = dy.json()
    assert len(dy_data["doshas"]) == 6
    assert dy_data["active_yogas_count"] == len(dy_data["yogas"])

    # 3. Numerology with inline birth_date only (no profile required)
    num_inline = await client.post(
        "/api/tools/numerology",
        headers=headers,
        json={
            "birth_date": "1990-05-14",
            "full_name": "Aarav Mehta",
            "gender": "male",
            "check_names": ["Aarav", "Vivaan"],
        },
    )
    assert num_inline.status_code == 200, num_inline.text
    ni = num_inline.json()
    assert ni["moolank"]["number"] == 5
    assert ni["bhagyank"]["number"] == 2
    assert ni["kua_number"] == 1
    assert len(ni["lo_shu_cells"]) == 9
    assert len(ni["lo_shu_planes"]) == 8
    assert len(ni["name_checks"]) == 2
    assert ni["name_checks"][0]["is_best_pick"] is True

    # 4. Numerology with saved profile_id
    num_prof = await client.post(
        "/api/tools/numerology",
        headers=headers,
        json={"profile_id": profile_id, "gender": "female"},
    )
    assert num_prof.status_code == 200, num_prof.text
    assert num_prof.json()["subject_name"] == "Neel Test"
    assert num_prof.json()["kua_number"] is not None

    # 5. Numerology missing both profile_id and birth_date -> 422
    bad = await client.post("/api/tools/numerology", headers=headers, json={"full_name": "No Date"})
    assert bad.status_code == 422
