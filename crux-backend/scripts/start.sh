#!/bin/sh
# CRUX API — container entrypoint.
#
# Managed platforms (Render, Fly, Koyeb, Railway) inject $PORT and give the
# free tier no pre-deploy hook, so schema migration has to happen here, once,
# before the workers start accepting traffic.
#
#   RUN_MIGRATIONS_ON_START=true   alembic upgrade head before boot
#   SEED_ON_START=true             load demo data if the database is empty
#
# Both default to off so a local `docker compose up` never mutates a schema
# behind your back.

set -e

if [ "${RUN_MIGRATIONS_ON_START}" = "true" ]; then
    echo "==> alembic upgrade head"
    alembic upgrade head
fi

if [ "${SEED_ON_START}" = "true" ]; then
    # seed.py is idempotent: it no-ops when the demo rows already exist, so a
    # restart or redeploy will not duplicate anything.
    echo "==> seeding demo data (idempotent)"
    python scripts/seed.py || echo "!! seed failed; continuing without demo data"
fi

# Render's free instance is 512MB / 0.1 CPU — a single worker is the right
# shape there. WEB_CONCURRENCY overrides it on anything larger.
echo "==> starting uvicorn on port ${PORT:-8000} with ${WEB_CONCURRENCY:-1} worker(s)"
exec uvicorn app.main:app \
    --host 0.0.0.0 \
    --port "${PORT:-8000}" \
    --workers "${WEB_CONCURRENCY:-1}" \
    --proxy-headers \
    --forwarded-allow-ips='*'
