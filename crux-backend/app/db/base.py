"""
CRUX — Async SQLAlchemy engine + session factory.
"""
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.pool import NullPool

from app.core.config import settings

# Serverless/pooled Postgres (pgbouncer, Neon, Supabase pooler) breaks prepared
# statement caching, so disable it there and skip client-side pooling.
#
# The `pgbouncer=true` query parameter is stripped from DATABASE_URL before it
# reaches asyncpg (it rejects unknown connect kwargs), so detection keys off the
# host name, with DATABASE_POOLED as the explicit override for anything else.
_is_pooled = settings.DATABASE_POOLED or any(
    hint in settings.DATABASE_URL for hint in ("-pooler.", "pooler.supabase", "pgbouncer")
)

_engine_kwargs: dict = {
    "echo": settings.DATABASE_ECHO,
    "future": True,
    "pool_pre_ping": True,
}
if _is_pooled:
    _engine_kwargs["poolclass"] = NullPool
    _engine_kwargs["connect_args"] = {"statement_cache_size": 0}
else:
    _engine_kwargs["pool_size"] = settings.DATABASE_POOL_SIZE
    _engine_kwargs["max_overflow"] = settings.DATABASE_MAX_OVERFLOW
    _engine_kwargs["pool_recycle"] = 1800

engine = create_async_engine(settings.DATABASE_URL, **_engine_kwargs)

AsyncSessionFactory = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


class Base(DeclarativeBase):
    """
    Base class for all ORM models.

    `eager_defaults` makes SQLAlchemy fetch server-generated values (created_at,
    updated_at, and anything else with a server_default / onupdate) via RETURNING
    at flush time. Without it those attributes are left expired after a write,
    and reading them during response serialization would trigger lazy IO from a
    sync context - which raises MissingGreenlet under asyncio.
    """

    __mapper_args__ = {"eager_defaults": True}


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency - one session per request, committed on success."""
    async with AsyncSessionFactory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
