import pytest


async def _register_and_auth_header(client, email: str = "matcher@example.com") -> dict:
    resp = await client.post(
        "/api/auth/register",
        json={"email": email, "password": "strongpassword123"},
    )
    assert resp.status_code == 201
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_kundali_match_crud_flow(client, monkeypatch):
    from app.core import config

    settings = config.get_settings()
    monkeypatch.setattr(settings, "gemini_api_key", None)

    headers = await _register_and_auth_header(client)

    # Create inline match (auto-resolves built-in city coordinates)
    create_resp = await client.post(
        "/api/matches",
        headers=headers,
        json={
            "boy": {
                "name": "Rohan",
                "birth_date": "1995-06-15",
                "birth_time": "10:30:00",
                "place_name": "Ahmedabad",
                "ayanamsa": "LAHIRI",
            },
            "girl": {
                "name": "Ananya",
                "birth_date": "1997-03-22",
                "birth_time": "16:15:00",
                "place_name": "Mumbai",
                "ayanamsa": "LAHIRI",
            },
            "save_profiles": True,
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    created = create_resp.json()
    match_id = created["id"]
    assert created["boy_name"] == "Rohan"
    assert created["girl_name"] == "Ananya"
    assert created["boy_profile_id"] is not None
    assert created["girl_profile_id"] is not None
    assert created["max_score"] == 36.0
    assert len(created["report"]["gunas"]) == 8
    assert created["report"]["analysis"]["generated_by"] == "builtin"

    # List saved matches
    list_resp = await client.get("/api/matches", headers=headers)
    assert list_resp.status_code == 200
    items = list_resp.json()
    assert len(items) == 1
    assert items[0]["id"] == match_id

    # Fetch single match
    get_resp = await client.get(f"/api/matches/{match_id}", headers=headers)
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == match_id

    # Refresh analysis
    refresh_resp = await client.post(f"/api/matches/{match_id}/refresh", headers=headers)
    assert refresh_resp.status_code == 200
    assert refresh_resp.json()["id"] == match_id

    # Match using saved profile IDs
    by_profile_resp = await client.post(
        "/api/matches",
        headers=headers,
        json={
            "boy": {"profile_id": created["boy_profile_id"]},
            "girl": {"profile_id": created["girl_profile_id"]},
        },
    )
    assert by_profile_resp.status_code == 201
    assert by_profile_resp.json()["total_score"] == created["total_score"]

    # Delete match
    del_resp = await client.delete(f"/api/matches/{match_id}", headers=headers)
    assert del_resp.status_code == 204
    missing_resp = await client.get(f"/api/matches/{match_id}", headers=headers)
    assert missing_resp.status_code == 404
