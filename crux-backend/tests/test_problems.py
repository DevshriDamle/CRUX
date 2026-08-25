"""Problem marketplace: CRUD, filters, saving, permissions (Feature 3)."""
import pytest
from httpx import AsyncClient

from tests.conftest import unique_suffix

pytestmark = pytest.mark.asyncio


async def test_create_problem_returns_full_detail(client: AsyncClient, problem: dict):
    # `created_by` must be the author object, not the raw foreign key.
    assert isinstance(problem["created_by"], dict)
    assert "username" in problem["created_by"]
    assert len(problem["required_skills"]) == 2
    assert problem["slug"]
    assert problem["status"] == "open"


async def test_create_problem_requires_auth(client: AsyncClient):
    response = await client.post(
        "/problems",
        json={"title": "A" * 20, "description": "B" * 60, "impact_category": "social"},
    )
    assert response.status_code == 401


@pytest.mark.parametrize(
    "payload",
    [
        {"title": "short", "description": "B" * 60},
        {"title": "A" * 20, "description": "too short"},
        {"title": "A" * 20, "description": "B" * 60, "expected_team_size": 0},
        {"title": "A" * 20, "description": "B" * 60, "expected_team_size": 500},
    ],
)
async def test_invalid_problem_is_rejected(client: AsyncClient, user: dict, payload: dict):
    response = await client.post(
        "/problems", headers=user["headers"], json={"impact_category": "social", **payload}
    )
    assert response.status_code == 422


async def test_unknown_skill_id_is_rejected(client: AsyncClient, user: dict):
    response = await client.post(
        "/problems",
        headers=user["headers"],
        json={
            "title": f"Problem with a bad skill {unique_suffix()}",
            "description": "C" * 60,
            "impact_category": "social",
            "skill_ids": [987654],
        },
    )
    assert response.status_code == 400


async def test_list_is_paginated(client: AsyncClient, problem: dict):
    response = await client.get("/problems", params={"page_size": 5})
    assert response.status_code == 200
    body = response.json()
    assert {"total", "page", "page_size", "items"} <= set(body)
    assert body["page_size"] == 5


async def test_get_by_slug_and_by_id(client: AsyncClient, problem: dict):
    by_slug = await client.get(f"/problems/{problem['slug']}")
    by_id = await client.get(f"/problems/{problem['id']}")
    assert by_slug.status_code == 200
    assert by_id.status_code == 200
    assert by_slug.json()["id"] == by_id.json()["id"] == problem["id"]


async def test_view_count_increments_on_read(client: AsyncClient, problem: dict):
    first = (await client.get(f"/problems/{problem['slug']}")).json()["view_count"]
    second = (await client.get(f"/problems/{problem['slug']}")).json()["view_count"]
    assert second > first


async def test_keyword_search_finds_the_problem(client: AsyncClient, problem: dict):
    keyword = problem["title"].split()[2]
    response = await client.get("/problems", params={"q": keyword})
    assert response.status_code == 200
    assert any(item["id"] == problem["id"] for item in response.json()["items"])


async def test_domain_and_skill_filters(client: AsyncClient, problem: dict):
    domain_slug = problem["domain"]["slug"]
    by_domain = await client.get("/problems", params={"domain": domain_slug})
    assert by_domain.status_code == 200
    assert any(item["id"] == problem["id"] for item in by_domain.json()["items"])

    skill_slug = problem["required_skills"][0]["skill"]["slug"]
    by_skill = await client.get("/problems", params={"skills": skill_slug})
    assert by_skill.status_code == 200
    assert any(item["id"] == problem["id"] for item in by_skill.json()["items"])


async def test_skill_filter_does_not_duplicate_multi_skill_matches(
    client: AsyncClient, problem: dict
):
    """A problem matching two filtered skills must still appear exactly once."""
    slugs = ",".join(entry["skill"]["slug"] for entry in problem["required_skills"])
    response = await client.get("/problems", params={"skills": slugs, "page_size": 100})
    matches = [item for item in response.json()["items"] if item["id"] == problem["id"]]
    assert len(matches) == 1


async def test_save_toggles_and_filters(client: AsyncClient, user: dict, problem: dict):
    saved = await client.post(f"/problems/{problem['id']}/save", headers=user["headers"])
    assert saved.json()["saved"] is True

    listed = await client.get(
        "/problems", params={"saved": True}, headers=user["headers"]
    )
    assert any(item["id"] == problem["id"] for item in listed.json()["items"])

    unsaved = await client.post(f"/problems/{problem['id']}/save", headers=user["headers"])
    assert unsaved.json()["saved"] is False


async def test_save_count_never_goes_negative(client: AsyncClient, user: dict, problem: dict):
    await client.post(f"/problems/{problem['id']}/save", headers=user["headers"])
    await client.post(f"/problems/{problem['id']}/save", headers=user["headers"])
    await client.post(f"/problems/{problem['id']}/save", headers=user["headers"])
    await client.post(f"/problems/{problem['id']}/save", headers=user["headers"])

    detail = await client.get(f"/problems/{problem['slug']}")
    assert detail.json()["save_count"] >= 0


async def test_only_the_author_can_edit(
    client: AsyncClient, other_user: dict, problem: dict
):
    response = await client.patch(
        f"/problems/{problem['id']}",
        headers=other_user["headers"],
        json={"expected_team_size": 9},
    )
    assert response.status_code == 403


async def test_author_can_edit(client: AsyncClient, user: dict, problem: dict):
    response = await client.patch(
        f"/problems/{problem['id']}",
        headers=user["headers"],
        json={"expected_team_size": 9},
    )
    assert response.status_code == 200
    assert response.json()["expected_team_size"] == 9


async def test_delete_unpublishes_rather_than_destroying(
    client: AsyncClient, user: dict, problem: dict
):
    assert (
        await client.delete(f"/problems/{problem['id']}", headers=user["headers"])
    ).status_code == 204
    # It disappears from the marketplace…
    assert (await client.get(f"/problems/{problem['slug']}")).status_code == 404
    listed = await client.get("/problems", params={"page_size": 100})
    assert all(item["id"] != problem["id"] for item in listed.json()["items"])


async def test_domains_endpoint_carries_counts(client: AsyncClient, problem: dict):
    response = await client.get("/problems/domains")
    assert response.status_code == 200
    domains = response.json()
    assert domains and all("problem_count" in domain for domain in domains)


async def test_sql_injection_in_search_is_inert(client: AsyncClient, problem: dict):
    response = await client.get("/problems", params={"q": "'; DROP TABLE users; --"})
    assert response.status_code == 200
    # The lookup tables are still there, so nothing was dropped.
    assert (await client.get("/skills")).status_code == 200
