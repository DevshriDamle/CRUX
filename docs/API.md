# CRUX - API Reference

121 endpoints across 12 areas. Generated from the live OpenAPI
document; the interactive version is at `/docs` when the server is running.

**Base URL:** `/api/v1`

**Auth:** `Authorization: Bearer <access_token>`. Tokens come from
`/auth/register`, `/auth/login`, `/auth/refresh` or `/auth/google/callback`.

**Errors** all share one envelope:

```json
{"error": {"code": "NOT_FOUND", "message": "Problem not found"}}
```

Validation failures (422) add `details: [{"field": "...", "message": "..."}]`.

**Lists** all share one page envelope:

```json
{"total": 42, "page": 1, "page_size": 20, "items": []}
```

**Rate limits** (per IP, fixed window): 10/min on auth, 40/min on writes,
120/min on reads. Responses carry `X-RateLimit-Limit` and
`X-RateLimit-Remaining`; a 429 carries `Retry-After`.

---

## Auth

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/api/v1/auth/change-password` | Change Password |
| `GET` | `/api/v1/auth/config` | What the frontend needs to know before rendering the auth screens. |
| `POST` | `/api/v1/auth/forgot-password` | Always returns 202 - the response never reveals whether the email exists. |
| `GET` | `/api/v1/auth/google` | Return the Google consent URL plus a signed CSRF state parameter. |
| `POST` | `/api/v1/auth/google/callback` | Exchange the authorization code for CRUX tokens. |
| `POST` | `/api/v1/auth/login` | Login |
| `POST` | `/api/v1/auth/logout` | Tokens are stateless, so logging out is a client-side operation: drop the |
| `POST` | `/api/v1/auth/refresh` | Refresh |
| `POST` | `/api/v1/auth/register` | Create an account and return a token pair. |
| `POST` | `/api/v1/auth/resend-verification` | Resend Verification |
| `POST` | `/api/v1/auth/reset-password` | Reset Password |
| `POST` | `/api/v1/auth/verify-email` | Verify Email |

## Users

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/api/v1/users` | Browse public profiles - the 'find collaborators' directory. |
| `PATCH` | `/api/v1/users/connections/{connection_id}` | Respond Connection |
| `DELETE` | `/api/v1/users/me` | Soft-delete: the account stops working, contributions stay attributed. |
| `GET` | `/api/v1/users/me` | Get Me |
| `PATCH` | `/api/v1/users/me` | Update Me |
| `POST` | `/api/v1/users/me/avatar` | Upload Avatar |
| `GET` | `/api/v1/users/me/connections` | Get Connections |
| `PATCH` | `/api/v1/users/me/interests` | Update Interests |
| `PATCH` | `/api/v1/users/me/looking-for` | Update Looking For |
| `GET` | `/api/v1/users/me/reputation` | My Reputation |
| `GET` | `/api/v1/users/me/reviews` | My Reviews |
| `PATCH` | `/api/v1/users/me/skills` | Update Skills |
| `POST` | `/api/v1/users/{user_id}/connect` | Send Connection |
| `GET` | `/api/v1/users/{username}` | Get User |
| `GET` | `/api/v1/users/{username}/reputation` | Get User Reputation |
| `GET` | `/api/v1/users/{username}/showcases` | Get User Showcases |
| `GET` | `/api/v1/users/{username}/teams` | Get User Teams |

