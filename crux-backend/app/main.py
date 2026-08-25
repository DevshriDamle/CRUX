"""
CRUX Backend — FastAPI application entry point.

    Problem -> People -> Team -> Solution
"""
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.core.middleware import register_middleware
from app.core.rate_limit import close_limiter, init_limiter
from app.db.base import engine
from app.db.init_db import init_db, pgvector_available

logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s %(levelname)-8s %(name)s | %(message)s",
)
logger = logging.getLogger("crux")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting CRUX API (%s)", settings.APP_ENV)

    init_limiter()
    try:
        await init_db()
    except Exception:
        # A failed migration must not silently produce a half-working API.
        logger.exception("Database initialisation failed")
        raise

    from app.services.scheduler import shutdown_scheduler, start_scheduler

    start_scheduler()

    from app.services.matching_service import semantic_encoder_active

    logger.info(
        "Matching engine: %s | pgvector: %s",
        "sentence-transformers" if semantic_encoder_active() else "hashing encoder",
        "available" if pgvector_available() else "MISSING",
    )

    yield

    shutdown_scheduler()
    await close_limiter()
    await engine.dispose()
    logger.info("CRUX API stopped")


app = FastAPI(
    title="CRUX API",
    description=(
        "Problem-first collaboration platform - Turning Problems into Teams.\n\n"
        "All errors share one envelope: "
        '`{"error": {"code": "...", "message": "..."}}`.'
    ),
    version="1.0.0",
    docs_url="/docs" if settings.ENABLE_DOCS else None,
    redoc_url="/redoc" if settings.ENABLE_DOCS else None,
    openapi_url="/openapi.json" if settings.ENABLE_DOCS else None,
    lifespan=lifespan,
)

# -- MIDDLEWARE -------------------------------------------------
# CORS is added last so it runs first and can answer preflights directly.
register_middleware(app)

if settings.ALLOWED_HOSTS and "*" not in settings.ALLOWED_HOSTS:
    # Container and platform health probes address the app over loopback, so a
    # strict ALLOWED_HOSTS would answer them 400 and the deploy would never be
    # marked healthy. Loopback is always permitted; it is not reachable from
    # outside the container, and /health discloses nothing sensitive.
    #
    # Render also injects the public hostname, so a blueprint that has not had
    # ALLOWED_HOSTS filled in yet still serves its own domain correctly.
    _trusted_hosts = list(settings.ALLOWED_HOSTS)
    for _host in ("localhost", "127.0.0.1", "::1", os.getenv("RENDER_EXTERNAL_HOSTNAME", "")):
        if _host and _host not in _trusted_hosts:
            _trusted_hosts.append(_host)

    app.add_middleware(TrustedHostMiddleware, allowed_hosts=_trusted_hosts)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    expose_headers=["X-Request-ID", "X-RateLimit-Remaining"],
    max_age=600,
)

# -- EXCEPTION HANDLERS -----------------------------------------
register_exception_handlers(app)

# -- ROUTERS ----------------------------------------------------
app.include_router(api_router, prefix="/api/v1")

# -- STATIC UPLOADS (local storage only) ------------------------
if settings.STORAGE_PROVIDER == "local":
    upload_dir = Path(settings.LOCAL_UPLOAD_DIR)
    upload_dir.mkdir(parents=True, exist_ok=True)
    app.mount("/uploads", StaticFiles(directory=str(upload_dir)), name="uploads")


# -- HEALTH -----------------------------------------------------
@app.get("/health", tags=["Health"])
async def health_check():
    """Liveness probe - never touches the database."""
    return JSONResponse(
        {"status": "ok", "service": "crux-api", "version": "1.0.0", "env": settings.APP_ENV}
    )


@app.get("/health/ready", tags=["Health"])
async def readiness_check():
    """Readiness probe - verifies the database is reachable."""
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        database = "ok"
    except Exception as exc:
        logger.warning("Readiness check failed: %s", exc)
        return JSONResponse(
            status_code=503,
            content={"status": "degraded", "database": "unreachable"},
        )

    return JSONResponse(
        {
            "status": "ok",
            "database": database,
            "pgvector": pgvector_available(),
            "storage": settings.STORAGE_PROVIDER,
            "email": settings.email_configured,
        }
    )


@app.get("/", include_in_schema=False)
async def root():
    return JSONResponse(
        {
            "name": "CRUX API",
            "tagline": "Turning Problems into Teams",
            "version": "1.0.0",
            "docs": "/docs" if settings.ENABLE_DOCS else None,
            "health": "/health",
        }
    )
