# CRUX — Deployment

Target topology: **frontend on Vercel**, **API on Render**, **PostgreSQL 16 with
pgvector** managed. Everything below works the same on Railway or Fly.io; only
the blueprint file changes.

---

## 0. The free path, end to end

Every component below has a real free tier and none of them asks for a card.

| Layer | Service | Free tier | Catch |
|-------|---------|-----------|-------|
| Frontend | Vercel Hobby | 100GB bandwidth/mo | non-commercial use |
| API | Render free web service | 512MB / 0.1 CPU | sleeps after 15 min idle; ~50s cold start |
| Database | Neon free | 0.5GB, pgvector included | autosuspends; wakes in ~1s |

Render also offers a free Postgres, but **it is deleted after 30 days** — which
is why the blueprint points at Neon instead.

### Step 1 — Neon

Create a project at <https://neon.tech> (Postgres 16). **Pick the region you
will run the API in, not the one nearest you** — see below. Copy the connection
string; it looks like:

```
postgresql://user:pass@ep-xxx-123.us-east-2.aws.neon.tech/neondb?sslmode=require&channel_binding=require
```

Paste it verbatim. `sslmode` and `channel_binding` are libpq-only parameters
that asyncpg rejects outright, so the app strips them on load and substitutes
the `ssl=require` argument asyncpg does understand. You do not need to hand-edit
the URL.

pgvector ships with Neon, but the extension still has to be enabled once. The
migration does it for you (`CREATE EXTENSION IF NOT EXISTS vector`).

### Region: co-locate the API and the database

Put the Render service and the Neon project in the same region. This is the
single largest performance lever in the whole deployment, and it is easy to get
wrong because the instinct is to pick the region nearest *you*.

A request handler here issues dozens of sequential queries, so wall-clock time
is roughly `queries x round-trip`. Measured against a Neon project 254ms away,
`POST /teams` took **35 seconds** and returned 201 — a correct response the
client had already given up on. In-region, that round trip is about 1ms.

`render.yaml` pins `region: singapore` to match a Neon project in
`ap-southeast-1`, chosen because this deployment's users are in India. If you
create your database somewhere else, change both:

| Neon region | Render `region:` |
|-------------|------------------|
| `us-east-2` (Ohio) | `ohio` |
| `us-east-1` (Virginia) | `virginia` |
| `us-west-2` (Oregon) | `oregon` |
| `eu-central-1` (Frankfurt) | `frankfurt` |
| `ap-southeast-1` (Singapore) | `singapore` |

Render defaults to Oregon when `region:` is absent, which pairs badly with the
`us-east-2` default most Neon signups land on.

Pick the region nearest your **users**, then match the database to it. Serving
users in India from Singapore is roughly 70ms per API call, against 250ms from
Ohio. Note that Neon and Render name the same place differently — Neon uses AWS
codes (`ap-southeast-1`), Render uses plain names (`singapore`).

Your own distance from the database only affects tooling you run locally
(`alembic`, `seed.py`, `smoke_test.py`) — slow, but harmless. It is the *API's*
distance that users feel.

### Step 2 — API on Render

New → Blueprint → point at this repo. `crux-backend/render.yaml` declares a free
Docker service. Set the values marked `sync: false` when prompted — at minimum
`DATABASE_URL`. Leave the rest until step 4, when you know your URLs.

The blueprint sets `RUN_MIGRATIONS_ON_START=true`, so the container runs
`alembic upgrade head` before uvicorn binds. Render's free plan has no
pre-deploy hook, which is why migration happens in the entrypoint
(`scripts/start.sh`) rather than as a separate step.

To load the demo dataset, set `SEED_ON_START=true` for one deploy, then set it
back to `false`. The seed is idempotent, so a redeploy will not duplicate rows.

### Step 3 — Frontend on Vercel

Import the repo, set the root directory to `crux-frontend`, and add:

```
NEXT_PUBLIC_API_URL=https://crux-api.onrender.com     # no trailing slash
NEXT_PUBLIC_APP_URL=https://your-app.vercel.app
```