## Problems

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/api/v1/problems` | List Problems |
| `POST` | `/api/v1/problems` | Create Problem |
| `GET` | `/api/v1/problems/domains` | Domains with live problem counts - powers the landing page and filters. |
| `GET` | `/api/v1/problems/{identifier}` | Get Problem |
| `GET` | `/api/v1/problems/{identifier}/discussions` | List Discussions |
| `POST` | `/api/v1/problems/{identifier}/discussions` | Create Discussion |
| `DELETE` | `/api/v1/problems/{problem_id}` | Unpublishes the problem - teams and discussion history are preserved. |
| `PATCH` | `/api/v1/problems/{problem_id}` | Update Problem |
| `GET` | `/api/v1/problems/{problem_id}/matches` | Problem -> People: who should be invited to work on this problem. |
| `POST` | `/api/v1/problems/{problem_id}/save` | Toggles the saved state. Returns `{"saved": true\|false}`. |
| `GET` | `/api/v1/problems/{problem_id}/teams` | Get Problem Teams |

## Discussions

| Method | Path | Description |
|--------|------|-------------|
| `DELETE` | `/api/v1/comments/{comment_id}` | Delete Comment |
| `PATCH` | `/api/v1/comments/{comment_id}` | Update Comment |
| `POST` | `/api/v1/comments/{comment_id}/upvote` | Toggles the upvote. Returns `{"upvoted": bool, "upvotes": int}`. |
| `DELETE` | `/api/v1/discussions/{discussion_id}` | Delete Discussion |
| `GET` | `/api/v1/discussions/{discussion_id}` | Get Discussion |
| `PATCH` | `/api/v1/discussions/{discussion_id}` | Update Discussion |
| `GET` | `/api/v1/discussions/{discussion_id}/comments` | List Comments |
| `POST` | `/api/v1/discussions/{discussion_id}/comments` | Add Comment |

## Teams

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/api/v1/teams` | Create Team |
| `GET` | `/api/v1/teams/channels/{channel_id}/messages` | Get Messages |
| `POST` | `/api/v1/teams/channels/{channel_id}/messages` | Send Message |
| `GET` | `/api/v1/teams/invites` | Team invitations waiting on the current user. |
| `PATCH` | `/api/v1/teams/invites/{invite_id}` | Respond To Invite |
| `GET` | `/api/v1/teams/me` | My Teams |
| `DELETE` | `/api/v1/teams/messages/{message_id}` | Delete Message |
| `DELETE` | `/api/v1/teams/milestones/{milestone_id}` | Delete Milestone |
| `POST` | `/api/v1/teams/milestones/{milestone_id}/toggle` | Toggle Milestone |
| `DELETE` | `/api/v1/teams/notes/{note_id}` | Delete Note |
| `PATCH` | `/api/v1/teams/notes/{note_id}` | Update Note |
| `GET` | `/api/v1/teams/requests/mine` | My Join Requests |
| `DELETE` | `/api/v1/teams/requests/{request_id}` | Withdraw Request |
| `PATCH` | `/api/v1/teams/requests/{request_id}` | Review Request |
| `DELETE` | `/api/v1/teams/tasks/{task_id}` | Delete Task |
| `PATCH` | `/api/v1/teams/tasks/{task_id}` | Update Task |
| `DELETE` | `/api/v1/teams/{identifier}` | Archive Team |
| `GET` | `/api/v1/teams/{identifier}` | Get Team |
| `PATCH` | `/api/v1/teams/{identifier}` | Update Team |
| `GET` | `/api/v1/teams/{identifier}/board` | Get Board |
| `GET` | `/api/v1/teams/{identifier}/channels` | List Channels |
| `POST` | `/api/v1/teams/{identifier}/channels` | Create Channel |
| `GET` | `/api/v1/teams/{identifier}/files` | List Team Files |
| `POST` | `/api/v1/teams/{identifier}/files` | Upload Team File |
| `POST` | `/api/v1/teams/{identifier}/invites` | Invite someone to the team by username or id (leader only). |
| `POST` | `/api/v1/teams/{identifier}/join` | Request Join |
| `DELETE` | `/api/v1/teams/{identifier}/members/{user_id}` | Remove a member, or leave the team by passing your own id. |
| `PATCH` | `/api/v1/teams/{identifier}/members/{user_id}` | Update Member Role |
| `GET` | `/api/v1/teams/{identifier}/milestones` | List Milestones |
| `POST` | `/api/v1/teams/{identifier}/milestones` | Create Milestone |
| `GET` | `/api/v1/teams/{identifier}/notes` | List Notes |
| `POST` | `/api/v1/teams/{identifier}/notes` | Create Note |
| `GET` | `/api/v1/teams/{identifier}/requests` | List Requests |
| `POST` | `/api/v1/teams/{identifier}/reviews` | Leave a peer review for a teammate. One review per teammate per team. |
| `POST` | `/api/v1/teams/{identifier}/tasks` | Create Task |

