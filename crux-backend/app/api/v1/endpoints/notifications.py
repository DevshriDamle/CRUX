"""CRUX API — Notifications (Feature 10)."""
from uuid import UUID

from fastapi import APIRouter, Query

from app.core.dependencies import CurrentUser, DBSession, Pagination
from app.core.exceptions import NotFoundError
from app.schemas.common import Message, Page
from app.schemas.user import NotificationOut, UnreadCountResponse
from app.services.notification_service import NotificationService

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("", response_model=Page[NotificationOut])
async def list_notifications(
    current_user: CurrentUser,
    db: DBSession,
    pagination: Pagination,
    unread_only: bool = Query(False),
):
    service = NotificationService(db)
    notifications = await service.get_for_user(
        current_user.id, unread_only=unread_only, pagination=pagination
    )
    total = await service.count_for_user(current_user.id, unread_only=unread_only)
    return Page.build(
        [NotificationOut.model_validate(n) for n in notifications], total, pagination
    )


@router.get("/unread-count", response_model=UnreadCountResponse)
async def unread_count(current_user: CurrentUser, db: DBSession):
    return UnreadCountResponse(unread=await NotificationService(db).unread_count(current_user.id))


@router.patch("/{notification_id}/read", response_model=Message)
async def mark_read(notification_id: UUID, current_user: CurrentUser, db: DBSession):
    if not await NotificationService(db).mark_read(notification_id, current_user.id):
        raise NotFoundError("Notification")
    return Message(message="Marked as read")


@router.post("/mark-all-read", response_model=Message)
async def mark_all_read(current_user: CurrentUser, db: DBSession):
    count = await NotificationService(db).mark_all_read(current_user.id)
    return Message(message=f"{count} notifications marked as read")


@router.delete("/{notification_id}", status_code=204)
async def delete_notification(notification_id: UUID, current_user: CurrentUser, db: DBSession):
    if not await NotificationService(db).delete(notification_id, current_user.id):
        raise NotFoundError("Notification")