These are inlined at build time, so **changing them requires a redeploy**, not
just a restart.

### Step 4 — Close the loop

Back on Render, now that both domains exist:

```
ALLOWED_ORIGINS=https://your-app.vercel.app     # exact origin, no trailing slash
ALLOWED_HOSTS=crux-api.onrender.com             # hostname only, no scheme
FRONTEND_URL=https://your-app.vercel.app
```

Getting `ALLOWED_ORIGINS` wrong is the single most common failure: the browser
reports it as a CORS error, which reads like a frontend bug but is set on the
API. The origin must match scheme, host and port exactly.

### What the free tier costs you

- **Cold starts.** The first request after 15 idle minutes waits ~50s while
  Render wakes the container. Logging in feels broken but is not. A cron ping
  every 14 minutes keeps it warm if that matters.
- **Uploads are ephemeral.** The free plan has no persistent disk, so files
  written to `/app/uploads` disappear on restart. For durable uploads set
  `STORAGE_PROVIDER=s3` with Cloudflare R2 (free tier, S3-compatible — set
  `AWS_ENDPOINT_URL` to your R2 endpoint).
- **No semantic embeddings.** `ENABLE_SEMANTIC_EMBEDDINGS=true` pulls ~3GB of
  torch, well past the 512MB instance. The deterministic hashing encoder runs
  the entire matching pipeline instead — weaker semantically, identical
  everywhere downstream.

---

## 1. Database

Any PostgreSQL 16+ with the `vector` extension available. Verified options:

| Provider | pgvector | Notes |
|----------|----------|-------|
| Neon | yes | Free tier, no expiry. What `render.yaml` expects |
| Render PostgreSQL | yes | Free instance is **deleted after 30 days** |
| Supabase | yes | Use the **direct** connection string for migrations, the pooler for the app |
| Railway | yes | Add the pgvector plugin |
| RDS | 15.4+ | Enable `vector` in the parameter group |

The app accepts `postgres://` and `postgresql://` URLs and rewrites them to the
async driver, so a provider's default connection string works as-is. It also
strips the libpq-only query parameters providers append — `sslmode`,
`channel_binding`, `pgbouncer` — which asyncpg would otherwise reject with
`TypeError: connect() got an unexpected keyword argument 'sslmode'`, and
re-adds `ssl=require` when the original asked for TLS.

Transaction-pooled endpoints (Neon `-pooler`, Supabase pooler) are detected from
the host name and switch to `NullPool` with prepared-statement caching disabled.
Set `DATABASE_POOLED=true` for a pooler that naming convention misses.

Create the schema once:

```bash
DATABASE_URL="postgresql://…" alembic upgrade head
```

The migration creates the `vector`, `pg_trgm` and `uuid-ossp` extensions, all 39
tables, and the HNSW and GIN indexes. If your provider does not allow
`CREATE EXTENSION` from the app role, create the three extensions as a superuser
first — the migration is written to tolerate them already existing.

---

## 2. API

### Render (blueprint)

`crux-backend/render.yaml` is committed. Connect the repo in the Render
dashboard and it provisions a free Docker web service. It does **not** provision
a database — bring your own connection string (see §0) so the data outlives
Render's 30-day free-Postgres window.

Set the values marked `sync: false`:

```
DATABASE_URL         postgresql://…@ep-….neon.tech/neondb?sslmode=require
ALLOWED_ORIGINS      https://your-app.vercel.app
ALLOWED_HOSTS        crux-api.onrender.com
FRONTEND_URL         https://your-app.vercel.app
ADMIN_EMAILS         you@example.com
```

Plus storage, email and Google OAuth credentials if you are using them.

The blueprint runs migrations on boot (`RUN_MIGRATIONS_ON_START=true`) because
Render's free plan has no pre-deploy hook. On a paid plan you may prefer to set
that to `false` and use a `preDeployCommand` instead, so a failed migration
fails the deploy rather than crash-looping the container.

### Docker (anywhere)

