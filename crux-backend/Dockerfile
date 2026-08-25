# CRUX API — multi-stage build.
#
# The default image excludes torch: the matching engine falls back to its
# deterministic hashing encoder, which keeps the image ~200MB instead of ~3GB.
# For semantic embeddings, build with:
#     docker build --build-arg INSTALL_AI=1 -t crux-api .
# and set ENABLE_SEMANTIC_EMBEDDINGS=true.

FROM python:3.12-slim AS builder

ARG INSTALL_AI=0

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /build

RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml README.md ./
COPY app ./app

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

RUN pip install --upgrade pip setuptools wheel \
    && if [ "$INSTALL_AI" = "1" ]; then pip install ".[ai]"; else pip install "."; fi


FROM python:3.12-slim AS runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/opt/venv/bin:$PATH"

RUN apt-get update && apt-get install -y --no-install-recommends \
        curl \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10001 crux

COPY --from=builder /opt/venv /opt/venv

WORKDIR /app
COPY --chown=crux:crux app ./app
COPY --chown=crux:crux alembic ./alembic
COPY --chown=crux:crux alembic.ini ./
COPY --chown=crux:crux scripts ./scripts

RUN mkdir -p /app/uploads && chown -R crux:crux /app/uploads

USER crux

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
    CMD curl -fsS "http://localhost:${PORT:-8000}/health" || exit 1

# The entrypoint optionally runs migrations/seed, then execs uvicorn. It reads
# $PORT (managed platforms inject it) and defaults to 8000 for local runs.
# Invoked via `sh` so a missing exec bit on a Windows checkout cannot break it.
CMD ["sh", "/app/scripts/start.sh"]
