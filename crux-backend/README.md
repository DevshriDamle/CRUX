# CRUX API

FastAPI + PostgreSQL/pgvector backend for CRUX.

```
app/
├── main.py              app assembly, middleware stack, lifespan
├── api/v1/
│   ├── router.py        aggregates every endpoint module
│   └── endpoints/       HTTP layer only — no business logic
├── core/
│   ├── config.py        settings, production safety validator
│   ├── security.py      bcrypt, JWT, opaque tokens, OAuth state
│   ├── dependencies.py  DB session, current user, roles, pagination
│   ├── middleware.py    request id, security headers, rate limit, body cap
│   ├── rate_limit.py    fixed-window limiter (Redis or in-process)
│   └── exceptions.py    error types and the single response envelope
├── db/
│   ├── base.py          async engine, session factory, declarative Base
│   └── init_db.py       extensions, tables, indexes, lookup seeding
├── models/              SQLAlchemy ORM (user, problem, moderation, embedding)
├── schemas/             Pydantic request/response models
├── services/            all business logic
└── utils/
```

## Running it

```bash
docker compose up -d db           # Postgres 16 + pgvector on :5433

python -m venv .venv
.venv/Scripts/activate            # or: source .venv/bin/activate
pip install -e ".[dev]"

cp .env.example .env
alembic upgrade head
python scripts/seed.py            # optional demo data

uvicorn app.main:app --reload
```

- API — <http://localhost:8000>
- Interactive docs — <http://localhost:8000/docs>
- Liveness — `/health` · Readiness — `/health/ready`

## Testing

```bash
pytest                            # 102 tests against real PostgreSQL
pytest tests/test_teams.py -v     # one module
python scripts/smoke_test.py      # 165 end-to-end checks against a running API
```

Tests create and drop a `crux_test` database. Override with `TEST_DATABASE_URL`.

## Scripts

| Script | What it does |
|--------|--------------|
| `scripts/seed.py` | Realistic demo data — 8 people, 8 problems, 3 teams with boards and chat, discussions, a published showcase. `--reset` rebuilds it. |
| `scripts/smoke_test.py` | Walks every feature against a running server and asserts security properties. |
| `scripts/generate_docs.py` | Regenerates `docs/crux-er-diagram.html` from the ORM metadata. |

## Migrations

```bash
alembic upgrade head                              # apply
alembic revision --autogenerate -m "add x"        # create after a model change
alembic downgrade -1                              # roll back one
```

`AUTO_CREATE_TABLES=true` (the dev default) calls `create_all` on boot so a
fresh clone works without a migration step. Set it to `false` in production and
let Alembic own the schema.

## The matching engine

Set `ENABLE_SEMANTIC_EMBEDDINGS=false` (the default) and the engine uses a
deterministic hashing encoder — no torch, no model download, and the whole
pipeline still runs end to end. For real semantics:

```bash
pip install -e ".[ai]"            # pulls sentence-transformers + torch (~2 GB)
# then set ENABLE_SEMANTIC_EMBEDDINGS=true
```

`GET /api/v1/matches/engine` reports which encoder is live.

## Conventions

**Errors** always use one envelope, so the frontend parses them uniformly:

```json
{"error": {"code": "NOT_FOUND", "message": "Problem not found"}}
```

Validation failures add `details: [{"field": "...", "message": "..."}]`.

**Lists** always use one page envelope:

```json
{"total": 42, "page": 1, "page_size": 20, "items": [...]}
```

**Slugs or UUIDs.** Problem, team and showcase routes accept either, so links
survive a rename.

**Async ORM.** Two rules matter and both are enforced by convention in this
codebase: eager-load anything a response model reads (an unloaded relationship
serializes as `null`, never a 500), and put
`.execution_options(synchronize_session=False)` on bulk UPDATE/DELETE. See
`docs/ARCHITECTURE.md` for why.
