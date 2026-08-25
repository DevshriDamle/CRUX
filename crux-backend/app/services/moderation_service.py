"""
CRUX — Moderation Service (Feature 11).

Backs the report queue, enforcement actions and the analytics the admin
dashboard renders.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from uuid import UUID

from fastapi import Request
from sqlalchemy import case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.models.moderation import Report, ReportStatus, ReportTargetType
from app.models.problem import (
    ChatMessage, Comment, Discussion, Domain, Problem, Showcase, Task, Team, TeamMember,
)
from app.models.user import Notification, User, UserRole
from app.schemas.moderation import CreateReportRequest, ResolveReportRequest
from app.services import audit_service

logger = logging.getLogger(__name__)


class ModerationService:
    def __init__(self, db: AsyncSession, request: Optional[Request] = None):
        self.db = db
        self.request = request

    # -- REPORTS ------------------------------------------------
    async def create_report(self, data: CreateReportRequest, reporter: User) -> Report:
        target = await self._load_target(data.target_type, data.target_id)
        if target is None:
            raise NotFoundError("The reported content")

        if data.target_type == ReportTargetType.user and data.target_id == reporter.id:
            raise BadRequestError("You cannot report yourself")

        duplicate = (
            await self.db.execute(
                select(Report.id).where(
                    Report.reporter_id == reporter.id,
                    Report.target_type == data.target_type,
                    Report.target_id == data.target_id,
                    Report.status.in_([ReportStatus.open, ReportStatus.reviewing]),
                )
            )
        ).scalar_one_or_none()
        if duplicate is not None:
            raise ConflictError("You have already reported this - a moderator is reviewing it")

        report = Report(
            reporter_id=reporter.id,
            target_type=data.target_type,
            target_id=data.target_id,
            reason=data.reason,
            details=data.details,
        )
        self.db.add(report)
        await self.db.flush()

        await audit_service.record_audit(
            self.db, audit_service.CONTENT_REPORTED,
            actor_id=reporter.id,
            target_type=data.target_type.value,
            target_id=data.target_id,
            detail={"reason": data.reason.value},
            request=self.request,
        )
        return report

    async def list_reports(
        self, pagination, status: Optional[ReportStatus] = None
    ) -> tuple[List[Report], int]:
        query = select(Report)
        if status:
            query = query.where(Report.status == status)

        total = (
            await self.db.execute(
                select(func.count()).select_from(query.order_by(None).subquery())
            )
        ).scalar_one()

        result = await self.db.execute(
            query.options(selectinload(Report.reporter), selectinload(Report.reviewer))
            # Open reports first, then oldest first - nothing gets forgotten.
            .order_by(
                case((Report.status == ReportStatus.open, 0), else_=1),
                Report.created_at.asc(),
            )
            .offset(pagination.offset)
            .limit(pagination.page_size)
        )
        reports = list(result.scalars().unique().all())
        await self._attach_previews(reports)
        return reports, int(total)

    async def resolve_report(
        self, report_id: UUID, data: ResolveReportRequest, moderator: User
    ) -> Report:
        report = (
            await self.db.execute(
                select(Report)
                .where(Report.id == report_id)
                .options(selectinload(Report.reporter), selectinload(Report.reviewer))
            )
        ).scalar_one_or_none()
        if report is None:
            raise NotFoundError("Report")

        report.status = data.status
        report.resolution = data.resolution
        report.reviewed_by = moderator.id
        report.reviewed_at = datetime.now(timezone.utc)

        if data.unpublish_target:
            await self._unpublish_target(report.target_type, report.target_id)

        await audit_service.record_audit(
            self.db, audit_service.ADMIN_RESOLVE_REPORT,
            actor_id=moderator.id,
            target_type="report", target_id=report.id,
            detail={
                "status": data.status.value,
                "unpublished": data.unpublish_target,
            },
            request=self.request,
        )

        if report.reporter_id:
            from app.services.notification_service import NotificationService, REPORT_RESOLVED

            await NotificationService(self.db).send(
                user_id=report.reporter_id,
                notif_type=REPORT_RESOLVED,
                title="Your report has been reviewed",
                body=data.resolution or f"Outcome: {data.status.value}",
            )

        await self.db.flush()
        return report

    async def _load_target(self, target_type: ReportTargetType, target_id: UUID):
        model = {
            ReportTargetType.problem: Problem,
            ReportTargetType.comment: Comment,
            ReportTargetType.discussion: Discussion,
            ReportTargetType.user: User,
            ReportTargetType.showcase: Showcase,
            ReportTargetType.message: ChatMessage,
        }[target_type]
        result = await self.db.execute(select(model).where(model.id == target_id))
        return result.scalar_one_or_none()

    async def _attach_previews(self, reports: List[Report]) -> None:
        """Give moderators enough context to decide without leaving the queue."""
        for report in reports:
            target = await self._load_target(report.target_type, report.target_id)
            if target is None:
                report.target_preview = {"deleted": True}
                continue
            if report.target_type == ReportTargetType.problem:
                report.target_preview = {
                    "title": target.title, "slug": target.slug,
                    "excerpt": (target.description or "")[:280],
                    "is_published": target.is_published,
                }
            elif report.target_type in (ReportTargetType.comment, ReportTargetType.message):
                report.target_preview = {
                    "excerpt": (target.content if hasattr(target, "content") else target.body)[:280],
                    "is_deleted": getattr(target, "is_deleted", False),
                }
            elif report.target_type == ReportTargetType.discussion:
                report.target_preview = {"title": target.title, "category": target.category}
            elif report.target_type == ReportTargetType.user:
                report.target_preview = {
                    "username": target.username, "full_name": target.full_name,
                    "bio": (target.bio or "")[:280], "is_suspended": target.is_suspended,
                }
            elif report.target_type == ReportTargetType.showcase:
                report.target_preview = {
                    "title": target.title, "is_published": target.is_published,
                }

    async def _unpublish_target(self, target_type: ReportTargetType, target_id: UUID) -> None:
        target = await self._load_target(target_type, target_id)
        if target is None:
            return
        if target_type == ReportTargetType.problem:
            target.is_published = False
            target.is_flagged = True
        elif target_type in (ReportTargetType.comment, ReportTargetType.message):
            target.is_deleted = True
            if hasattr(target, "content"):
                target.content = "[removed by moderator]"
            else:
                target.body = "[removed by moderator]"
        elif target_type == ReportTargetType.discussion:
            target.is_locked = True
        elif target_type == ReportTargetType.showcase:
            target.is_published = False
        await self.db.flush()

    # -- USER ENFORCEMENT ---------------------------------------
    async def suspend_user(self, user_id: UUID, reason: str, moderator: User) -> User:
        user = await self._require_user(user_id)
        self._guard_privileged_target(user, moderator)

        user.is_suspended = True
        user.suspended_reason = reason
        await audit_service.record_audit(
            self.db, audit_service.ADMIN_SUSPEND_USER,
            actor_id=moderator.id, target_type="user", target_id=user.id,
            detail={"reason": reason}, request=self.request,
        )
        await self.db.flush()
        return user

    async def unsuspend_user(self, user_id: UUID, moderator: User) -> User:
        user = await self._require_user(user_id)
        user.is_suspended = False
        user.suspended_reason = None
        await audit_service.record_audit(
            self.db, audit_service.ADMIN_UNSUSPEND_USER,
            actor_id=moderator.id, target_type="user", target_id=user.id,
            request=self.request,
        )
        await self.db.flush()
        return user

    async def change_role(self, user_id: UUID, role: UserRole, admin: User) -> User:
        user = await self._require_user(user_id)
        if user.id == admin.id:
            raise BadRequestError("You cannot change your own role")

        previous = user.role
        user.role = role
        await audit_service.record_audit(
            self.db, audit_service.ADMIN_CHANGE_ROLE,
            actor_id=admin.id, target_type="user", target_id=user.id,
            detail={"from": previous.value, "to": role.value}, request=self.request,
        )
        await self.db.flush()
        return user

    async def _require_user(self, user_id: UUID) -> User:
        user = (
            await self.db.execute(select(User).where(User.id == user_id))
        ).scalar_one_or_none()
        if user is None:
            raise NotFoundError("User")
        return user

    @staticmethod
    def _guard_privileged_target(target: User, moderator: User) -> None:
        """Moderators cannot act on admins, and nobody can suspend themselves."""
        if target.id == moderator.id:
            raise BadRequestError("You cannot suspend your own account")
        if target.role == UserRole.admin and moderator.role != UserRole.admin:
            raise ForbiddenError("Only an administrator can act on another administrator")

    # -- ANALYTICS ----------------------------------------------
    async def platform_stats(self) -> Dict[str, Any]:
        now = datetime.now(timezone.utc)
        last_7 = now - timedelta(days=7)
        last_30 = now - timedelta(days=30)

        async def count(stmt) -> int:
            return int((await self.db.execute(stmt)).scalar_one() or 0)

        users = {
            "total": await count(select(func.count(User.id))),
            "active": await count(
                select(func.count(User.id)).where(
                    User.is_active.is_(True), User.is_suspended.is_(False)
                )
            ),
            "verified": await count(
                select(func.count(User.id)).where(User.email_verified.is_(True))
            ),
            "suspended": await count(
                select(func.count(User.id)).where(User.is_suspended.is_(True))
            ),
            "active_last_7_days": await count(
                select(func.count(User.id)).where(User.last_seen_at >= last_7)
            ),
            "new_last_30_days": await count(
                select(func.count(User.id)).where(User.created_at >= last_30)
            ),
        }

        problems = {
            "total": await count(select(func.count(Problem.id))),
            "published": await count(
                select(func.count(Problem.id)).where(Problem.is_published.is_(True))
            ),
            "open": await count(
                select(func.count(Problem.id)).where(Problem.status == "open")
            ),
            "in_progress": await count(
                select(func.count(Problem.id)).where(Problem.status == "in_progress")
            ),
            "completed": await count(
                select(func.count(Problem.id)).where(Problem.status == "completed")
            ),
            "new_last_30_days": await count(
                select(func.count(Problem.id)).where(Problem.created_at >= last_30)
            ),
        }

        teams = {
            "total": await count(select(func.count(Team.id))),
            "active": await count(
                select(func.count(Team.id)).where(Team.is_active.is_(True))
            ),
            "recruiting": await count(
                select(func.count(Team.id)).where(
                    Team.is_active.is_(True), Team.is_recruiting.is_(True)
                )
            ),
            "memberships": await count(select(func.count(TeamMember.id))),
        }

        projects = {
            "total": await count(select(func.count(Showcase.id))),
            "published": await count(
                select(func.count(Showcase.id)).where(Showcase.is_published.is_(True))
            ),
            "total_views": await count(
                select(func.coalesce(func.sum(Showcase.view_count), 0))
            ),
        }

        engagement = {
            "discussions": await count(select(func.count(Discussion.id))),
            "comments": await count(
                select(func.count(Comment.id)).where(Comment.is_deleted.is_(False))
            ),
            "messages": await count(
                select(func.count(ChatMessage.id)).where(ChatMessage.is_deleted.is_(False))
            ),
            "tasks": await count(select(func.count(Task.id))),
            "tasks_done": await count(
                select(func.count(Task.id)).where(Task.status == "done")
            ),
            "notifications": await count(select(func.count(Notification.id))),
        }

        moderation = {
            "open_reports": await count(
                select(func.count(Report.id)).where(Report.status == ReportStatus.open)
            ),
            "reviewing": await count(
                select(func.count(Report.id)).where(Report.status == ReportStatus.reviewing)
            ),
            "resolved": await count(
                select(func.count(Report.id)).where(
                    Report.status.in_([ReportStatus.actioned, ReportStatus.dismissed])
                )
            ),
            "flagged_problems": await count(
                select(func.count(Problem.id)).where(Problem.is_flagged.is_(True))
            ),
        }

        signups = await self._daily_series(User.created_at, last_30)
        new_problems = await self._daily_series(Problem.created_at, last_30)

        domain_rows = (
            await self.db.execute(
                select(Domain.name, Domain.icon, func.count(Problem.id))
                .join(Problem, Problem.domain_id == Domain.id)
                .where(Problem.is_published.is_(True))
                .group_by(Domain.id)
                .order_by(func.count(Problem.id).desc())
                .limit(8)
            )
        ).all()

        return {
            "users": users,
            "problems": problems,
            "teams": teams,
            "projects": projects,
            "engagement": engagement,
            "moderation": moderation,
            "signups_last_30_days": signups,
            "problems_last_30_days": new_problems,
            "top_domains": [
                {"name": name, "icon": icon, "count": int(count)}
                for name, icon, count in domain_rows
            ],
        }

    async def _daily_series(self, column, since: datetime) -> List[Dict[str, Any]]:
        rows = (
            await self.db.execute(
                select(func.date(column).label("day"), func.count())
                .where(column >= since)
                .group_by("day")
                .order_by("day")
            )
        ).all()
        return [{"date": str(day), "count": int(count)} for day, count in rows]

    # -- USER DIRECTORY (admin) ---------------------------------
    async def list_users(
        self,
        pagination,
        q: Optional[str] = None,
        role: Optional[UserRole] = None,
        suspended: Optional[bool] = None,
    ) -> tuple[List[User], int]:
        query = select(User)
        if q:
            pattern = f"%{q.strip()}%"
            query = query.where(
                or_(
                    User.full_name.ilike(pattern),
                    User.email.ilike(pattern),
                    User.username.ilike(pattern),
                )
            )
        if role:
            query = query.where(User.role == role)
        if suspended is not None:
            query = query.where(User.is_suspended.is_(suspended))

        total = (
            await self.db.execute(
                select(func.count()).select_from(query.order_by(None).subquery())
            )
        ).scalar_one()

        result = await self.db.execute(
            query.order_by(User.created_at.desc())
            .offset(pagination.offset)
            .limit(pagination.page_size)
        )
        return list(result.scalars().all()), int(total)

    async def list_audit_logs(self, pagination, action: Optional[str] = None):
        from app.models.moderation import AuditLog

        query = select(AuditLog)
        if action:
            query = query.where(AuditLog.action == action)

        total = (
            await self.db.execute(
                select(func.count()).select_from(query.order_by(None).subquery())
            )
        ).scalar_one()

        result = await self.db.execute(
            query.options(selectinload(AuditLog.actor))
            .order_by(AuditLog.created_at.desc())
            .offset(pagination.offset)
            .limit(pagination.page_size)
        )
        return list(result.scalars().unique().all()), int(total)