```bash
cd crux-backend
docker build -t crux-api .
docker run -p 8000:8000 --env-file .env crux-api
```

The image is multi-stage and non-root, excludes torch by default (~200 MB), and
reads `$PORT` so it drops into any managed platform. Its entrypoint,
`scripts/start.sh`, optionally migrates and seeds before exec'ing uvicorn:

```bash
docker run -p 8000:8000 --env-file .env   -e RUN_MIGRATIONS_ON_START=true   -e SEED_ON_START=true   crux-api
```

Both default to off, so a plain `docker compose up` never changes your schema. For semantic embeddings:

```bash
docker build --build-arg INSTALL_AI=1 -t crux-api .
# and set ENABLE_SEMANTIC_EMBEDDINGS=true
```

That image is roughly 3 GB and wants at least 2 GB of RAM. On a small instance,
leave it off — the hashing encoder keeps every matching feature working.

### Required production environment

```bash
APP_ENV=production
DEBUG=false
SECRET_KEY=<64 hex chars>          # python -c "import secrets; print(secrets.token_hex(32))"
DATABASE_URL=postgresql://…
ALLOWED_ORIGINS=https://your-frontend-domain      # no wildcard
ALLOWED_HOSTS=your-api-domain                     # no wildcard
FRONTEND_URL=https://your-frontend-domain
AUTO_CREATE_TABLES=false                          # Alembic owns the schema
ENABLE_DOCS=false                                 # optional: hide /docs
```

**The app refuses to boot** with `APP_ENV=production` if `SECRET_KEY` is a
default or under 32 characters, `DEBUG` is true, or origins/hosts are wildcards.
That is deliberate — a misconfigured deploy fails loudly at startup rather than
quietly serving an insecure API.

### Optional

| Variable | Effect when set |
|----------|-----------------|
| `REDIS_URL` | Rate limits shared across replicas instead of per instance |
| `SMTP_HOST` / `SMTP_USER` / `SMTP_PASSWORD` | Real email; otherwise messages are logged |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | Google sign-in appears in the UI |
| `STORAGE_PROVIDER=s3` + AWS keys | Uploads to S3/R2 instead of local disk |
| `ENABLE_SCHEDULER=false` | Disables background jobs on this instance |
| `WEB_CONCURRENCY` | Uvicorn worker count (default 2) |

### Scaling past one instance

Local disk and the in-process scheduler are the two things that do not
replicate:

1. Set `STORAGE_PROVIDER=s3` — local uploads are per container.
2. Set `REDIS_URL` — otherwise each replica rate-limits independently.
3. Set `ENABLE_SCHEDULER=false` on all but one instance, so the nightly
   re-embed does not run N times.

---

## 3. Frontend

### Vercel

Import the repo, set the root directory to `crux-frontend`, and add:

```
NEXT_PUBLIC_API_URL=https://your-api-domain
NEXT_PUBLIC_APP_URL=https://your-app.vercel.app
```

Both are inlined into the browser bundle at build time — **never put a secret in
a `NEXT_PUBLIC_*` variable**, and rebuild after changing them.

`vercel.json` sets the security headers. `next.config.js` sets them too, so
self-hosting via `next start` behaves the same.

### Self-hosting

```bash
cd crux-frontend
npm ci
npm run build
npm run start          # defaults to port 3000
```

---

## 4. Google OAuth

In the Google Cloud console, create an OAuth 2.0 Web client and set:

| Field | Value |
|-------|-------|
| Authorised JavaScript origins | `https://your-app.vercel.app` |
| Authorised redirect URIs | `https://your-app.vercel.app/auth/callback` |

The redirect points at the **frontend**, which posts the code to the API. Then
set `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` and
`GOOGLE_REDIRECT_URI=https://your-app.vercel.app/auth/callback` on the API. The
sign-in button appears automatically once `/auth/config` reports it is
configured.

---

## 5. First-run checklist

