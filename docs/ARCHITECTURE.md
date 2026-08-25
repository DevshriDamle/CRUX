# CRUX — System Architecture

## The organising idea

Every design decision here follows from one commitment: **the primary object is
a Problem**, and everything else — people, teams, discussion, reputation — hangs
off it.

That has concrete consequences:

- There is **no global feed**. Discussion belongs to a problem; there is
  nowhere for content to accumulate detached from work.
- Reputation comes from an **append-only ledger of things you did** (posted a
  problem, completed a task, shipped a showcase, received a peer review), not
  from engagement.
- Matching ranks **people against problems**, not problems against popularity.
  A newly posted problem with no views can be the top match for the right
  person.

---

## Shape

A modular monolith. One deployable API, clear internal seams, no distributed
transactions or service mesh to operate at this stage.

```
┌────────────────────────────────────────────────────────────────┐
│                          Next.js 14                            │
│                                                                │
│  app/page.tsx           React Server Component, revalidate 300 │
│    └─ fetches public stats, domains, featured problems         │
│                                                                │
│  app/dashboard/**       Client components + React Query        │
│    └─ Bearer JWT from localStorage, refreshed once on 401      │
└──────────────────────────────┬─────────────────────────────────┘
                               │  JSON / HTTPS
┌──────────────────────────────▼─────────────────────────────────┐
│                            FastAPI                             │
│                                                                │
│  middleware   BodySizeLimit → RequestContext → RateLimit →     │
│               SecurityHeaders → CORS                           │
│                                                                │
│  api/v1/endpoints/    HTTP only: auth, validation, serialize   │
│         │                                                      │
│         ▼                                                      │
│  services/            ALL business logic and authorisation     │
│         │                                                      │
│         ▼                                                      │
│  models/              SQLAlchemy 2.0 async ORM                 │
└──────────────────────────────┬─────────────────────────────────┘
                               │
┌──────────────────────────────▼─────────────────────────────────┐
│                     PostgreSQL 16 + pgvector                   │
│  39 tables · HNSW cosine indexes · GIN trigram indexes         │
└────────────────────────────────────────────────────────────────┘
```

### Why a monolith

At this stage the dominant cost is *change*, not *scale*. A single deployable
means a schema change and the code that depends on it ship together, and a
feature that spans problems, teams and reputation is one transaction rather
than a saga. The service layer is already the seam a future extraction would
follow — `matching_service` is the obvious first candidate, since it is the
only component with a genuinely different resource profile.

---

## Layering rules

| Layer | May do | May not do |
|-------|--------|------------|
| `api/v1/endpoints/` | Parse and validate input, call one service, serialize the response | Contain business rules, touch the ORM directly |
| `services/` | Business logic, authorisation, orchestration across models | Know about HTTP status codes or `Request` |
| `models/` | Table definitions, relationships, constraints | Contain behaviour |
| `schemas/` | Validation, normalisation, ORM → JSON flattening | Query the database |

The one deliberate exception: services raise `CRUXException` subclasses
(`NotFoundError`, `ForbiddenError`, …) that carry an HTTP status. That keeps
error handling in one place instead of translating sentinel values at every
call site.

---

## Request lifecycle

```
1. BodySizeLimitMiddleware   reject oversized bodies before buffering
2. RequestContextMiddleware  assign request id, capture client IP, time it
3. RateLimitMiddleware       fixed-window per IP, tier by route and method
4. SecurityHeadersMiddleware CSP, HSTS, frame options on the way out
5. CORSMiddleware            explicit origin allowlist, credentials enabled
6. Route handler             Pydantic validates the body
7. get_db dependency         one AsyncSession per request
8. Service                   business logic, raises on violation
9. Response model            flattens ORM rows to JSON
10. get_db teardown          commit on success, rollback on exception
```

### Two async ORM traps this codebase handles explicitly

Both surfaced during development and are worth knowing about, because they fail
only at runtime and only under load-bearing conditions:

**1. Expired attributes reload lazily.** After a flush, columns with a
server-side `onupdate` (like `updated_at`) are marked expired. Reading one
during response serialization triggers IO from synchronous context, and
asyncio raises `MissingGreenlet`. Fixed by `__mapper_args__ = {"eager_defaults":
True}` on `Base`, so SQLAlchemy fetches those values with `RETURNING` at flush
time.

**2. Unloaded relationships do the same.** Response models use a
`loaded(obj, "relationship")` helper that returns `None` when a relationship is
not eager-loaded, rather than triggering a lazy load. The eager-load in the
service decides what appears in the response — a missing `selectinload` produces
a missing field, never a 500.

Bulk `UPDATE`/`DELETE` statements carry
`.execution_options(synchronize_session=False)` for the same family of reasons:
session synchronisation expires in-session attributes, which then reload lazily.

---

## Data model

39 tables in eight subsystems. Full diagram in `crux-er-diagram.html`.

| Subsystem | Tables | Notes |
|-----------|--------|-------|
| Identity & profile | `users`, `skills`, `user_skills`, `interests`, `user_interests`, `user_looking_for`, `connections`, `auth_tokens` | Skills carry a level; connections are symmetric with a check constraint against self-connection |
| Problems | `domains`, `problems`, `problem_skills`, `saved_problems` | Slugged, soft-deleted (`is_published`) so teams and history survive |
| Teams | `teams`, `team_members`, `join_requests`, `team_invites` | Requests and invites are mirror images: one pull, one push |
| Workspace | `milestones`, `tasks`, `task_assignees`, `notes`, `files`, `chat_channels`, `chat_messages`, `message_reactions` | |
| Discussion | `discussions`, `comments`, `comment_votes` | Comments nest three levels; votes are a table so counts cannot drift |
| Outcomes & reputation | `showcases`, `showcase_images`, `reputation_events`, `badges`, `user_badges`, `reviews` | `reputation_events` is the ledger; `users.reputation_score` is a derived cache |
| AI matching | `user_embeddings`, `problem_embeddings`, `ai_match_cache` | |
| Platform | `notifications`, `reports`, `audit_logs` | |

