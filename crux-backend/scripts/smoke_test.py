"""
CRUX — End-to-end API smoke test.

Exercises every feature area against a running server:

    auth -> profile -> problem -> team -> workspace -> discussion
         -> showcase -> matching -> reputation -> moderation

Run with the API up:

    python scripts/smoke_test.py [--base-url http://localhost:8000]
"""
from __future__ import annotations

import argparse
import sys
import uuid
from typing import Any, Optional

import httpx

# Windows consoles default to cp1252; API payloads contain emoji.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PASS, FAIL = "PASS", "FAIL"
results: list[tuple[str, str, str]] = []


def check(name: str, condition: bool, detail: str = "") -> bool:
    results.append((PASS if condition else FAIL, name, detail))
    marker = "[ok]" if condition else "[XX]"
    print(f"  {marker} {name}" + (f"  -> {detail}" if detail and not condition else ""))
    return condition


class Api:
    def __init__(self, base_url: str):
        self.client = httpx.Client(base_url=f"{base_url}/api/v1", timeout=30)
        self.base_url = base_url
        self.token: Optional[str] = None

    def headers(self) -> dict:
        return {"Authorization": f"Bearer {self.token}"} if self.token else {}

    def request(self, method: str, path: str, **kwargs) -> httpx.Response:
        # Session token first, so an explicitly passed header still wins.
        headers = {**self.headers(), **(kwargs.pop("headers", None) or {})}
        return self.client.request(method, path, headers=headers, **kwargs)

    def get(self, path, **kw):
        return self.request("GET", path, **kw)

    def post(self, path, **kw):
        return self.request("POST", path, **kw)

    def patch(self, path, **kw):
        return self.request("PATCH", path, **kw)

    def delete(self, path, **kw):
        return self.request("DELETE", path, **kw)


def body(response: httpx.Response) -> Any:
    try:
        return response.json()
    except Exception:
        return response.text[:200]


def err(response: httpx.Response) -> str:
    return f"HTTP {response.status_code}: {body(response)}"


