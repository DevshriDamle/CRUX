# CRUX — Turning Problems into Teams

A problem-first collaboration platform. Students, researchers, founders and
builders find each other around **problems worth solving** — not followers,
not content.

> The primary object is a **Problem**.
> The flow is **Problem → People → Team → Solution**.

CRUX is deliberately not a social network. There is no public feed, no follower
count, and no engagement loop. Discussion is attached to problems, reputation
comes from work you shipped, and the matching engine ranks people against
problems rather than problems against popularity.

---

## Contents

| Path | What it is |
|------|------------|
| `crux-backend/` | FastAPI + PostgreSQL + pgvector API |
| `crux-frontend/` | Next.js 14 (App Router) + TypeScript + Tailwind |
| `docs/` | Schema reference, ER diagram, architecture, deployment |
| `prototypes/` | Original static UI explorations (open in a browser) |

---

## Quick start

**Prerequisites:** Docker (for PostgreSQL with pgvector), Python 3.11+, Node 18.18+.

### 1. Database

```bash
cd crux-backend
docker compose up -d db          # Postgres + pgvector on localhost:5433
```

The container publishes **5433** so it does not collide with a PostgreSQL you
may already run on 5432.

### 2. Backend

```bash
cd crux-backend
python -m venv .venv
.venv/Scripts/activate            # Windows
# source .venv/bin/activate       # macOS / Linux

pip install -e ".[dev]"
cp .env.example .env              # defaults already point at localhost:5433

alembic upgrade head              # create the schema
python scripts/seed.py            # optional: realistic demo data

uvicorn app.main:app --reload
```

API on <http://localhost:8000> · docs at <http://localhost:8000/docs>

### 3. Frontend

```bash
cd crux-frontend
npm install
cp .env.local.example .env.local
npm run dev
```

App on <http://localhost:3000>

### 4. Sign in

Go to **<http://localhost:3000/auth/login>** (the app lives under `/auth/*`, not
`/login`). After `scripts/seed.py`, any of these work with password
**`CruxDemo123`**:

| Email | Who |
|-------|-----|
| `aarav@crux.demo` | ML engineer, leads the CropGuard AI team |
| `priya@crux.demo` | Data scientist, medical imaging |
| `zara@crux.demo` | IoT developer, precision agriculture |
| `lena@crux.demo` | Environmental chemist, leads ClearFlow |
| `diego@crux.demo` | Full-stack engineer and designer |

To make one of them an admin, set `ADMIN_EMAILS=aarav@crux.demo` in
`crux-backend/.env` and restart the API.

Forgot the password on an account you registered yourself? In development
`SMTP_HOST` is blank, so reset links are written to the API log rather than
emailed. Set one directly instead:

```bash
cd crux-backend
python scripts/set_password.py you@example.com --verify
```

---

## Troubleshooting

### "Invalid email or password" — and the demo data is gone

Almost always one cause: **the API is talking to a different Postgres volume
than the one your data is in.** Nothing was deleted; the container is simply
mounted somewhere else.

The compose file pins both the project name (`crux`) and the volume name
(`crux_pg_data`) so this cannot drift. If you previously started Postgres with a
bare `docker run`, or ran compose from a differently-named directory, you may
still have a second volume holding the real data. Check:

```bash
docker volume ls | grep pg_data
docker inspect crux-postgres --format '{{range .Mounts}}{{.Name}}{{end}}'
```

Then confirm which one has your rows:

```bash
docker exec crux-postgres psql -U crux -d crux_db -c "select email from users;"
```

Recreate the container against the pinned volume:

```bash
cd crux-backend
docker compose down            # keeps the volume; `-v` would delete it
docker compose up -d db
```

> `docker compose down -v` **deletes the database volume.** Use plain
> `docker compose down` unless you mean to start over.

### Rebuilding the data from scratch

The schema and the demo data are fully reproducible, so a lost volume is an
inconvenience rather than a loss:

```bash
cd crux-backend
alembic upgrade head          # 40 tables, pgvector + pg_trgm + uuid-ossp
python scripts/seed.py        # 8 users, 8 problems, 3 teams — idempotent
```

### Backing it up

```bash
docker exec crux-postgres pg_dump -U crux -d crux_db --clean --if-exists > crux_backup.sql
docker exec -i crux-postgres psql -U crux -d crux_db < crux_backup.sql   # restore
```

---

## Features

| # | Feature | Where |
|---|---------|-------|
| 1 | **Authentication** — email + Google OAuth, email verification, password reset, JWT with refresh | `/auth/*` |
| 2 | **Profiles** — mission statement, skills with levels, interests, looking-for, availability, links, privacy controls | `/dashboard/profile` |
| 3 | **Problem marketplace** — post, browse, filter by domain/skill/impact/duration, save, full-text search | `/dashboard/problems` |
| 4 | **Team formation** — form a team, request to join, invite by username, roles (leader / member / mentor) | `/dashboard/teams` |
| 5 | **Team workspace** — Kanban board with drag-and-drop, milestones, shared notes, files, channel chat with @mentions | `/dashboard/teams/[slug]` |
| 6 | **Discussions** — threaded, attached to a problem, categorised (idea / feedback / resource / question), upvotes | problem detail page |
| 7 | **Project showcase** — published outcomes with impact metrics, demo and repo links, screenshots | `/dashboard/showcase` |
| 8 | **Reputation** — append-only points ledger, five levels, 14 badges, peer reviews | `/dashboard/profile/reputation` |
| 9 | **AI matching** — user→problem, user→user, problem→people, with explanations | `/dashboard/matches` |
| 10 | **Notifications** — in-app plus email for the types worth interrupting someone over | bell in the top bar |
| 11 | **Admin panel** — analytics, moderation queue, user management, audit log | `/dashboard/admin` |

