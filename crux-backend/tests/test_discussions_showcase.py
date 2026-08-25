"""Discussions (Feature 6), Showcase (Feature 7) and reputation (Feature 8)."""
import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.asyncio


# -- DISCUSSIONS ------------------------------------------------
async def test_discussion_with_opening_post(client: AsyncClient, user: dict, problem: dict):
    created = await client.post(
        f"/problems/{problem['slug']}/discussions",
        headers=user["headers"],
        json={
            "title": "Which architecture should we start with?",
            "category": "question",
            "body": "Leaning towards something small enough to quantise.",
        },
    )
    assert created.status_code == 201
    discussion = created.json()
    assert discussion["category"] == "question"

    listed = await client.get(f"/problems/{problem['slug']}/discussions")
    assert listed.json()["total"] == 1
    # The opening post counts as the first comment.
    assert listed.json()["items"][0]["comment_count"] == 1


async def test_discussion_category_is_validated(
    client: AsyncClient, user: dict, problem: dict
):
    response = await client.post(
        f"/problems/{problem['slug']}/discussions",
        headers=user["headers"],
        json={"title": "A valid enough title", "category": "not-a-category"},
    )
    assert response.status_code == 422


async def test_comments_nest_into_a_tree(
    client: AsyncClient, user: dict, other_user: dict, problem: dict
):
    discussion = (
        await client.post(
            f"/problems/{problem['slug']}/discussions",
            headers=user["headers"],
            json={"title": "Threading test discussion", "category": "general"},
        )
    ).json()

    parent = (
        await client.post(
            f"/discussions/{discussion['id']}/comments",
            headers=other_user["headers"],
            json={"body": "Top-level thought."},
        )
    ).json()

    reply = await client.post(
        f"/discussions/{discussion['id']}/comments",
        headers=user["headers"],
        json={"body": "A reply to that.", "parent_id": parent["id"]},
    )
    assert reply.status_code == 201

    detail = await client.get(f"/discussions/{discussion['id']}")
    roots = detail.json()["comments"]
    assert len(roots) == 1
    assert len(roots[0]["replies"]) == 1


async def test_upvote_toggles_and_self_upvote_is_blocked(
    client: AsyncClient, user: dict, other_user: dict, problem: dict
):
    discussion = (
        await client.post(
            f"/problems/{problem['slug']}/discussions",
            headers=user["headers"],
            json={"title": "Upvote behaviour discussion", "category": "idea"},
        )
    ).json()

    comment = (
        await client.post(
            f"/discussions/{discussion['id']}/comments",
            headers=other_user["headers"],
            json={"body": "Worth upvoting."},
        )
    ).json()

    up = await client.post(f"/comments/{comment['id']}/upvote", headers=user["headers"])
    assert up.json() == {"upvoted": True, "upvotes": 1}

    down = await client.post(f"/comments/{comment['id']}/upvote", headers=user["headers"])
    assert down.json() == {"upvoted": False, "upvotes": 0}

    own = await client.post(f"/comments/{comment['id']}/upvote", headers=other_user["headers"])
    assert own.status_code == 400


async def test_locking_a_discussion_blocks_new_comments(
    client: AsyncClient, user: dict, other_user: dict, problem: dict
):
    discussion = (
        await client.post(
            f"/problems/{problem['slug']}/discussions",
            headers=user["headers"],
            json={"title": "Discussion that will be locked", "category": "general"},
        )
    ).json()

    # Only the problem author (or a moderator) may lock.
    assert (
        await client.patch(
            f"/discussions/{discussion['id']}",
            headers=other_user["headers"],
            json={"is_locked": True},
        )
    ).status_code == 403

    assert (
        await client.patch(
            f"/discussions/{discussion['id']}",
            headers=user["headers"],
            json={"is_locked": True},
        )
    ).status_code == 200

    blocked = await client.post(
        f"/discussions/{discussion['id']}/comments",
        headers=other_user["headers"],
        json={"body": "Still talking."},
    )
    assert blocked.status_code == 403


async def test_comment_delete_is_soft(
    client: AsyncClient, user: dict, problem: dict
):
    discussion = (
        await client.post(
            f"/problems/{problem['slug']}/discussions",
            headers=user["headers"],
            json={"title": "Soft delete behaviour", "category": "general"},
        )
    ).json()
    comment = (
        await client.post(
            f"/discussions/{discussion['id']}/comments",
            headers=user["headers"],
            json={"body": "This will be removed."},
        )
    ).json()

    assert (
        await client.delete(f"/comments/{comment['id']}", headers=user["headers"])
    ).status_code == 204

    detail = await client.get(f"/discussions/{discussion['id']}")
    remaining = detail.json()["comments"]
    assert len(remaining) == 1
    assert remaining[0]["is_deleted"] is True