## Showcase

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/api/v1/showcases` | Published projects - the public proof that problems become solutions. |
| `DELETE` | `/api/v1/showcases/images/{image_id}` | Delete Showcase Image |
| `GET` | `/api/v1/showcases/mine` | My Showcases |
| `GET` | `/api/v1/showcases/team/{identifier}` | The showcase for one team - drafts included, for members. |
| `POST` | `/api/v1/showcases/team/{identifier}` | Create Showcase |
| `DELETE` | `/api/v1/showcases/{showcase_id}` | Delete Showcase |
| `GET` | `/api/v1/showcases/{showcase_id}` | Get Showcase |
| `PATCH` | `/api/v1/showcases/{showcase_id}` | Update Showcase |
| `POST` | `/api/v1/showcases/{showcase_id}/images` | Upload Showcase Image |

## AI Matches

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/api/v1/matches/cached` | Pre-computed matches (fast path, refreshed nightly). |
| `GET` | `/api/v1/matches/engine` | What the matching engine is currently running - surfaced in the UI. |
| `GET` | `/api/v1/matches/problems` | User -> Problem: top-K problems ranked against your profile vector. |
| `POST` | `/api/v1/matches/refresh` | Re-embed your profile and rebuild your match cache. |
| `GET` | `/api/v1/matches/users` | User -> User: top-K collaborator matches. |

## Notifications

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/api/v1/notifications` | List Notifications |
| `POST` | `/api/v1/notifications/mark-all-read` | Mark All Read |
| `GET` | `/api/v1/notifications/unread-count` | Unread Count |
| `DELETE` | `/api/v1/notifications/{notification_id}` | Delete Notification |
| `PATCH` | `/api/v1/notifications/{notification_id}/read` | Mark Read |

## Moderation

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/api/v1/reports` | Report a problem, comment, discussion, showcase, message or user. |

## Admin

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/api/v1/admin/audit-logs` | List Audit Logs |
| `DELETE` | `/api/v1/admin/problems/{problem_id}` | Admin Unpublish Problem |
| `POST` | `/api/v1/admin/reindex-embeddings` | Re-embed every user and problem, then rebuild all match caches. |
| `GET` | `/api/v1/admin/reports` | List Reports |
| `PATCH` | `/api/v1/admin/reports/{report_id}` | Resolve Report |
| `GET` | `/api/v1/admin/stats` | Platform Stats |
| `GET` | `/api/v1/admin/users` | List Users |
| `PATCH` | `/api/v1/admin/users/{user_id}/role` | Only a full administrator can grant or revoke roles. |
| `POST` | `/api/v1/admin/users/{user_id}/suspend` | Suspend User |
| `POST` | `/api/v1/admin/users/{user_id}/unsuspend` | Unsuspend User |

## Lookups

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/api/v1/domains` | List Domains |
| `GET` | `/api/v1/enums` | Every enum the frontend renders as a dropdown, in one call. |
| `GET` | `/api/v1/interests` | List Interests |
| `GET` | `/api/v1/search` | The dashboard top-bar search: problems, people and teams in one call. |
| `GET` | `/api/v1/skills` | List Skills |
| `GET` | `/api/v1/stats/public` | Headline counters for the landing page. |

## Health

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/health` | Liveness probe - never touches the database. |
| `GET` | `/health/ready` | Readiness probe - verifies the database is reachable. |

---

## Notes

**Identifiers.** Problem, team and showcase routes accept either a slug or a
UUID, so links survive a rename.

**Pagination.** `?page=1&page_size=20`, capped at 100 per page.

**Filtering.** `/problems` accepts `q`, `domain`, `status`, `impact`,
`duration`, `skills` (comma-separated slugs), `is_remote`, `saved`, `mine`
and `sort` (`recent` | `popular` | `saved` | `oldest`).

**Match scores** are `0.0`-`1.0` and always carry `match_reasons`, so any
recommendation can explain itself.
