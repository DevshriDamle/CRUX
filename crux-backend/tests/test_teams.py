"""Team formation and workspace (Features 4 & 5)."""
import pytest
from httpx import AsyncClient

from tests.conftest import register_user, unique_suffix

pytestmark = pytest.mark.asyncio


# -- FORMATION --------------------------------------------------
async def test_creator_becomes_leader(client: AsyncClient, team: dict):
    assert any(member["role"] == "leader" for member in team["members"])
    assert team["my_role"] == "leader"
    assert team["member_count"] == 1


async def test_team_resolves_by_slug_and_by_id(client: AsyncClient, user: dict, team: dict):
    by_slug = await client.get(f"/teams/{team['slug']}", headers=user["headers"])
    by_id = await client.get(f"/teams/{team['id']}", headers=user["headers"])
    assert by_slug.status_code == 200
    assert by_id.status_code == 200
    assert by_slug.json()["id"] == by_id.json()["id"]


async def test_creating_a_second_team_on_the_same_problem_is_blocked(
    client: AsyncClient, user: dict, problem: dict, team: dict
):
    response = await client.post(
        "/teams",
        headers=user["headers"],
        json={"problem_id": problem["id"], "name": f"Rival {unique_suffix()}"},
    )
    assert response.status_code == 409


async def test_forming_a_team_moves_the_problem_to_forming(
    client: AsyncClient, problem: dict, team: dict
):
    detail = await client.get(f"/problems/{problem['slug']}")
    assert detail.json()["status"] in ("forming", "in_progress")


async def test_join_request_flow(
    client: AsyncClient, user: dict, other_user: dict, team: dict
):
    requested = await client.post(
        f"/teams/{team['slug']}/join",
        headers=other_user["headers"],
        json={"message": "I can help with the backend."},
    )
    assert requested.status_code == 201

    duplicate = await client.post(
        f"/teams/{team['slug']}/join", headers=other_user["headers"], json={}
    )
    assert duplicate.status_code == 409

    # Only the leader may see or review requests.
    assert (
        await client.get(f"/teams/{team['slug']}/requests", headers=other_user["headers"])
    ).status_code == 403

    pending = await client.get(f"/teams/{team['slug']}/requests", headers=user["headers"])
    assert pending.status_code == 200
    assert len(pending.json()) == 1
    request_id = pending.json()[0]["id"]

    accepted = await client.patch(
        f"/teams/requests/{request_id}",
        headers=user["headers"],
        json={"status": "accepted"},
    )
    assert accepted.status_code == 200

    refreshed = await client.get(f"/teams/{team['slug']}", headers=user["headers"])
    assert refreshed.json()["member_count"] == 2


async def test_review_request_rejects_invalid_status(
    client: AsyncClient, user: dict, other_user: dict, team: dict
):
    await client.post(f"/teams/{team['slug']}/join", headers=other_user["headers"], json={})
    pending = await client.get(f"/teams/{team['slug']}/requests", headers=user["headers"])
    request_id = pending.json()[0]["id"]

    response = await client.patch(
        f"/teams/requests/{request_id}",
        headers=user["headers"],
        json={"status": "pending"},
    )
    assert response.status_code == 422


async def test_invite_flow(client: AsyncClient, user: dict, other_user: dict, team: dict):
    invited = await client.post(
        f"/teams/{team['slug']}/invites",
        headers=user["headers"],
        json={"username": other_user["payload"]["username"], "role": "mentor"},
    )
    assert invited.status_code == 201
    invite_id = invited.json()["id"]

    listed = await client.get("/teams/invites", headers=other_user["headers"])
    assert any(invite["id"] == invite_id for invite in listed.json())

    # Someone else cannot accept an invite addressed to another person.
    third = await register_user(client)
    assert (
        await client.patch(
            f"/teams/invites/{invite_id}",
            headers=third["headers"],
            json={"action": "accept"},
        )
    ).status_code == 403

    accepted = await client.patch(
        f"/teams/invites/{invite_id}",
        headers=other_user["headers"],
        json={"action": "accept"},
    )
    assert accepted.status_code == 200

    refreshed = await client.get(f"/teams/{team['slug']}", headers=user["headers"])
    roles = {member["user"]["username"]: member["role"] for member in refreshed.json()["members"]}
    assert roles[other_user["payload"]["username"]] == "mentor"


async def test_only_the_leader_can_invite(
    client: AsyncClient, other_user: dict, team: dict
):
    response = await client.post(
        f"/teams/{team['slug']}/invites",
        headers=other_user["headers"],
        json={"username": other_user["payload"]["username"]},
    )
    assert response.status_code == 403


async def test_the_last_leader_cannot_leave(client: AsyncClient, user: dict, team: dict):
    me = (await client.get("/users/me", headers=user["headers"])).json()
    response = await client.delete(
        f"/teams/{team['slug']}/members/{me['id']}", headers=user["headers"]
    )
    assert response.status_code == 400


# -- WORKSPACE --------------------------------------------------
async def test_board_starts_empty_with_four_columns(
    client: AsyncClient, user: dict, team: dict
):
    response = await client.get(f"/teams/{team['slug']}/board", headers=user["headers"])
    assert response.status_code == 200
    board = response.json()
    assert set(board) == {"backlog", "in_progress", "in_review", "done"}
    assert all(len(column) == 0 for column in board.values())


