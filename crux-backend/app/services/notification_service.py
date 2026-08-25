"""
CRUX — Notification Service.

Writes the in-app notification row and, for the types worth interrupting
someone's inbox over, fans out an email. Email delivery is fired off as a
background task so the request never waits on SMTP.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Iterable, Optional, Sequence
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import Notification, User

logger = logging.getLogger(__name__)

# Notification types.
TEAM_INVITE       = "team_invite"
JOIN_REQUEST      = "join_request"
JOIN_ACCEPTED     = "join_accepted"
JOIN_REJECTED     = "join_rejected"
INVITE_ACCEPTED   = "invite_accepted"
INVITE_DECLINED   = "invite_declined"
NEW_MATCH         = "ai_match"
TASK_ASSIGNED     = "task_assigned"
COMMENT_MENTION   = "comment_mention"
COMMENT_REPLY     = "comment_reply"
DISCUSSION_REPLY  = "discussion_reply"
REVIEW_RECEIVED   = "review_received"
BADGE_AWARDED     = "badge_awarded"
MEMBER_REMOVED    = "member_removed"
SHOWCASE_PUBLISHED = "showcase_published"
REPORT_RESOLVED   = "report_resolved"

# Only these interrupt someone by email; the rest stay in-app.
EMAIL_WORTHY = {
    TEAM_INVITE, JOIN_REQUEST, JOIN_ACCEPTED, REVIEW_RECEIVED, COMMENT_MENTION,
}


class NotificationService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def send(
        self,
        user_id: UUID,
        notif_type: str,
        title: str,
        body: str = "",
        action_url: Optional[str] = None,
        metadata: Optional[dict] = None,
        email: Optional[bool] = None,
    ) -> Notification:
        """Create a notification. `email=None` uses the per-type default."""
        notification = Notification(
            user_id=user_id,
            type=notif_type,
            title=title,
            body=body or None,
            action_url=action_url,
            metadata_=metadata,
        )
        self.db.add(notification)
        await self.db.flush()

        should_email = EMAIL_WORTHY.__contains__(notif_type) if email is None else email
        if should_email:
            await self._queue_email(user_id, title, body, action_url)
        return notification

    async def send_bulk(
        self,
        user_ids: Iterable[UUID],
        notif_type: str,
        title: str,
        body: str = "",
        action_url: Optional[str] = None,
        exclude: Optional[Sequence[UUID]] = None,
    ) -> None:
        skip = set(exclude or ())
        for user_id in user_ids:
            if user_id in skip:
                continue
            await self.send(user_id, notif_type, title, body, action_url)

    async def _queue_email(
        self, user_id: UUID, title: str, body: str, action_url: Optional[str]
    ) -> None:
        """Look up the recipient and dispatch the email without blocking."""
        try:
            result = await self.db.execute(
                select(User.email, User.full_name, User.is_active).where(User.id == user_id)
            )
            row = result.first()
            if not row or not row.is_active:
                return

            from app.services.email_service import send_email

            # Detached from the request lifecycle on purpose: a slow SMTP server
            # must not slow down (or fail) the API call that triggered it.
            task = asyncio.create_task(
                send_email(
                    to=row.email,
                    template="notification",
                    context={
                        "name": row.full_name,
                        "title": title,
                        "body": body,
                        "action_url": action_url,
                    },
                )
            )
            _background_tasks.add(task)
            task.add_done_callback(_background_tasks.discard)
        except Exception:
            logger.exception("Failed to queue notification email for user %s", user_id)

    # -- QUERIES ------------------------------------------------
    async def get_for_user(
        self, user_id: UUID, unread_only: bool = False, pagination=None
    ) -> list[Notification]:
        query = select(Notification).where(Notification.user_id == user_id)
        if unread_only:
            query = query.where(Notification.is_read.is_(False))
        query = query.order_by(Notification.created_at.desc())
        if pagination is not None:
            query = query.offset(pagination.offset).limit(pagination.page_size)
        else:
            query = query.limit(50)
        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def count_for_user(self, user_id: UUID, unread_only: bool = False) -> int:
        query = select(func.count(Notification.id)).where(Notification.user_id == user_id)
        if unread_only:
            query = query.where(Notification.is_read.is_(False))
        return (await self.db.execute(query)).scalar_one()

    async def mark_read(self, notification_id: UUID, user_id: UUID) -> bool:
        result = await self.db.execute(
            update(Notification)
            .where(Notification.id == notification_id, Notification.user_id == user_id)
            .values(is_read=True)
            .execution_options(synchronize_session=False)
        )
        return result.rowcount > 0

    async def mark_all_read(self, user_id: UUID) -> int:
        result = await self.db.execute(
            update(Notification)
            .where(Notification.user_id == user_id, Notification.is_read.is_(False))
            .values(is_read=True)
            .execution_options(synchronize_session=False)
        )
        return result.rowcount

    async def delete(self, notification_id: UUID, user_id: UUID) -> bool:
        from sqlalchemy import delete as sql_delete

        result = await self.db.execute(
            sql_delete(Notification).where(
                Notification.id == notification_id, Notification.user_id == user_id
            )
            .execution_options(synchronize_session=False)
        )
        return result.rowcount > 0

    async def unread_count(self, user_id: UUID) -> int:
        return await self.count_for_user(user_id, unread_only=True)


# Keeps fire-and-forget email tasks referenced so they are not GC'd mid-flight.
_background_tasks: set[asyncio.Task] = set()
