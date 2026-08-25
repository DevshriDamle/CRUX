"""
Shared pytest fixtures.

Tests run against a real PostgreSQL database (pgvector types and the vector
operators have no SQLite equivalent). Point TEST_DATABASE_URL at a scratch
database; the schema is created once per session and dropped at the end.

    docker compose up -d db
    pytest
"""
from __future__ import annotations

import os
import uuid
from typing import AsyncIterator

import pytest
import pytest_asyncio

# Configure the app for testing before anything imports settings.
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("SECRET_KEY", "test-secret-key-that-is-long-enough-for-tests")
os.environ.setdefault("RATE_LIMIT_ENABLED", "false")
os.environ.setdefault("ENABLE_SCHEDULER", "false")
os.environ.setdefault("ENABLE_SEMANTIC_EMBEDDINGS", "false")
os.environ.setdefault("EMAIL_ENABLED", "false")
os.environ.setdefault("SEED_LOOKUPS_ON_STARTUP", "false")
os.environ.setdefault(
    "DATABASE_URL",
    os.environ.get(
        "TEST_DATABASE_URL",
        "postgresql+asyncpg://crux:crux_password@localhost:5433/crux_test",
    ),
)

from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine  # noqa: E402
from sqlalchemy.pool import NullPool  # noqa: E402

import app.models  # noqa: F401,E402 - registers models on Base.metadata
from app.core.config import settings  # noqa: E402
from app.db.base import Base, get_db  # noqa: E402
from app.db.init_db import seed_lookups  # noqa: E402
from app.main import app as fastapi_app  # noqa: E402

TEST_DATABASE_URL = settings.DATABASE_URL


@pytest.fixture(scope="session")
def anyio_backend() -> str:
    return "asyncio"


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def engine():
    """Create the schema once for the whole run, then tear it down."""
    admin_url = TEST_DATABASE_URL.rsplit("/", 1)[0] + "/postgres"
    database_name = TEST_DATABASE_URL.rsplit("/", 1)[1]

    admin_engine = create_async_engine(admin_url, isolation_level="AUTOCOMMIT")
    async with admin_engine.connect() as conn:
        exists = await conn.execute(
            text("SELECT 1 FROM pg_database WHERE datname = :name"),
            {"name": database_name},
        )
        if exists.scalar() is None:
            await conn.execute(text(f'CREATE DATABASE "{database_name}"'))
    await admin_engine.dispose()

    # NullPool: pooled asyncpg connections are bound to the event loop that
    # created them. Without it, a connection opened while building the schema
    # gets reused from a test's loop and asyncpg raises "attached to a
    # different loop".
    test_engine = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)

    async with test_engine.begin() as conn:
        for extension in ("vector", "pg_trgm"):
            await conn.execute(text(f'CREATE EXTENSION IF NOT EXISTS "{extension}"'))
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    yield test_engine

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await test_engine.dispose()


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def session_factory(engine):
    factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    # Lookup rows (skills, interests, domains, badges) are reference data every
    # test relies on, so seed them once.
    import app.db.init_db as init_db_module

    original = init_db_module.AsyncSessionFactory
    init_db_module.AsyncSessionFactory = factory
    try:
        await seed_lookups()
    finally:
        init_db_module.AsyncSessionFactory = original
    return factory


@pytest_asyncio.fixture
async def db(session_factory) -> AsyncIterator[AsyncSession]:
    async with session_factory() as session:
        yield session
        await session.rollback()


@pytest_asyncio.fixture
async def client(session_factory) -> AsyncIterator[AsyncClient]:
    """An HTTP client wired to the app, with the DB dependency overridden."""

    async def override_get_db() -> AsyncIterator[AsyncSession]:
        async with session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    fastapi_app.dependency_overrides[get_db] = override_get_db

    transport = ASGITransport(app=fastapi_app)
    async with AsyncClient(transport=transport, base_url="http://test/api/v1") as http:
        yield http

    fastapi_app.dependency_overrides.clear()


# -- HELPERS ----------------------------------------------------
def unique_suffix() -> str:
    return uuid.uuid4().hex[:8]


async def register_user(client: AsyncClient, **overrides) -> dict:
    """Register a user and return `{tokens, payload, headers}`."""
    suffix = unique_suffix()
    payload = {
        "email": f"user{suffix}@example.com",
        "username": f"user{suffix}",
        "full_name": f"Test User {suffix}",
        "password": "TestPass123",
        **overrides,
    }
    response = await client.post("/auth/register", json=payload)
    assert response.status_code == 201, response.text
    tokens = response.json()
    return {
        "payload": payload,
        "tokens": tokens,
        "headers": {"Authorization": f"Bearer {tokens['access_token']}"},
    }


@pytest_asyncio.fixture
async def user(client: AsyncClient) -> dict:
    return await register_user(client)


@pytest_asyncio.fixture
async def other_user(client: AsyncClient) -> dict:
    return await register_user(client)


@pytest_asyncio.fixture
async def problem(client: AsyncClient, user: dict) -> dict:
    """A published problem owned by `user`."""
    domains = (await client.get("/domains")).json()
    skills = (await client.get("/skills")).json()

    response = await client.post(
        "/problems",
        headers=user["headers"],
        json={
            "title": f"Test problem {unique_suffix()} needing collaborators",
            "description": (
                "A sufficiently long description of a real problem so that the "
                "minimum length validation passes without any trouble at all."
            ),
            "domain_id": domains[0]["id"],
            "impact_category": "social",
            "duration": "3_6_months",
            "expected_team_size": 4,
            "is_remote": True,
            "skill_ids": [skills[0]["id"], skills[1]["id"]],
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


@pytest_asyncio.fixture
async def team(client: AsyncClient, user: dict, problem: dict) -> dict:
    response = await client.post(
        "/teams",
        headers=user["headers"],
        json={
            "problem_id": problem["id"],
            "name": f"Team {unique_suffix()}",
            "mission": "Testing the workspace end to end.",
            "max_size": 5,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()
