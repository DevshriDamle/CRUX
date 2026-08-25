"""AI matching (Feature 9), moderation (Feature 11) and security behaviour."""
import pytest
from httpx import AsyncClient

from tests.conftest import register_user

pytestmark = pytest.mark.asyncio


async def _give_profile(client: AsyncClient, account: dict, skill_slugs, interest_slugs):
    """Attach skills and interests so the matcher has something to work with."""
    skills = (await client.get("/skills")).json()
    interests = (await client.get("/interests")).json()

    skill_ids = [s["id"] for s in skills if s["slug"] in skill_slugs]
    interest_ids = [i["id"] for i in interests if i["slug"] in interest_slugs]

    await client.patch(
        "/users/me",
        headers=account["headers"],
        json={"mission_statement": "Using machine learning for agricultural resilience."},
    )
    await client.patch(
        "/users/me/skills",
        headers=account["headers"],
        json={"skills": [{"skill_id": sid, "level": "advanced"} for sid in skill_ids]},
    )
    await client.patch(
        "/users/me/interests",
        headers=account["headers"],
        json={"interest_ids": interest_ids},
    )


# -- MATCHING ---------------------------------------------------
async def test_engine_metadata_is_exposed(client: AsyncClient):
    response = await client.get("/matches/engine")
    assert response.status_code == 200
    body = response.json()
    assert body["dimensions"] > 0
    assert body["similarity"] == "cosine"
    assert 0 < body["vector_weight"] <= 1


async def test_problem_matches_are_scored_and_explained(
    client: AsyncClient, user: dict, other_user: dict, problem: dict
):
    await _give_profile(
        client, other_user, {"machine-learning", "python"}, {"agriculture", "ai-ml"}
    )

    response = await client.get(
        "/matches/problems", params={"top_k": 5}, headers=other_user["headers"]
    )
    assert response.status_code == 200
    matches = response.json()
    for match in matches:
        assert 0.0 <= match["match_score"] <= 1.0
        assert match["problem"] is not None
        assert match["match_reasons"] is not None


async def test_your_own_problems_are_not_matched_back_to_you(
    client: AsyncClient, user: dict, problem: dict
):
    await _give_profile(client, user, {"machine-learning"}, {"agriculture"})
    response = await client.get(
        "/matches/problems", params={"top_k": 20}, headers=user["headers"]
    )
    assert all(match["problem"]["id"] != problem["id"] for match in response.json())


async def test_collaborator_matches_exclude_yourself(
    client: AsyncClient, user: dict, other_user: dict
):
    await _give_profile(client, user, {"machine-learning"}, {"ai-ml"})
    await _give_profile(client, other_user, {"python"}, {"ai-ml"})

    me = (await client.get("/users/me", headers=user["headers"])).json()
    response = await client.get(
        "/matches/users", params={"top_k": 20}, headers=user["headers"]
    )
    assert response.status_code == 200
    assert all(match["user"]["id"] != me["id"] for match in response.json())


async def test_refresh_populates_the_cache(
    client: AsyncClient, user: dict, other_user: dict, problem: dict
):
    await _give_profile(client, other_user, {"machine-learning"}, {"agriculture"})

    refreshed = await client.post("/matches/refresh", headers=other_user["headers"])
    assert refreshed.status_code == 200

    cached = await client.get("/matches/cached", headers=other_user["headers"])
    assert cached.status_code == 200
    assert isinstance(cached.json(), list)


async def test_opting_out_removes_you_from_collaborator_matches(
    client: AsyncClient, user: dict, other_user: dict
):
    await _give_profile(client, user, {"machine-learning"}, {"ai-ml"})
    await _give_profile(client, other_user, {"machine-learning"}, {"ai-ml"})

    opted_out = (await client.get("/users/me", headers=other_user["headers"])).json()
    await client.patch(
        "/users/me", headers=other_user["headers"], json={"allow_ai_matching": False}
    )

    response = await client.get(
        "/matches/users", params={"top_k": 50}, headers=user["headers"]
    )
    assert all(match["user"]["id"] != opted_out["id"] for match in response.json())


async def test_problem_to_people_matching(client: AsyncClient, user: dict, problem: dict):
    response = await client.get(
        f"/problems/{problem['id']}/matches", params={"top_k": 5}, headers=user["headers"]
    )
    assert response.status_code == 200
    for match in response.json():
        assert match["user"] is not None
        assert 0.0 <= match["match_score"] <= 1.0


# -- SEARCH -----------------------------------------------------
async def test_global_search_spans_problems_and_people(
    client: AsyncClient, user: dict, problem: dict
):
    keyword = problem["title"].split()[2]
    response = await client.get("/search", params={"q": keyword})
    assert response.status_code == 200
    body = response.json()
    assert {"problems", "people", "teams"} == set(body)
    assert any(item["id"] == problem["id"] for item in body["problems"])


async def test_search_requires_two_characters(client: AsyncClient):
    assert (await client.get("/search", params={"q": "a"})).status_code == 422


# -- PRIVACY ----------------------------------------------------
async def test_private_profile_is_hidden_from_others(
    client: AsyncClient, user: dict, other_user: dict
):
    await client.patch(
        "/users/me", headers=user["headers"], json={"profile_visibility": "private"}
    )
    username = user["payload"]["username"]

    blocked = await client.get(f"/users/{username}", headers=other_user["headers"])
    assert blocked.status_code == 403

    # The owner can still read their own profile.
    allowed = await client.get(f"/users/{username}", headers=user["headers"])
    assert allowed.status_code == 200


