"""CRUX API — Admin panel: moderation queue, users, audit log, analytics (Feature 11)."""
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Query, Request

from app.core.dependencies import CurrentAdmin, CurrentUser, DBSession, Pagination, SuperAdmin
from app.models.moderation import ReportStatus
from app.models.user import UserRole
from app.schemas.common import Message, Page
from app.schemas.moderation import (
    AdminUserOut, AuditLogOut, ChangeRoleRequest, CreateReportRequest, PlatformStats,
    ReportOut, ResolveReportRequest, SuspendUserRequest,
)
from app.services.moderation_service import ModerationService

router = APIRouter(prefix="/admin", tags=["Admin"])

# Reporting is open to every signed-in user, so it lives on its own router.
reports_router = APIRouter(prefix="/reports", tags=["Moderation"])


@reports_router.post("", response_model=ReportOut, status_code=201)
async def report_content(
    body: CreateReportRequest, current_user: CurrentUser, db: DBSession, request: Request
):
    """Report a problem, comment, discussion, showcase, message or user."""
    report = await ModerationService(db, request).create_report(body, current_user)
    return ReportOut.model_validate(report)


# -- ANALYTICS --------------------------------------------------
@router.get("/stats", response_model=PlatformStats)
async def platform_stats(admin: CurrentAdmin, db: DBSession):
    return PlatformStats(**await ModerationService(db).platform_stats())


# -- MODERATION QUEUE -------------------------------------------
@router.get("/reports", response_model=Page[ReportOut])
async def list_reports(
    admin: CurrentAdmin,
    db: DBSession,
    pagination: Pagination,
    status: Optional[ReportStatus] = None,
):
    reports, total = await ModerationService(db).list_reports(pagination, status)
    return Page.build([ReportOut.model_validate(r) for r in reports], total, pagination)


@router.patch("/reports/{report_id}", response_model=ReportOut)
async def resolve_report(
    report_id: UUID,
    body: ResolveReportRequest,
    admin: CurrentAdmin,
    db: DBSession,
    request: Request,
):
    report = await ModerationService(db, request).resolve_report(report_id, body, admin)
    return ReportOut.model_validate(report)


# -- USERS ------------------------------------------------------
@router.get("/users", response_model=Page[AdminUserOut])
async def list_users(
    admin: CurrentAdmin,
    db: DBSession,
    pagination: Pagination,
    q: str = Query("", max_length=100),
    role: Optional[UserRole] = None,
    suspended: Optional[bool] = None,
):
    users, total = await ModerationService(db).list_users(
        pagination, q=q or None, role=role, suspended=suspended
    )
    return Page.build([AdminUserOut.model_validate(u) for u in users], total, pagination)


@router.post("/users/{user_id}/suspend", response_model=AdminUserOut)
async def suspend_user(
    user_id: UUID,
    body: SuspendUserRequest,
    admin: CurrentAdmin,
    db: DBSession,
    request: Request,
):
    user = await ModerationService(db, request).suspend_user(user_id, body.reason, admin)
    return AdminUserOut.model_validate(user)


@router.post("/users/{user_id}/unsuspend", response_model=AdminUserOut)
async def unsuspend_user(
    user_id: UUID, admin: CurrentAdmin, db: DBSession, request: Request
):
    user = await ModerationService(db, request).unsuspend_user(user_id, admin)
    return AdminUserOut.model_validate(user)


@router.patch("/users/{user_id}/role", response_model=AdminUserOut)
async def change_role(
    user_id: UUID,
    body: ChangeRoleRequest,
    admin: SuperAdmin,
    db: DBSession,
    request: Request,
):
    """Only a full administrator can grant or revoke roles."""
    user = await ModerationService(db, request).change_role(user_id, body.role, admin)
    return AdminUserOut.model_validate(user)


# -- CONTENT ----------------------------------------------------
@router.delete("/problems/{problem_id}", response_model=Message)
async def admin_unpublish_problem(
    problem_id: UUID, admin: CurrentAdmin, db: DBSession, request: Request
):
    from sqlalchemy import update

    from app.models.problem import Problem
    from app.services import audit_service

    await db.execute(
        update(Problem)
        .where(Problem.id == problem_id)
        .values(is_published=False, is_flagged=True)
        .execution_options(synchronize_session=False)
    )
    await audit_service.record_audit(
        db, audit_service.ADMIN_DELETE_PROBLEM,
        actor_id=admin.id, target_type="problem", target_id=problem_id, request=request,
    )
    return Message(message="Problem unpublished")


# -- AUDIT LOG --------------------------------------------------
@router.get("/audit-logs", response_model=Page[AuditLogOut])
async def list_audit_logs(
    admin: CurrentAdmin,
    db: DBSession,
    pagination: Pagination,
    action: Optional[str] = Query(None, max_length=100),
):
    logs, total = await ModerationService(db).list_audit_logs(pagination, action)
    return Page.build([AuditLogOut.model_validate(entry) for entry in logs], total, pagination)


# -- OPERATIONS -------------------------------------------------
@router.post("/reindex-embeddings", response_model=Message)
async def reindex_embeddings(admin: SuperAdmin, db: DBSession):
    """Re-embed every user and problem, then rebuild all match caches."""
    from app.services.matching_service import refresh_all_embeddings

    result = await refresh_all_embeddings(db)
    return Message(
        message=f"Re-embedded {result['users']} users and {result['problems']} problems"
    )