def main(base_url: str) -> int:
    suffix = uuid.uuid4().hex[:8]
    api = Api(base_url)
    second = Api(base_url)

    print("\n=== HEALTH ===")
    r = httpx.get(f"{base_url}/health", timeout=10)
    check("GET /health", r.status_code == 200, err(r))
    r = httpx.get(f"{base_url}/health/ready", timeout=10)
    check("GET /health/ready", r.status_code == 200, err(r))

    print("\n=== AUTH (Feature 1) ===")
    r = api.get("/auth/config")
    check("GET /auth/config", r.status_code == 200, err(r))

    alice = {
        "email": f"alice{suffix}@example.com",
        "username": f"alice{suffix}",
        "full_name": "Alice Founder",
        "password": "CruxTest123",
    }
    r = api.post("/auth/register", json=alice)
    if not check("POST /auth/register", r.status_code == 201, err(r)):
        return summary()
    api.token = r.json()["access_token"]
    refresh_token = r.json()["refresh_token"]

    r = api.post("/auth/register", json=alice)
    check("duplicate email rejected", r.status_code == 409, err(r))

    r = api.post("/auth/register", json={**alice, "email": f"weak{suffix}@e.com",
                                         "username": f"weak{suffix}", "password": "password"})
    check("weak password rejected", r.status_code == 422, err(r))

    r = api.post("/auth/login", json={"email": alice["email"], "password": "WrongPass123"})
    check("bad password rejected", r.status_code == 401, err(r))

    r = api.post("/auth/login", json={"email": alice["email"].upper(), "password": alice["password"]})
    check("login is case-insensitive on email", r.status_code == 200, err(r))

    r = api.post("/auth/refresh", json={"refresh_token": refresh_token})
    check("POST /auth/refresh", r.status_code == 200, err(r))

    r = api.post("/auth/forgot-password", json={"email": "nobody-at-all@example.com"})
    check("forgot-password does not leak accounts", r.status_code == 202, err(r))

    r = httpx.get(f"{base_url}/api/v1/users/me", timeout=10)
    check("unauthenticated /users/me is 401", r.status_code == 401, err(r))

    bob = {
        "email": f"bob{suffix}@example.com",
        "username": f"bob{suffix}",
        "full_name": "Bob Builder",
        "password": "CruxTest123",
    }
    r = second.post("/auth/register", json=bob)
    check("second user registers", r.status_code == 201, err(r))
    second.token = r.json()["access_token"]

    print("\n=== PROFILE (Feature 2) ===")
    r = api.get("/users/me")
    check("GET /users/me", r.status_code == 200, err(r))
    me = r.json() if r.status_code == 200 else {}
    check("profile hides password hash", "hashed_password" not in me)
    check("profile exposes skills[]", isinstance(me.get("skills"), list))
    check("profile exposes badges[]", isinstance(me.get("badges"), list))
    check("profile exposes looking_for[]", isinstance(me.get("looking_for"), list))

    r = api.get("/skills")
    skills = r.json() if r.status_code == 200 else []
    check("GET /skills", r.status_code == 200 and len(skills) > 5, err(r))
    r = api.get("/interests")
    interests = r.json() if r.status_code == 200 else []
    check("GET /interests", r.status_code == 200 and len(interests) > 5, err(r))
    r = api.get("/enums")
    check("GET /enums", r.status_code == 200, err(r))

    r = api.patch("/users/me", json={
        "bio": "ML engineer working on food security.",
        "mission_statement": "Using AI and IoT to improve agricultural sustainability.",
        "location": "Mumbai, India",
        "availability": "part_time",
        "github_url": "github.com/alice",
    })
    check("PATCH /users/me", r.status_code == 200, err(r))
    check("bare URL normalised to https", (r.json().get("github_url") or "").startswith("https://"))

    ml = next((s for s in skills if s["slug"] == "machine-learning"), skills[0])
    iot = next((s for s in skills if s["slug"] == "iot-mqtt"), skills[1])
    r = api.patch("/users/me/skills", json={"skills": [
        {"skill_id": ml["id"], "level": "expert"},
        {"skill_id": iot["id"], "level": "intermediate"},
    ]})
    check("PATCH /users/me/skills", r.status_code == 200, err(r))
    check("skills echoed back", len(r.json().get("skills", [])) == 2)

    r = api.patch("/users/me/skills", json={"skills": [{"skill_id": 999999, "level": "expert"}]})
    check("unknown skill id rejected", r.status_code == 400, err(r))

    agri = next((i for i in interests if i["slug"] == "agriculture"), interests[0])
    r = api.patch("/users/me/interests", json={"interest_ids": [agri["id"], interests[1]["id"]]})
    check("PATCH /users/me/interests", r.status_code == 200, err(r))

    r = api.patch("/users/me/looking-for", json={"looking_for": ["hackathon_team", "startup_cofounder"]})
    check("PATCH /users/me/looking-for", r.status_code == 200, err(r))

    # Give Bob overlapping attributes so matching has something to find.
    second.patch("/users/me", json={"mission_statement": "IoT sensors for precision agriculture."})
    second.patch("/users/me/skills", json={"skills": [{"skill_id": iot["id"], "level": "advanced"}]})
    second.patch("/users/me/interests", json={"interest_ids": [agri["id"]]})

    r = api.get(f"/users/{alice['username']}")
    check("GET /users/{username}", r.status_code == 200, err(r))
    check("public profile hides email", "email" not in (r.json() if r.status_code == 200 else {}))

    r = api.get("/users", params={"q": "Bob"})
    check("GET /users directory", r.status_code == 200, err(r))

    print("\n=== PROBLEM MARKETPLACE (Feature 3) ===")
    r = api.get("/problems/domains")
    domains = r.json() if r.status_code == 200 else []
    check("GET /problems/domains", r.status_code == 200 and len(domains) > 0, err(r))
    agri_domain = next((d for d in domains if d["slug"] == "agriculture"), domains[0])

    problem_payload = {
        "title": f"AI-powered crop disease detection {suffix}",
        "description": (
            "Smallholder farmers lose up to 40 percent of yield to diseases they spot too late. "
            "We want to build an offline-first mobile tool that identifies leaf disease from a "
            "photo and recommends a treatment in the farmer's own language."
        ),
        "domain_id": agri_domain["id"],
        "impact_category": "social",
        "duration": "3_6_months",
        "expected_team_size": 5,
        "is_remote": True,
        "skill_ids": [ml["id"], iot["id"]],
    }
    r = api.post("/problems", json=problem_payload)
    if not check("POST /problems", r.status_code == 201, err(r)):
        return summary()
    problem = r.json()
    check("problem returns author object", isinstance(problem.get("created_by"), dict), str(problem.get("created_by")))
    check("problem returns required_skills", len(problem.get("required_skills", [])) == 2)
    check("problem has a slug", bool(problem.get("slug")))

    r = api.post("/problems", json={**problem_payload, "title": "short", "description": "too short"})
    check("invalid problem rejected", r.status_code == 422, err(r))

    r = api.get("/problems", params={"page_size": 10})
    check("GET /problems", r.status_code == 200, err(r))
    listing = r.json() if r.status_code == 200 else {}
    check("list is paginated", {"total", "page", "page_size", "items"} <= set(listing))

    r = api.get("/problems", params={"q": "crop disease"})
    check("problem keyword search", r.status_code == 200 and r.json()["total"] >= 1, err(r))
    r = api.get("/problems", params={"domain": agri_domain["slug"]})
    check("problem domain filter", r.status_code == 200 and r.json()["total"] >= 1, err(r))
    r = api.get("/problems", params={"skills": "machine-learning"})
    check("problem skill filter", r.status_code == 200 and r.json()["total"] >= 1, err(r))
    r = api.get("/problems", params={"impact": "social", "duration": "3_6_months"})
    check("problem impact/duration filter", r.status_code == 200, err(r))

    r = api.get(f"/problems/{problem['slug']}")
    check("GET /problems/{slug}", r.status_code == 200, err(r))
    check("view count increments", r.json().get("view_count", 0) >= 1)

    r = api.post(f"/problems/{problem['id']}/save")
    check("POST save problem", r.status_code == 200 and r.json()["saved"] is True, err(r))
    r = api.get("/problems", params={"saved": True})
    check("saved filter returns it", r.status_code == 200 and r.json()["total"] >= 1, err(r))
    r = api.post(f"/problems/{problem['id']}/save")
    check("save toggles off", r.status_code == 200 and r.json()["saved"] is False, err(r))

    r = second.patch(f"/problems/{problem['id']}", json={"title": "Hijacked title attempt here"})
    check("non-author cannot edit problem", r.status_code == 403, err(r))

    r = api.patch(f"/problems/{problem['id']}", json={"expected_team_size": 4})
    check("author can edit problem", r.status_code == 200, err(r))

    print("\n=== TEAM FORMATION (Feature 4) ===")
    r = api.post("/teams", json={
        "problem_id": problem["id"],
        "name": f"CropGuard AI {suffix}",
        "mission": "AI plus IoT for sustainable farming",
        "max_size": 5,
    })
    if not check("POST /teams", r.status_code == 201, err(r)):
        return summary()
    team = r.json()
    check("creator becomes leader", any(m["role"] == "leader" for m in team["members"]))
    check("team exposes my_role", team.get("my_role") == "leader")

    r = api.get(f"/teams/{team['slug']}")
    check("GET /teams/{slug} (slug routing)", r.status_code == 200, err(r))
    r = api.get(f"/teams/{team['id']}")
    check("GET /teams/{uuid} also works", r.status_code == 200, err(r))

    r = api.get(f"/problems/{problem['id']}/teams")
    check("GET /problems/{id}/teams", r.status_code == 200 and r.json()["total"] == 1, err(r))

    r = second.post(f"/teams/{team['slug']}/join", json={"message": "I build IoT sensors."})
    check("POST join request", r.status_code == 201, err(r))
    r = second.post(f"/teams/{team['slug']}/join", json={"message": "again"})
    check("duplicate join request rejected", r.status_code == 409, err(r))

    r = second.get(f"/teams/{team['slug']}/requests")
    check("non-leader cannot list requests", r.status_code == 403, err(r))

    r = api.get(f"/teams/{team['slug']}/requests")
    check("leader lists requests", r.status_code == 200 and len(r.json()) == 1, err(r))
    request_id = r.json()[0]["id"] if r.status_code == 200 and r.json() else None

    r = api.patch(f"/teams/requests/{request_id}", json={"status": "accepted"})
    check("leader accepts request", r.status_code == 200, err(r))

    r = api.get(f"/teams/{team['slug']}")
    check("member count is now 2", r.status_code == 200 and r.json()["member_count"] == 2, err(r))

    r = second.get("/teams/me")
    check("GET /teams/me shows the team", r.status_code == 200 and len(r.json()) == 1, err(r))

    charlie = {
        "email": f"charlie{suffix}@example.com",
        "username": f"charlie{suffix}",
        "full_name": "Charlie Mentor",
        "password": "CruxTest123",
    }
    third = Api(base_url)
    r = third.post("/auth/register", json=charlie)
    third.token = r.json()["access_token"] if r.status_code == 201 else None

    r = api.post(f"/teams/{team['slug']}/invites", json={
        "username": charlie["username"], "role": "mentor", "message": "Join as our mentor",
    })
    check("POST team invite", r.status_code == 201, err(r))
    invite_id = r.json()["id"] if r.status_code == 201 else None

    r = third.get("/teams/invites")
    check("invitee sees the invite", r.status_code == 200 and len(r.json()) == 1, err(r))

    r = second.patch(f"/teams/invites/{invite_id}", json={"action": "accept"})
    check("wrong user cannot accept invite", r.status_code == 403, err(r))

    r = third.patch(f"/teams/invites/{invite_id}", json={"action": "accept"})
    check("invitee accepts invite", r.status_code == 200, err(r))

    r = api.get(f"/teams/{team['slug']}")
    charlie_id = next(
        (m["user"]["id"] for m in r.json()["members"] if m["user"]["username"] == charlie["username"]),
        None,
    )
    check("mentor joined the team", charlie_id is not None)

    print("\n=== TEAM WORKSPACE (Feature 5) ===")
    r = api.post(f"/teams/{team['slug']}/milestones", json={
        "title": "Ship the v1 model", "description": "80 percent accuracy on the holdout set",
    })
    check("POST milestone", r.status_code == 201, err(r))
    milestone_id = r.json()["id"] if r.status_code == 201 else None

    r = api.get(f"/teams/{team['slug']}/milestones")
    check("GET milestones", r.status_code == 200 and len(r.json()) == 1, err(r))

    bob_id = next(
        (m["user"]["id"] for m in api.get(f"/teams/{team['slug']}").json()["members"]
         if m["user"]["username"] == bob["username"]),
        None,
    )
    r = api.post(f"/teams/{team['slug']}/tasks", json={
        "title": "Collect and annotate the leaf dataset",
        "description": "Target 5k labelled images",
        "status": "in_progress",
        "priority": "high",
        "milestone_id": milestone_id,
        "assignee_ids": [bob_id],
    })
    check("POST task with assignee", r.status_code == 201, err(r))
    task = r.json() if r.status_code == 201 else {}
    check("task returns assignees as users", len(task.get("assignees", [])) == 1
          and "username" in task["assignees"][0])
    check("task returns creator", isinstance(task.get("creator"), dict))

    outsider = Api(base_url)
    r = outsider.post("/auth/register", json={
        "email": f"out{suffix}@example.com", "username": f"out{suffix}",
        "full_name": "Outside Person", "password": "CruxTest123",
    })
    outsider.token = r.json()["access_token"]
    outsider_uid = outsider.get("/users/me").json()["id"]
    r = api.post(f"/teams/{team['slug']}/tasks", json={
        "title": "Assign to a non-member", "assignee_ids": [outsider_uid],
    })
    check("cannot assign a task to a non-member", r.status_code == 400, err(r))

    r = api.get(f"/teams/{team['slug']}/board")
    check("GET board", r.status_code == 200, err(r))
    board = r.json() if r.status_code == 200 else {}
    check("board has four columns", {"backlog", "in_progress", "in_review", "done"} == set(board))
    check("task appears in in_progress", len(board.get("in_progress", [])) == 1)

    r = outsider.get(f"/teams/{team['slug']}/board")
    check("non-member cannot see board", r.status_code == 403, err(r))

    r = api.patch(f"/teams/tasks/{task['id']}", json={"status": "done"})
    check("PATCH task to done", r.status_code == 200, err(r))
    check("progress set to 100 on done", r.json().get("progress_pct") == 100)

    r = api.get(f"/teams/{team['slug']}")
    check("team progress reflects done task", r.json().get("progress_pct") == 100, str(r.json().get("progress_pct")))

    r = api.post(f"/teams/milestones/{milestone_id}/toggle")
    check("toggle milestone complete", r.status_code == 200 and r.json()["is_complete"] is True, err(r))

    r = api.post(f"/teams/{team['slug']}/notes", json={"title": "Model notes", "content": "YOLOv8n baseline."})
    check("POST note", r.status_code == 201, err(r))
    note_id = r.json()["id"] if r.status_code == 201 else None
    check("note returns author", isinstance(r.json().get("author"), dict))

    r = api.patch(f"/teams/notes/{note_id}", json={"content": "Updated: switched to EfficientNet."})
    check("PATCH note", r.status_code == 200, err(r))

    r = api.get(f"/teams/{team['slug']}/notes")
    check("GET notes", r.status_code == 200 and len(r.json()) == 1, err(r))

    r = api.get(f"/teams/{team['slug']}/channels")
    check("GET channels (defaults created)", r.status_code == 200 and len(r.json()) >= 2, err(r))
    channel_id = r.json()[0]["id"] if r.status_code == 200 else None

    r = api.post(f"/teams/channels/{channel_id}/messages", json={
        "content": f"Kickoff at 10am @{bob['username']}",
    })
    check("POST chat message", r.status_code == 201, err(r))
    check("message returns sender", isinstance(r.json().get("sender"), dict))

    r = api.get(f"/teams/channels/{channel_id}/messages")
    check("GET chat messages", r.status_code == 200 and len(r.json()) == 1, err(r))

    r = second.get("/notifications", params={"unread_only": True})
    check("mention created a notification",
          r.status_code == 200 and any("mentioned you" in n["title"] for n in r.json()["items"]),
          err(r))

    r = api.get(f"/teams/{team['slug']}/files")
    check("GET team files", r.status_code == 200, err(r))

    print("\n=== DISCUSSIONS (Feature 6) ===")
    r = api.post(f"/problems/{problem['slug']}/discussions", json={
        "title": "Which model architecture should we start with?",
        "category": "question",
        "body": "Leaning towards a small CNN we can quantise for offline inference.",
    })
    check("POST discussion", r.status_code == 201, err(r))
    discussion = r.json() if r.status_code == 201 else {}

    r = api.get(f"/problems/{problem['slug']}/discussions")
    check("GET problem discussions", r.status_code == 200 and r.json()["total"] == 1, err(r))
    check("discussion carries comment_count", r.json()["items"][0]["comment_count"] == 1)

    r = second.post(f"/discussions/{discussion['id']}/comments", json={
        "body": "MobileNetV3 quantised to int8 runs fine on a mid-range Android.",
    })
    check("POST comment", r.status_code == 201, err(r))
    comment = r.json() if r.status_code == 201 else {}

    r = third.post(f"/discussions/{discussion['id']}/comments", json={
        "body": "Agreed - and we can distil from a bigger teacher model.",
        "parent_id": comment["id"],
    })
    check("POST threaded reply", r.status_code == 201, err(r))

    r = api.get(f"/discussions/{discussion['id']}")
    check("GET discussion detail", r.status_code == 200, err(r))
    detail = r.json() if r.status_code == 200 else {}
    check("comments nest into a tree",
          any(len(c.get("replies", [])) == 1 for c in detail.get("comments", [])))

    r = api.post(f"/comments/{comment['id']}/upvote")
    check("upvote comment", r.status_code == 200 and r.json()["upvotes"] == 1, err(r))
    r = api.post(f"/comments/{comment['id']}/upvote")
    check("upvote toggles off", r.status_code == 200 and r.json()["upvotes"] == 0, err(r))
    r = second.post(f"/comments/{comment['id']}/upvote")
    check("cannot upvote own comment", r.status_code == 400, err(r))

    r = second.patch(f"/discussions/{discussion['id']}", json={"is_locked": True})
    check("non-author cannot lock discussion", r.status_code == 403, err(r))

    r = api.patch(f"/discussions/{discussion['id']}", json={"is_locked": True})
    check("problem author can lock discussion", r.status_code == 200, err(r))
    r = second.post(f"/discussions/{discussion['id']}/comments", json={"body": "still talking"})
    check("locked discussion rejects comments", r.status_code == 403, err(r))

    print("\n=== SHOWCASE (Feature 7) ===")
    r = second.post(f"/showcases/team/{team['slug']}", json={
        "title": "CropGuard: offline leaf disease detection",
        "description": "A quantised CNN running fully offline on low-end Android phones.",
        "github_url": "github.com/cropguard/app",
        "is_published": False,
    })
    check("non-leader cannot create showcase", r.status_code == 403, err(r))

    r = api.post(f"/showcases/team/{team['slug']}", json={
        "title": "CropGuard: offline leaf disease detection",
        "description": (
            "A quantised CNN running fully offline on low-end Android phones, "
            "with treatment guidance in five regional languages."
        ),
        "github_url": "github.com/cropguard/app",
        "demo_url": "https://cropguard.example",
        "impact_metrics": {"farmers_reached": 1200, "yield_saved_pct": 18},
        "is_published": True,
    })
    check("POST showcase", r.status_code == 201, err(r))
    showcase = r.json() if r.status_code == 201 else {}
    check("github url normalised", (showcase.get("github_url") or "").startswith("https://"))
    check("showcase carries team", isinstance(showcase.get("team"), dict))
    check("showcase carries problem", isinstance(showcase.get("problem"), dict))

    r = api.get(f"/problems/{problem['slug']}")
    check("publishing completes the problem", r.json().get("status") == "completed", str(r.json().get("status")))

    r = outsider.get("/showcases")
    check("GET /showcases (public)", r.status_code == 200 and r.json()["total"] >= 1, err(r))

    r = outsider.get(f"/showcases/{showcase['id']}")
    check("GET showcase detail", r.status_code == 200, err(r))

    r = api.get(f"/showcases/team/{team['slug']}")
    check("GET team showcase", r.status_code == 200, err(r))

    r = api.get("/showcases/mine")
    check("GET /showcases/mine", r.status_code == 200 and len(r.json()) == 1, err(r))

    r = api.post(f"/showcases/team/{team['slug']}", json={
        "title": "Duplicate showcase attempt", "description": "x" * 30,
    })
    check("one showcase per team", r.status_code == 409, err(r))

    print("\n=== AI MATCHING (Feature 9) ===")
    r = api.get("/matches/engine")
    check("GET /matches/engine", r.status_code == 200, err(r))

    r = second.get("/matches/problems", params={"top_k": 5})
    check("GET /matches/problems", r.status_code == 200, err(r))
    matches = r.json() if r.status_code == 200 else []
    if matches:
        check("match has a score in [0,1]", 0.0 <= matches[0]["match_score"] <= 1.0)
        check("match explains itself", matches[0].get("match_reasons") is not None)
        check("match embeds the problem", matches[0].get("problem") is not None)

    r = api.get("/matches/users", params={"top_k": 5})
    check("GET /matches/users", r.status_code == 200, err(r))
    user_matches = r.json() if r.status_code == 200 else []
    check("collaborator matches found", len(user_matches) >= 1, f"{len(user_matches)} matches")
    if user_matches:
        check("collaborator match embeds a user", user_matches[0].get("user") is not None)

    r = api.post("/matches/refresh")
    check("POST /matches/refresh", r.status_code == 200, err(r))

    r = api.get("/matches/cached")
    check("GET /matches/cached", r.status_code == 200, err(r))
    check("cache is populated", len(r.json()) >= 1, f"{len(r.json())} cached")

    r = api.get(f"/problems/{problem['id']}/matches")
    check("GET problem -> people matches", r.status_code == 200, err(r))

    print("\n=== REPUTATION (Feature 8) ===")
    r = api.get("/users/me/reputation")
    check("GET /users/me/reputation", r.status_code == 200, err(r))
    reputation = r.json() if r.status_code == 200 else {}
    check("score accumulated from actions", reputation.get("score", 0) > 0, str(reputation.get("score")))
    check("level derived", reputation.get("level") in
          {"explorer", "collaborator", "builder", "innovator", "impact_leader"})
    check("breakdown by event type", isinstance(reputation.get("breakdown"), dict)
          and len(reputation["breakdown"]) > 1)
    check("badges awarded", len(reputation.get("badges", [])) > 0,
          f"{len(reputation.get('badges', []))} badges")
    check("recent events listed", len(reputation.get("recent_events", [])) > 0)

    r = api.post(f"/teams/{team['slug']}/reviews", json={
        "reviewee_id": bob_id, "rating": 5, "comment": "Shipped the sensor firmware ahead of schedule.",
    })
    check("POST peer review", r.status_code == 201, err(r))
    r = api.post(f"/teams/{team['slug']}/reviews", json={"reviewee_id": bob_id, "rating": 4})
    check("duplicate review rejected", r.status_code == 409, err(r))

    r = second.get("/users/me/reviews")
    check("GET /users/me/reviews", r.status_code == 200 and len(r.json()) == 1, err(r))

    print("\n=== NOTIFICATIONS (Feature 10) ===")
    r = api.get("/notifications")
    check("GET /notifications", r.status_code == 200, err(r))
    check("notifications paginated", "items" in r.json())

    r = api.get("/notifications/unread-count")
    check("GET unread-count", r.status_code == 200 and "unread" in r.json(), err(r))

    notifications = api.get("/notifications").json()["items"]
    if notifications:
        r = api.patch(f"/notifications/{notifications[0]['id']}/read")
        check("PATCH mark read", r.status_code == 200, err(r))
    r = api.post("/notifications/mark-all-read")
    check("POST mark-all-read", r.status_code == 200, err(r))
    check("unread count now zero", api.get("/notifications/unread-count").json()["unread"] == 0)

    print("\n=== CONNECTIONS ===")
    r = api.post(f"/users/{bob_id}/connect")
    check("POST connect", r.status_code == 200, err(r))
    r = second.get("/users/me/connections", params={"status": "pending"})
    check("recipient sees pending request", r.status_code == 200 and r.json()["total"] == 1, err(r))
    connection_id = r.json()["items"][0]["id"] if r.json()["total"] else None
    r = second.patch(f"/users/connections/{connection_id}", params={"action": "accept"})
    check("accept connection", r.status_code == 200, err(r))
    r = api.get("/users/me/connections")
    check("connection now accepted", r.status_code == 200 and r.json()["total"] == 1, err(r))

    print("\n=== SEARCH ===")
    r = api.get("/search", params={"q": "crop"})
    check("GET /search", r.status_code == 200, err(r))
    search = r.json() if r.status_code == 200 else {}
    check("search finds the problem", len(search.get("problems", [])) >= 1)
    r = api.get("/stats/public")
    check("GET /stats/public", r.status_code == 200, err(r))

    print("\n=== MODERATION + ADMIN (Feature 11) ===")
    r = second.post("/reports", json={
        "target_type": "problem", "target_id": problem["id"],
        "reason": "spam", "details": "Looks like an ad.",
    })
    check("POST /reports", r.status_code == 201, err(r))
    r = second.post("/reports", json={
        "target_type": "problem", "target_id": problem["id"], "reason": "spam",
    })
    check("duplicate report rejected", r.status_code == 409, err(r))

    r = api.get("/admin/stats")
    check("non-admin blocked from /admin/stats", r.status_code == 403, err(r))
    r = api.get("/admin/reports")
    check("non-admin blocked from /admin/reports", r.status_code == 403, err(r))
    r = api.get("/admin/users")
    check("non-admin blocked from /admin/users", r.status_code == 403, err(r))

    print("\n=== SECURITY ===")
    r = httpx.get(f"{base_url}/health", timeout=10)
    check("X-Content-Type-Options set", r.headers.get("x-content-type-options") == "nosniff")
    check("X-Frame-Options set", r.headers.get("x-frame-options") == "DENY")
    check("CSP set", "default-src" in (r.headers.get("content-security-policy") or ""))
    check("Request ID echoed", bool(r.headers.get("x-request-id")))

    r = api.get(f"/problems/{problem['slug']}'; DROP TABLE users; --")
    check("SQL injection in path is harmless", r.status_code in (404, 400), err(r))
    r = api.get("/problems", params={"q": "'; DROP TABLE users; --"})
    check("SQL injection in query is harmless", r.status_code == 200, err(r))
    r = api.get("/skills")
    check("database still intact after injection attempts", r.status_code == 200 and len(r.json()) > 5)

    r = api.patch("/users/me", json={"github_url": "javascript:alert(1)"})
    check("javascript: URL rejected", r.status_code == 422, err(r))
    r = api.patch("/users/me", json={"github_url": "data:text/html,<script>x</script>"})
    check("data: URL rejected", r.status_code == 422, err(r))
    r = api.patch("/users/me", json={"bio": "<script>alert('xss')</script> hello"})
    check("HTML in bio is stored verbatim, not executed",
          r.status_code == 200 and "<script>" in (r.json().get("bio") or ""), err(r))

    r = api.get("/users/me", headers={"Authorization": "Bearer not-a-real-token"})
    check("forged token rejected", r.status_code == 401, err(r))

    return summary()


def summary() -> int:
    passed = sum(1 for status, _, _ in results if status == PASS)
    failed = [(name, detail) for status, name, detail in results if status == FAIL]

    print("\n" + "=" * 62)
    print(f"  {passed}/{len(results)} checks passed")
    if failed:
        print(f"\n  {len(failed)} FAILED:")
        for name, detail in failed:
            print(f"    - {name}")
            if detail:
                print(f"        {detail}")
    print("=" * 62 + "\n")
    return 1 if failed else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="CRUX end-to-end API smoke test")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    args = parser.parse_args()
    try:
        sys.exit(main(args.base_url.rstrip("/")))
    except httpx.ConnectError:
        print(f"\nCould not reach {args.base_url}. Is the API running?\n")
        sys.exit(2)