```bash
# 1. Schema
DATABASE_URL="postgresql://…" alembic upgrade head

# 2. Make yourself an admin — set on the API, then restart
ADMIN_EMAILS=you@example.com

# 3. Register at https://your-app/auth/register with that address.
#    Restart the API once and the role is applied on boot.

# 4. Verify
curl https://your-api-domain/health        # {"status":"ok"}
curl https://your-api-domain/health/ready  # database, pgvector, storage, email
```

`/health` is a liveness probe and never touches the database. `/health/ready`
is the readiness probe and reports whether pgvector loaded, which storage
backend is active, and whether email is configured.

---

## 6. Production checklist

**Security**

- [ ] `SECRET_KEY` is unique and 64 hex characters
- [ ] `APP_ENV=production`, `DEBUG=false`
- [ ] `ALLOWED_ORIGINS` and `ALLOWED_HOSTS` name real domains, no `*`
- [ ] HTTPS everywhere (HSTS is emitted automatically in production)
- [ ] `ENABLE_DOCS=false` unless the API is meant to be publicly explorable
- [ ] Database credentials are not the defaults from `.env.example`

**Correctness**

- [ ] `alembic upgrade head` ran; `AUTO_CREATE_TABLES=false`
- [ ] `/health/ready` reports `pgvector: true`
- [ ] `STORAGE_PROVIDER=s3` if running more than one instance
- [ ] SMTP configured, or you accept that verification links only appear in logs

**Operations**

- [ ] Database backups enabled
- [ ] `REDIS_URL` set if running replicas
- [ ] Exactly one instance has `ENABLE_SCHEDULER=true`
- [ ] Log aggregation captures the request-id line the API emits per request

---

## 7. Troubleshooting

| Symptom | Cause | Fix |
|---------|-------|-----|
| `type "vector" does not exist` | Extension missing | `CREATE EXTENSION vector;` as a superuser, then re-run the migration |
| `TypeError: connect() got an unexpected keyword argument 'sslmode'` | A libpq-only parameter reached asyncpg | Handled automatically now; if you see it, `DATABASE_URL` was passed to asyncpg without going through `Settings` |
| Health check fails, deploy never goes live | `ALLOWED_HOSTS` rejected the platform's probe with 400 | Loopback and `RENDER_EXTERNAL_HOSTNAME` are trusted automatically; confirm `ALLOWED_HOSTS` is a bare hostname with no `https://` or trailing slash |
| First request after idle takes ~50s | Render free instance was asleep | Expected. Ping `/health` every 14 min to keep it warm, or move to a paid instance |
| Uploaded files vanish after a restart | Free plan has no persistent disk | Set `STORAGE_PROVIDER=s3` (Cloudflare R2 works and has a free tier) |
| Login works locally but not deployed, "invalid credentials" | The deployed database is a different, empty one | Seed it once with `SEED_ON_START=true`, or register a fresh account against the deployed API |
| Frontend shows "Cannot reach the server" | `NEXT_PUBLIC_API_URL` wrong, or CORS | Check the value and that the frontend origin is in `ALLOWED_ORIGINS`; rebuild after changing |
| 403 on every dashboard call | Token expired and refresh failed | Sign in again; check clock skew between API and client |
| Startup fails with "Refusing to start" | Production validator caught insecure config | Read the listed problems — each one names the variable |
| Matches are empty | No skills or interests on the profile | Complete the profile, or `POST /matches/refresh` |
| `MissingGreenlet` in logs | A relationship was read without an eager load | Add the `selectinload` to the service query |
| Rate limited during load testing | Fixed-window limits | Raise `RATE_LIMIT_PER_MINUTE` / `WRITE_RATE_LIMIT_PER_MINUTE` for the test |

---

## 8. Backup and restore

```bash
# Backup
pg_dump "$DATABASE_URL" --format=custom --file=crux-$(date +%F).dump

# Restore
pg_restore --dbname="$DATABASE_URL" --clean --if-exists crux-2026-08-24.dump
```

Embeddings are stored, not derived, so a restore is complete. If you ever change
the embedding model, rebuild them from the admin panel
(**Admin → Operations → Re-index**) or `POST /admin/reindex-embeddings`.
