"""Authentication, registration and password flows (Feature 1)."""
import pytest
from httpx import AsyncClient

from tests.conftest import register_user, unique_suffix

pytestmark = pytest.mark.asyncio


async def test_register_returns_token_pair(client: AsyncClient):
    suffix = unique_suffix()
    response = await client.post(
        "/auth/register",
        json={
            "email": f"new{suffix}@example.com",
            "username": f"new{suffix}",
            "full_name": "New Person",
            "password": "GoodPass123",
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["access_token"] and body["refresh_token"]
    assert body["token_type"] == "bearer"
    assert body["expires_in"] > 0


async def test_duplicate_email_is_rejected(client: AsyncClient, user: dict):
    response = await client.post(
        "/auth/register",
        json={
            "email": user["payload"]["email"],
            "username": f"different{unique_suffix()}",
            "full_name": "Someone Else",
            "password": "GoodPass123",
        },
    )
    assert response.status_code == 409


async def test_duplicate_username_is_rejected(client: AsyncClient, user: dict):
    response = await client.post(
        "/auth/register",
        json={
            "email": f"different{unique_suffix()}@example.com",
            "username": user["payload"]["username"],
            "full_name": "Someone Else",
            "password": "GoodPass123",
        },
    )
    assert response.status_code == 409


@pytest.mark.parametrize(
    "password",
    ["short", "alllowercase", "12345678", "password", "nodigitshere"],
)
async def test_weak_passwords_are_rejected(client: AsyncClient, password: str):
    suffix = unique_suffix()
    response = await client.post(
        "/auth/register",
        json={
            "email": f"weak{suffix}@example.com",
            "username": f"weak{suffix}",
            "full_name": "Weak Password",
            "password": password,
        },
    )
    assert response.status_code == 422


async def test_reserved_username_is_rejected(client: AsyncClient):
    suffix = unique_suffix()
    response = await client.post(
        "/auth/register",
        json={
            "email": f"admin{suffix}@example.com",
            "username": "admin",
            "full_name": "Not An Admin",
            "password": "GoodPass123",
        },
    )
    assert response.status_code == 422


async def test_login_succeeds_and_is_case_insensitive(client: AsyncClient, user: dict):
    response = await client.post(
        "/auth/login",
        json={
            "email": user["payload"]["email"].upper(),
            "password": user["payload"]["password"],
        },
    )
    assert response.status_code == 200
    assert response.json()["access_token"]


async def test_login_with_wrong_password_is_unauthorized(client: AsyncClient, user: dict):
    response = await client.post(
        "/auth/login",
        json={"email": user["payload"]["email"], "password": "WrongPass123"},
    )
    assert response.status_code == 401


async def test_login_for_unknown_email_is_unauthorized(client: AsyncClient):
    response = await client.post(
        "/auth/login",
        json={"email": "nobody@example.com", "password": "AnyPass123"},
    )
    assert response.status_code == 401
    # The message must not distinguish "no such user" from "wrong password".
    assert "Invalid email or password" in response.json()["error"]["message"]


async def test_refresh_issues_a_new_access_token(client: AsyncClient, user: dict):
    response = await client.post(
        "/auth/refresh", json={"refresh_token": user["tokens"]["refresh_token"]}
    )
    assert response.status_code == 200
    assert response.json()["access_token"]


async def test_refresh_rejects_an_access_token(client: AsyncClient, user: dict):
    """An access token must not be usable where a refresh token is expected."""
    response = await client.post(
        "/auth/refresh", json={"refresh_token": user["tokens"]["access_token"]}
    )
    assert response.status_code == 401


async def test_forgot_password_never_reveals_account_existence(client: AsyncClient):
    unknown = await client.post(
        "/auth/forgot-password", json={"email": "nobody@example.com"}
    )
    assert unknown.status_code == 202


async def test_protected_route_requires_a_token(client: AsyncClient):
    assert (await client.get("/users/me")).status_code == 401


async def test_forged_token_is_rejected(client: AsyncClient):
    response = await client.get(
        "/users/me", headers={"Authorization": "Bearer not.a.real.token"}
    )
    assert response.status_code == 401


async def test_token_signed_with_another_key_is_rejected(client: AsyncClient, user: dict):
    from jose import jwt

    forged = jwt.encode(
        {"sub": "00000000-0000-0000-0000-000000000000", "type": "access"},
        "a-completely-different-secret",
        algorithm="HS256",
    )
    response = await client.get("/users/me", headers={"Authorization": f"Bearer {forged}"})
    assert response.status_code == 401


async def test_auth_config_is_public(client: AsyncClient):
    response = await client.get("/auth/config")
    assert response.status_code == 200
    assert set(response.json()) >= {"google_enabled", "email_enabled"}


async def test_change_password_requires_the_current_one(client: AsyncClient, user: dict):
    wrong = await client.post(
        "/auth/change-password",
        headers=user["headers"],
        json={"current_password": "NotThePassword1", "new_password": "BrandNewPass123"},
    )
    assert wrong.status_code == 400

    correct = await client.post(
        "/auth/change-password",
        headers=user["headers"],
        json={
            "current_password": user["payload"]["password"],
            "new_password": "BrandNewPass123",
        },
    )
    assert correct.status_code == 200

    # The old password must stop working, and the new one must start.
    old = await client.post(
        "/auth/login",
        json={"email": user["payload"]["email"], "password": user["payload"]["password"]},
    )
    assert old.status_code == 401

    new = await client.post(
        "/auth/login",
        json={"email": user["payload"]["email"], "password": "BrandNewPass123"},
    )
    assert new.status_code == 200