### Denormalisation, and how it is kept honest

Three counters are denormalised for read performance:

| Column | Kept true by |
|--------|--------------|
| `users.reputation_score` | recomputed with `SUM(reputation_events.points)` on every award |
| `problems.save_count` | incremented in SQL, clamped with `GREATEST(x - 1, 0)` so it cannot go negative |
| `comments.upvotes` | guarded by a unique constraint on `(comment_id, user_id)` |

`teams.progress_pct` is *not* stored — it is computed per request from the task
counts, because it changes on every board interaction and is cheap to derive.

---

## The matching engine

### Pipeline

```
profile / problem text
        │
        ▼  encode()
384-dim unit vector ───────▶ user_embeddings / problem_embeddings
        │                            │
        │                            ▼  HNSW index, cosine
        │                    top-K × 3 candidates
        │                            │
        └────────────────────────────▼
                          blend and re-rank
              0.7 × cosine + 0.3 × attribute overlap
                                     │
                                     ▼
                        explained matches → ai_match_cache
```

### Why the score is a blend

A pure vector score is a black box: "these are 87% similar" tells a user
nothing actionable. Blending in explicit attribute overlap means every match can
name its reasons — *shared interests*, *skills you have*, *skills you could
learn* — and those chips are computed from the same signal that moved the score.

The 0.7 / 0.3 split favours semantics while keeping the explanation honest.

### Candidate over-fetch

The ANN search asks for `top_k × 3` and re-ranks. HNSW is approximate, and the
overlap term can meaningfully reorder results, so a wider candidate set makes
the final ordering stable without a second index.

### Degradation

The engine is designed to lose capability gracefully rather than fail:

| Missing | Behaviour |
|---------|-----------|
| sentence-transformers | Deterministic hashing encoder; identical pipeline, weaker semantics |
| pgvector extension | Python cosine scoring over stored vectors |
| Embeddings entirely | Pure attribute-overlap ranking |

Each raw pgvector query runs inside a `SAVEPOINT`, so a failure rolls back that
statement alone rather than poisoning the request's transaction.

---

## Authentication flow

### Email

```
POST /auth/register ──▶ bcrypt hash, create user, issue token pair
                    └─▶ email_verify token (SHA-256 hashed at rest, 24h TTL)

POST /auth/login    ──▶ ALWAYS runs a bcrypt comparison, even for unknown
                        emails, so response timing reveals nothing
```

### Google OAuth

The redirect URI points at the **frontend**, not the API:

```
1. GET /auth/google        → { auth_url, state }   state is a signed, 10-min JWT
2. Browser → Google consent screen
3. Google → /auth/callback?code=…&state=…          frontend page
4. Frontend verifies state against sessionStorage
5. POST /auth/google/callback { code, state }      → CRUX token pair
```

This keeps the authorization code out of a server-rendered redirect and keeps
tokens out of URLs, where they would land in history and referrer headers.

### Tokens

Access tokens are 30 minutes, refresh tokens 30 days, both carrying `iss`,
`iat`, `nbf`, `exp` and a random `jti`. The API client refreshes once per 401
and replays the original request; a failed refresh redirects to sign-in with
`?next=` preserving the destination.

---

## Frontend

**Rendering split.** The landing page is a React Server Component with
`revalidate = 300` — public, cacheable, and it renders real platform data
(problem counts, domains, featured problems, shipped projects) with a graceful
fallback if the API is unreachable. Everything behind `/dashboard` is
client-rendered, because it is all personalised and authenticated.

**Data layer.** React Query owns server state. Mutations invalidate precisely
what they affected. The board uses an optimistic update so drag-and-drop is
instant and rolls back on failure.

**API client.** One axios instance with token injection and single-flight
refresh. Every response type is declared in `types/index.ts`, mirroring the
Pydantic schemas, and `npm run check-api` verifies all 108 call sites against
the live OpenAPI document.

**Component layers.** `ui/` primitives know nothing about the domain; `brand/`,
`layout/`, `problems/`, `discussions/`, `workspace/`, `ai/` and `moderation/`
compose them.

---

## Background work

APScheduler runs in-process:

| Job | Schedule | What |
|-----|----------|------|
| `nightly_embeddings` | 02:00 UTC | Re-embed active users and published problems, rebuild every match cache |
| `hourly_cleanup` | :15 each hour | Delete spent auth tokens and read notifications older than 60 days |

In-process is the right call at one instance. Running multiple API replicas
means moving these to a dedicated worker (or a scheduler with a shared lock) —
`ENABLE_SCHEDULER=false` turns them off per instance, so replicas can run with
exactly one scheduler among them.

---

## Known limits

Honest about what this design does not yet do:

- **Chat polls at 8 seconds** rather than using WebSockets. Fine for a team of
  six; it should become a WebSocket channel before it becomes a chat product.
- **Rate limiting is per instance** unless `REDIS_URL` is set. The in-memory
  limiter protects a single node, not a fleet.
- **Notification emails are fire-and-forget** `asyncio` tasks. A dropped SMTP
  connection loses that email; a real queue is the next step.
- **Search is `ILIKE` plus trigram indexes**, not `tsvector` ranking. Correct and
  fast at this size, but relevance is not ranked.
- **The scheduler is in-process**, as above.
