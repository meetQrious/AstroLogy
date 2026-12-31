from datetime import timedelta
from uuid import UUID

from httpx import AsyncClient

from app.core.config import get_settings
from app.core.security import create_access_token, decode_access_token


async def test_register_login_sets_httponly_refresh_cookie(client: AsyncClient) -> None:
    settings = get_settings()
    reg = await client.post(
        "/api/auth/register",
        json={"email": "refresh@example.com", "password": "strongpassword123"},
    )
    assert reg.status_code == 201, reg.text
    body = reg.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == settings.access_token_expire_minutes * 60
    assert settings.refresh_cookie_name in reg.cookies

    set_cookie = reg.headers.get("set-cookie", "").lower()
    assert "httponly" in set_cookie
    assert "path=/api/auth" in set_cookie


async def test_refresh_rotation_and_reuse_detection(client: AsyncClient) -> None:
    settings = get_settings()
    reg = await client.post(
        "/api/auth/register",
        json={"email": "rotate@example.com", "password": "strongpassword123"},
    )
    assert reg.status_code == 201
    old_access = reg.json()["access_token"]
    old_refresh = reg.cookies[settings.refresh_cookie_name]
    user_id = decode_access_token(old_access)
    assert isinstance(user_id, UUID)

    # An expired access token must be rejected with 401
    expired_access = create_access_token(user_id, expires_delta=timedelta(seconds=-10))
    denied = await client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {expired_access}"},
    )
    assert denied.status_code == 401

    # Refresh rotates the cookie and returns a fresh working access token
    r1 = await client.post("/api/auth/refresh", json={"refresh_token": old_refresh})
    assert r1.status_code == 200, r1.text
    new_access = r1.json()["access_token"]
    new_refresh = r1.cookies[settings.refresh_cookie_name]
    assert new_refresh != old_refresh

    me = await client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {new_access}"},
    )
    assert me.status_code == 200
    assert me.json()["email"] == "rotate@example.com"

    # Reusing the OLD rotated refresh token must fail AND revoke the entire family
    client.cookies.clear()
    reuse = await client.post("/api/auth/refresh", json={"refresh_token": old_refresh})
    assert reuse.status_code == 401

    # The previously valid new_refresh must now also be revoked!
    after_reuse = await client.post("/api/auth/refresh", json={"refresh_token": new_refresh})
    assert after_reuse.status_code == 401


async def test_logout_revokes_refresh_token(client: AsyncClient) -> None:
    settings = get_settings()
    reg = await client.post(
        "/api/auth/register",
        json={"email": "logout@example.com", "password": "strongpassword123"},
    )
    assert reg.status_code == 201
    refresh_cookie = reg.cookies[settings.refresh_cookie_name]

    out = await client.post("/api/auth/logout")
    assert out.status_code == 204

    client.cookies.clear()
    retry = await client.post("/api/auth/refresh", json={"refresh_token": refresh_cookie})
    assert retry.status_code == 401


async def test_refresh_without_token_returns_401(client: AsyncClient) -> None:
    client.cookies.clear()
    res = await client.post("/api/auth/refresh")
    assert res.status_code == 401