async def test_non_member_cannot_see_the_board(
    client: AsyncClient, other_user: dict, team: dict
):
    response = await client.get(f"/teams/{team['slug']}/board", headers=other_user["headers"])
    assert response.status_code == 403


async def test_task_lifecycle(client: AsyncClient, user: dict, team: dict):
    me = (await client.get("/users/me", headers=user["headers"])).json()

    created = await client.post(
        f"/teams/{team['slug']}/tasks",
        headers=user["headers"],
        json={
            "title": "Write the ingestion pipeline",
            "status": "in_progress",
            "priority": "high",
            "assignee_ids": [me["id"]],
        },
    )
    assert created.status_code == 201
    task = created.json()
    assert len(task["assignees"]) == 1
    assert task["assignees"][0]["username"] == me["username"]
    assert task["creator"]["id"] == me["id"]

    board = (await client.get(f"/teams/{team['slug']}/board", headers=user["headers"])).json()
    assert len(board["in_progress"]) == 1

    done = await client.patch(
        f"/teams/tasks/{task['id']}", headers=user["headers"], json={"status": "done"}
    )
    assert done.status_code == 200
    assert done.json()["progress_pct"] == 100

    stats = (await client.get(f"/teams/{team['slug']}", headers=user["headers"])).json()
    assert stats["done_tasks"] == 1
    assert stats["progress_pct"] == 100

    assert (
        await client.delete(f"/teams/tasks/{task['id']}", headers=user["headers"])
    ).status_code == 204


async def test_tasks_cannot_be_assigned_to_non_members(
    client: AsyncClient, user: dict, other_user: dict, team: dict
):
    outsider = (await client.get("/users/me", headers=other_user["headers"])).json()
    response = await client.post(
        f"/teams/{team['slug']}/tasks",
        headers=user["headers"],
        json={"title": "Assign to an outsider", "assignee_ids": [outsider["id"]]},
    )
    assert response.status_code == 400


async def test_milestone_toggle(client: AsyncClient, user: dict, team: dict):
    created = await client.post(
        f"/teams/{team['slug']}/milestones",
        headers=user["headers"],
        json={"title": "Ship the first prototype"},
    )
    assert created.status_code == 201
    milestone_id = created.json()["id"]
    assert created.json()["is_complete"] is False

    toggled = await client.post(
        f"/teams/milestones/{milestone_id}/toggle", headers=user["headers"]
    )
    assert toggled.json()["is_complete"] is True


async def test_notes_crud(client: AsyncClient, user: dict, team: dict):
    created = await client.post(
        f"/teams/{team['slug']}/notes",
        headers=user["headers"],
        json={"title": "Model notes", "content": "Baseline results."},
    )
    assert created.status_code == 201
    note = created.json()
    assert note["author"] is not None

    updated = await client.patch(
        f"/teams/notes/{note['id']}",
        headers=user["headers"],
        json={"content": "Updated results."},
    )
    assert updated.json()["content"] == "Updated results."

    listed = await client.get(f"/teams/{team['slug']}/notes", headers=user["headers"])
    assert len(listed.json()) == 1

    assert (
        await client.delete(f"/teams/notes/{note['id']}", headers=user["headers"])
    ).status_code == 204


async def test_default_channels_exist_and_chat_works(
    client: AsyncClient, user: dict, team: dict
):
    channels = await client.get(f"/teams/{team['slug']}/channels", headers=user["headers"])
    assert channels.status_code == 200
    assert len(channels.json()) >= 2
    channel_id = channels.json()[0]["id"]

    sent = await client.post(
        f"/teams/channels/{channel_id}/messages",
        headers=user["headers"],
        json={"content": "Kickoff at 10am."},
    )
    assert sent.status_code == 201
    assert sent.json()["sender"] is not None

    messages = await client.get(
        f"/teams/channels/{channel_id}/messages", headers=user["headers"]
    )
    assert len(messages.json()) == 1


async def test_blank_message_is_rejected(client: AsyncClient, user: dict, team: dict):
    channels = await client.get(f"/teams/{team['slug']}/channels", headers=user["headers"])
    channel_id = channels.json()[0]["id"]
    response = await client.post(
        f"/teams/channels/{channel_id}/messages",
        headers=user["headers"],
        json={"content": "   "},
    )
    assert response.status_code == 422


async def test_mention_notifies_the_teammate(
    client: AsyncClient, user: dict, other_user: dict, team: dict
):
    # Get the second person onto the team first.
    await client.post(f"/teams/{team['slug']}/join", headers=other_user["headers"], json={})
    pending = await client.get(f"/teams/{team['slug']}/requests", headers=user["headers"])
    await client.patch(
        f"/teams/requests/{pending.json()[0]['id']}",
        headers=user["headers"],
        json={"status": "accepted"},
    )

    channels = await client.get(f"/teams/{team['slug']}/channels", headers=user["headers"])
    channel_id = channels.json()[0]["id"]
    await client.post(
        f"/teams/channels/{channel_id}/messages",
        headers=user["headers"],
        json={"content": f"@{other_user['payload']['username']} can you take this?"},
    )

    notifications = await client.get(
        "/notifications", params={"unread_only": True}, headers=other_user["headers"]
    )
    assert any("mentioned you" in item["title"] for item in notifications.json()["items"])