# -- SHOWCASE ---------------------------------------------------
async def test_showcase_publish_completes_the_problem_and_pays_reputation(
    client: AsyncClient, user: dict, problem: dict, team: dict
):
    before = (await client.get("/users/me/reputation", headers=user["headers"])).json()

    created = await client.post(
        f"/showcases/team/{team['slug']}",
        headers=user["headers"],
        json={
            "title": "The thing we actually shipped",
            "description": "A description long enough to satisfy validation rules.",
            "github_url": "github.com/team/project",
            "impact_metrics": {"users_reached": 1200},
            "is_published": True,
        },
    )
    assert created.status_code == 201
    showcase = created.json()
    # Bare hostnames are normalised to https.
    assert showcase["github_url"].startswith("https://")
    assert showcase["team"] is not None
    assert showcase["problem"] is not None

    detail = await client.get(f"/problems/{problem['slug']}")
    assert detail.json()["status"] == "completed"

    after = (await client.get("/users/me/reputation", headers=user["headers"])).json()
    assert after["score"] > before["score"]


async def test_one_showcase_per_team(client: AsyncClient, user: dict, team: dict):
    payload = {
        "title": "First showcase entry",
        "description": "A description long enough to satisfy validation rules.",
    }
    assert (
        await client.post(
            f"/showcases/team/{team['slug']}", headers=user["headers"], json=payload
        )
    ).status_code == 201
    assert (
        await client.post(
            f"/showcases/team/{team['slug']}", headers=user["headers"], json=payload
        )
    ).status_code == 409


async def test_only_the_leader_can_publish(
    client: AsyncClient, other_user: dict, team: dict
):
    response = await client.post(
        f"/showcases/team/{team['slug']}",
        headers=other_user["headers"],
        json={
            "title": "Not my team to publish",
            "description": "A description long enough to satisfy validation rules.",
        },
    )
    assert response.status_code == 403


async def test_draft_showcase_is_hidden_from_the_public_list(
    client: AsyncClient, user: dict, other_user: dict, team: dict
):
    draft = (
        await client.post(
            f"/showcases/team/{team['slug']}",
            headers=user["headers"],
            json={
                "title": "An unpublished draft",
                "description": "A description long enough to satisfy validation rules.",
                "is_published": False,
            },
        )
    ).json()

    listed = await client.get("/showcases", params={"page_size": 100})
    assert all(item["id"] != draft["id"] for item in listed.json()["items"])

    # A non-member cannot read it directly either.
    assert (
        await client.get(f"/showcases/{draft['id']}", headers=other_user["headers"])
    ).status_code == 404


async def test_dangerous_urls_are_rejected(client: AsyncClient, user: dict, team: dict):
    response = await client.post(
        f"/showcases/team/{team['slug']}",
        headers=user["headers"],
        json={
            "title": "Trying a javascript URL",
            "description": "A description long enough to satisfy validation rules.",
            "demo_url": "javascript:alert(1)",
        },
    )
    assert response.status_code == 422


# -- REPUTATION -------------------------------------------------
async def test_posting_a_problem_awards_reputation_and_a_badge(
    client: AsyncClient, user: dict, problem: dict
):
    summary = await client.get("/users/me/reputation", headers=user["headers"])
    assert summary.status_code == 200
    body = summary.json()
    assert body["score"] > 0
    assert body["level"] in {
        "explorer", "collaborator", "builder", "innovator", "impact_leader"
    }
    assert "problem_posted" in body["breakdown"]
    assert any(badge["slug"] == "problem-poster" for badge in body["badges"])


async def test_peer_review_flow(
    client: AsyncClient, user: dict, other_user: dict, team: dict
):
    # Put the reviewee on the team first.
    await client.post(f"/teams/{team['slug']}/join", headers=other_user["headers"], json={})
    pending = await client.get(f"/teams/{team['slug']}/requests", headers=user["headers"])
    await client.patch(
        f"/teams/requests/{pending.json()[0]['id']}",
        headers=user["headers"],
        json={"status": "accepted"},
    )

    reviewee = (await client.get("/users/me", headers=other_user["headers"])).json()

    review = await client.post(
        f"/teams/{team['slug']}/reviews",
        headers=user["headers"],
        json={"reviewee_id": reviewee["id"], "rating": 5, "comment": "Excellent work."},
    )
    assert review.status_code == 201

    duplicate = await client.post(
        f"/teams/{team['slug']}/reviews",
        headers=user["headers"],
        json={"reviewee_id": reviewee["id"], "rating": 4},
    )
    assert duplicate.status_code == 409

    received = await client.get("/users/me/reviews", headers=other_user["headers"])
    assert len(received.json()) == 1


async def test_cannot_review_yourself(client: AsyncClient, user: dict, team: dict):
    me = (await client.get("/users/me", headers=user["headers"])).json()
    response = await client.post(
        f"/teams/{team['slug']}/reviews",
        headers=user["headers"],
        json={"reviewee_id": me["id"], "rating": 5},
    )
    assert response.status_code == 400


@pytest.mark.parametrize("rating", [0, 6, -1])
async def test_review_rating_is_bounded(
    client: AsyncClient, user: dict, other_user: dict, team: dict, rating: int
):
    reviewee = (await client.get("/users/me", headers=other_user["headers"])).json()
    response = await client.post(
        f"/teams/{team['slug']}/reviews",
        headers=user["headers"],
        json={"reviewee_id": reviewee["id"], "rating": rating},
    )
    assert response.status_code == 422
