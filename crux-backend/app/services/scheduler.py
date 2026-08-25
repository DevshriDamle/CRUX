"""
CRUX — Background jobs (APScheduler).

Two jobs run: a nightly embedding + match-cache refresh, and an hourly sweep
that clears expired auth tokens and stale notifications.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.core.config import settings

logger = logging.getLogger(__name__)

_scheduler: AsyncIOScheduler | None = None


def start_scheduler() -> None:
    global _scheduler
    if not settings.ENABLE_SCHEDULER:
        logger.info("Scheduler disabled (ENABLE_SCHEDULER=false)")
        return
    if _scheduler is not None:
        return

    _scheduler = AsyncIOScheduler(timezone="UTC")
    _scheduler.add_job(
        nightly_embeddings,
        trigger="cron", hour=2, minute=0,
        id="nightly_embeddings", replace_existing=True,
        max_instances=1, coalesce=True,
    )
    _scheduler.add_job(
        hourly_cleanup,
        trigger="cron", minute=15,
        id="hourly_cleanup", replace_existing=True,
        max_instances=1, coalesce=True,
    )
    _scheduler.start()
    logger.info("Scheduler started: nightly embeddings 02:00 UTC, cleanup hourly at :15")


def shutdown_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None
        logger.info("Scheduler stopped")


async def nightly_embeddings() -> None:
    from app.db.base import AsyncSessionFactory
    from app.services.matching_service import refresh_all_embeddings

    try:
        async with AsyncSessionFactory() as db:
            await refresh_all_embeddings(db)
    except Exception:
        logger.exception("Nightly embedding refresh failed")


async def hourly_cleanup() -> None:
    """Delete spent auth tokens and notifications nobody will read again."""
    from sqlalchemy import delete

    from app.db.base import AsyncSessionFactory
    from app.models.user import AuthToken, Notification

    now = datetime.now(timezone.utc)
    try:
        async with AsyncSessionFactory() as db:
            expired = await db.execute(
                delete(AuthToken).where(
                    (AuthToken.expires_at < now) | (AuthToken.used_at.is_not(None))
                )
                .execution_options(synchronize_session=False)
            )
            stale = await db.execute(
                delete(Notification).where(
                    Notification.is_read.is_(True),
                    Notification.created_at < now - timedelta(days=60),
                )
                .execution_options(synchronize_session=False)
            )
            await db.commit()
            if expired.rowcount or stale.rowcount:
                logger.info(
                    "Cleanup removed %d auth tokens and %d old notifications",
                    expired.rowcount, stale.rowcount,
                )
    except Exception:
        logger.exception("Hourly cleanup failed")