---

## Architecture

A **modular monolith**, not microservices. One deployable API with clear
internal seams:

```
                 ┌──────────────────────────┐
   Browser ─────▶│  Next.js 14 (App Router) │  Vercel
                 │  RSC landing · CSR app   │
                 └────────────┬─────────────┘
                              │ JSON over HTTPS, Bearer JWT
                 ┌────────────▼─────────────┐
                 │      FastAPI (async)     │  Render / Railway / Fly
                 │  routes → services → ORM │
                 └────────────┬─────────────┘
                              │ SQLAlchemy 2.0 async
                 ┌────────────▼─────────────┐
                 │  PostgreSQL 16 + pgvector│
                 │  HNSW cosine · pg_trgm   │
                 └──────────────────────────┘
```

**Layering.** Route handlers do HTTP concerns only — auth, validation,
serialization. All business logic lives in `app/services/`. Nothing but the
service layer touches the ORM.

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for the full write-up,
[`docs/crux-er-diagram.html`](docs/crux-er-diagram.html) for the 39-table ER
diagram, and [`docs/crux-schema.sql`](docs/crux-schema.sql) for the SQL.

---

## The matching engine

Profiles and problems are embedded into a shared 384-dimensional vector space,
stored in pgvector, and queried through an HNSW cosine index.

The final score is a blend, which is what lets every match explain itself:

```
score = 0.7 × cosine_similarity(vector_a, vector_b)
      + 0.3 × attribute_overlap(skills, interests, domain)
```

Two encoders are supported:

| Encoder | When | Cost |
|---------|------|------|
| `sentence-transformers/all-MiniLM-L6-v2` | `ENABLE_SEMANTIC_EMBEDDINGS=true` + `pip install -e ".[ai]"` | ~2 GB (torch) |
| Deterministic hashing encoder | default | zero extra dependencies |

The fallback is genuinely weaker semantically, but it keeps the entire pipeline
— embedding, storage, ANN search, ranking, explanation, caching — exercisable
and deployable on a small instance. Everything downstream is identical.

Matches refresh nightly (APScheduler) and immediately whenever a profile
changes.

---

## Security

| Concern | How it is handled |
|---------|-------------------|
| Passwords | bcrypt (cost 12), SHA-256 pre-hash so long passwords are not silently truncated at 72 bytes |
| Sessions | JWT access (30 min) + refresh (30 days), signed with issuer and `jti` claims |
| Account enumeration | Login always runs a hash comparison; forgot-password always returns 202 |
| Authorisation | Role dependencies (`CurrentUser` / `CurrentAdmin` / `SuperAdmin`) plus per-resource ownership checks in the services |
| SQL injection | SQLAlchemy parameter binding throughout; the one raw query casts every parameter |
| XSS | React escapes by default; user-supplied URLs reject `javascript:` / `data:` / `vbscript:` schemes |
| CSRF | Bearer tokens in headers, never cookies, so there is no ambient authority to forge |
| Rate limiting | Fixed-window per IP — 10/min on auth, 40/min on writes, 120/min on reads (Redis-backed when `REDIS_URL` is set) |
| File uploads | MIME allowlist **and** magic-number verification, size caps, generated filenames, path-traversal guard |
| Headers | CSP, HSTS, `X-Frame-Options: DENY`, `nosniff`, Referrer-Policy, Permissions-Policy |
| Audit | Every privileged action appended to `audit_logs` with actor, IP and user agent |
| Config | The app refuses to start in production with a default secret, `DEBUG=true`, or wildcard origins |

---

## Testing

```bash
# Backend — 102 tests against a real PostgreSQL
cd crux-backend
pytest                                    # unit + integration
python scripts/smoke_test.py              # 165 end-to-end checks against a running API

# Frontend
cd crux-frontend
npm run type-check
npm run check-api                         # every API call matches a backend route
npm run build
```

`scripts/smoke_test.py` walks the whole product — register, profile, post a
problem, form a team, run the board, discuss, publish a showcase, match, review,
moderate — and asserts the security properties along the way.

`npm run check-api` parses `lib/api.ts` and checks all 108 endpoints against the
backend's live OpenAPI schema, which catches the integration drift that
typechecking cannot.

---

## Deployment

Frontend on Vercel, API on Render (or Railway / Fly), PostgreSQL with pgvector
managed. Blueprints are committed: `crux-frontend/vercel.json` and
`crux-backend/render.yaml`.

Full walkthrough, including the production checklist, in
[`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md).

---

## Project layout

```
crux-backend/
├── app/
│   ├── main.py              # app factory, middleware, lifespan
│   ├── api/v1/endpoints/    # HTTP layer only
│   ├── core/                # config, security, deps, middleware, rate limiting
│   ├── db/                  # engine, session, init
│   ├── models/              # SQLAlchemy ORM
│   ├── schemas/             # Pydantic request/response
│   ├── services/            # all business logic
│   └── utils/
├── alembic/versions/        # migrations
├── scripts/                 # seed, smoke test, doc generation
└── tests/

crux-frontend/
├── app/                     # App Router pages
│   ├── auth/                # login, register, OAuth callback, password, verify
│   └── dashboard/           # the product
├── components/              # ui/ brand/ layout/ problems/ workspace/ …
├── hooks/                   # React Query data hooks
├── lib/                     # API client, store, utils
└── types/
```

---

## Branding

| Token | Value |
|-------|-------|
| Primary | `#0B6E88` |
| Secondary | `#0D2B52` |
| Accent | `#FF6B57` |
| Background | `#F8FAFC` |
| Display type | Space Grotesk |
| Body type | Inter |

The mark is a geometric **C** opening into an upward arrow — the arc is the
problem, the arrow is the team moving on it.
