"""
CRUX — Audit logging.

Every privileged or security-relevant action lands in `audit_logs`. Writes are
deliberately non-fatal: an audit failure must never break the request that
triggered it, but it is always logged loudly.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, Optional
from uuid import UUID

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.moderation import AuditLog

logger = logging.getLogger(__name__)

# Action names used across the codebase - keeps queries greppable.
AUTH_LOGIN = "auth.login"
AUTH_LOGIN_FAILED = "auth.login_failed"
AUTH_REGISTER = "auth.register"
AUTH_PASSWORD_RESET = "auth.password_reset"
AUTH_PASSWORD_CHANGED = "auth.password_changed"
AUTH_GOOGLE_LINK = "auth.google_link"
ADMIN_SUSPEND_USER = "admin.suspend_user"
ADMIN_UNSUSPEND_USER = "admin.unsuspend_user"
ADMIN_CHANGE_ROLE = "admin.change_role"
ADMIN_DELETE_PROBLEM = "admin.delete_problem"
ADMIN_RESOLVE_REPORT = "admin.resolve_report"
CONTENT_REPORTED = "content.reported"


def _client_meta(request: Optional[Request]) -> tuple[Optional[str], Optional[str]]:
    if request is None:
        return None, None
    ip = getattr(request.state, "client_ip", None)
    if not ip:
        forwarded = request.headers.get("x-forwarded-for")
        ip = forwarded.split(",")[0].strip() if forwarded else (
            request.client.host if request.client else None
        )
    user_agent = request.headers.get("user-agent")
    if user_agent and len(user_agent) > 400:
        user_agent = user_agent[:400]
    # Postgres INET rejects anything that is not an address.
    if ip in ("unknown", "testclient", ""):
        ip = None
    return ip, user_agent


async def record_audit(
    db: AsyncSession,
    action: str,
    *,
    actor_id: Optional[UUID] = None,
    target_type: Optional[str] = None,
    target_id: Optional[Any] = None,
    detail: Optional[Dict[str, Any]] = None,
    request: Optional[Request] = None,
) -> None:
    """Append one entry to the audit log. Failures are swallowed but logged."""
    ip, user_agent = _client_meta(request)
    try:
        db.add(
            AuditLog(
                actor_id=actor_id,
                action=action,
                target_type=target_type,
                target_id=str(target_id) if target_id is not None else None,
                detail=detail,
                ip_address=ip,
                user_agent=user_agent,
            )
        )
        await db.flush()
    except Exception:
        logger.exception("Failed to write audit log for action %s", action)