async def test_public_profile_never_exposes_the_email(
    client: AsyncClient, user: dict, other_user: dict
):
    response = await client.get(
        f"/users/{user['payload']['username']}", headers=other_user["headers"]
    )
    assert response.status_code == 200
    assert "email" not in response.json()
    assert "hashed_password" not in response.json()


async def test_me_never_exposes_the_password_hash(client: AsyncClient, user: dict):
    response = await client.get("/users/me", headers=user["headers"])
    assert "hashed_password" not in response.json()


# -- MODERATION -------------------------------------------------
async def test_reporting_content(client: AsyncClient, other_user: dict, problem: dict):
    reported = await client.post(
        "/reports",
        headers=other_user["headers"],
        json={
            "target_type": "problem",
            "target_id": problem["id"],
            "reason": "spam",
            "details": "Reads like an advert.",
        },
    )
    assert reported.status_code == 201

    duplicate = await client.post(
        "/reports",
        headers=other_user["headers"],
        json={"target_type": "problem", "target_id": problem["id"], "reason": "spam"},
    )
    assert duplicate.status_code == 409


async def test_cannot_report_yourself(client: AsyncClient, user: dict):
    me = (await client.get("/users/me", headers=user["headers"])).json()
    response = await client.post(
        "/reports",
        headers=user["headers"],
        json={"target_type": "user", "target_id": me["id"], "reason": "spam"},
    )
    assert response.status_code == 400


@pytest.mark.parametrize(
    "path",
    ["/admin/stats", "/admin/reports", "/admin/users", "/admin/audit-logs"],
)
async def test_admin_routes_reject_regular_users(
    client: AsyncClient, user: dict, path: str
):
    assert (await client.get(path, headers=user["headers"])).status_code == 403


async def test_admin_can_read_the_dashboard(client: AsyncClient, db, user: dict):
    """Promote a user directly in the database, then exercise the admin API."""
    from sqlalchemy import select

    from app.models.user import User, UserRole

    admin = await register_user(client)
    result = await db.execute(
        select(User).where(User.username == admin["payload"]["username"])
    )
    account = result.scalar_one()
    account.role = UserRole.admin
    await db.commit()

    stats = await client.get("/admin/stats", headers=admin["headers"])
    assert stats.status_code == 200
    body = stats.json()
    assert {"users", "problems", "teams", "projects", "engagement", "moderation"} <= set(body)
    assert body["users"]["total"] >= 1

    users = await client.get("/admin/users", headers=admin["headers"])
    assert users.status_code == 200
    # The admin user listing must never leak password hashes.
    assert all("hashed_password" not in item for item in users.json()["items"])

    audit = await client.get("/admin/audit-logs", headers=admin["headers"])
    assert audit.status_code == 200
    # Registration is an audited action, so the log is not empty.
    assert audit.json()["total"] > 0


async def test_admin_cannot_suspend_themselves(client: AsyncClient, db):
    from sqlalchemy import select

    from app.models.user import User, UserRole

    admin = await register_user(client)
    result = await db.execute(
        select(User).where(User.username == admin["payload"]["username"])
    )
    account = result.scalar_one()
    account.role = UserRole.admin
    await db.commit()
    admin_id = str(account.id)

    response = await client.post(
        f"/admin/users/{admin_id}/suspend",
        headers=admin["headers"],
        json={"reason": "Testing self-suspension."},
    )
    assert response.status_code == 400


async def test_suspended_user_cannot_authenticate(client: AsyncClient, db):
    from sqlalchemy import select

    from app.models.user import User, UserRole

    admin = await register_user(client)
    victim = await register_user(client)

    result = await db.execute(
        select(User).where(User.username == admin["payload"]["username"])
    )
    account = result.scalar_one()
    account.role = UserRole.admin
    await db.commit()

    victim_profile = (await client.get("/users/me", headers=victim["headers"])).json()

    suspended = await client.post(
        f"/admin/users/{victim_profile['id']}/suspend",
        headers=admin["headers"],
        json={"reason": "Repeated spam."},
    )
    assert suspended.status_code == 200

    # Existing tokens stop working, and so does a fresh login.
    assert (await client.get("/users/me", headers=victim["headers"])).status_code == 403
    login = await client.post(
        "/auth/login",
        json={
            "email": victim["payload"]["email"],
            "password": victim["payload"]["password"],
        },
    )
    assert login.status_code == 401


# -- INPUT SAFETY -----------------------------------------------
@pytest.mark.parametrize(
    "url", ["javascript:alert(1)", "data:text/html,<script>x</script>", "vbscript:msgbox"]
)
async def test_dangerous_profile_links_are_rejected(
    client: AsyncClient, user: dict, url: str
):
    response = await client.patch(
        "/users/me", headers=user["headers"], json={"github_url": url}
    )
    assert response.status_code == 422


async def test_bare_hostname_is_upgraded_to_https(client: AsyncClient, user: dict):
    response = await client.patch(
        "/users/me", headers=user["headers"], json={"github_url": "github.com/someone"}
    )
    assert response.status_code == 200
    assert response.json()["github_url"] == "https://github.com/someone"


async def test_html_in_free_text_is_stored_verbatim(client: AsyncClient, user: dict):
    """The API stores exactly what was sent; React escapes it on render."""
    payload = "<script>alert('xss')</script> hello"
    response = await client.patch("/users/me", headers=user["headers"], json={"bio": payload})
    assert response.status_code == 200
    assert response.json()["bio"] == payload


async def test_oversized_field_is_rejected(client: AsyncClient, user: dict):
    response = await client.patch(
        "/users/me", headers=user["headers"], json={"bio": "x" * 5000}
    )
    assert response.status_code == 422
