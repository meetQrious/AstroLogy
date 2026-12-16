from httpx import AsyncClient


async def _register_and_headers(client: AsyncClient, email: str) -> dict[str, str]:
    response = await client.post(
        "/api/auth/register",
        json={"email": email, "password": "password123"},
    )
    assert response.status_code == 201
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


async def test_health_check(client: AsyncClient) -> None:
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_auth_register_login_and_me(client: AsyncClient) -> None:
    headers = await _register_and_headers(client, "seeker@example.com")

    me_res = await client.get("/api/auth/me", headers=headers)
    assert me_res.status_code == 200
    assert me_res.json()["email"] == "seeker@example.com"

    dup_res = await client.post(
        "/api/auth/register",
        json={"email": "seeker@example.com", "password": "password123"},
    )
    assert dup_res.status_code == 409

    login_res = await client.post(
        "/api/auth/login",
        json={"email": "seeker@example.com", "password": "password123"},
    )
    assert login_res.status_code == 200
    assert "access_token" in login_res.json()


async def test_birth_profile_crud_and_isolation(client: AsyncClient) -> None:
    user_a_headers = await _register_and_headers(client, "usera@example.com")
    user_b_headers = await _register_and_headers(client, "userb@example.com")

    create_res = await client.post(
        "/api/profiles",
        headers=user_a_headers,
        json={
            "name": "Aarav Patel",
            "birth_date": "1990-06-15",
            "birth_time": "14:32:00",
            "place_name": "Ahmedabad, India",
            "latitude": 23.03,
            "longitude": 72.58,
            "timezone_offset": 5.5,
            "ayanamsa": "lahiri",
            "notes": "Sample birth chart",
        },
    )
    assert create_res.status_code == 201
    created = create_res.json()
    profile_id = created["id"]
    assert created["ayanamsa"] == "LAHIRI"

    list_res = await client.get("/api/profiles", headers=user_a_headers)
    assert list_res.status_code == 200
    assert len(list_res.json()) == 1

    # User B must not see or modify User A's profile
    forbidden_res = await client.get(f"/api/profiles/{profile_id}", headers=user_b_headers)
    assert forbidden_res.status_code == 404

    patch_res = await client.patch(
        f"/api/profiles/{profile_id}",
        headers=user_a_headers,
        json={"notes": "Updated chart note"},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["notes"] == "Updated chart note"

    del_res = await client.delete(f"/api/profiles/{profile_id}", headers=user_a_headers)
    assert del_res.status_code == 204

    after_del = await client.get("/api/profiles", headers=user_a_headers)
    assert after_del.status_code == 200
    assert after_del.json() == []
