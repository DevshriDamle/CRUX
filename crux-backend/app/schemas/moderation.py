"""
CRUX Pydantic Schemas — moderation, reports and admin analytics.
"""
from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.models.moderation import ReportReason, ReportStatus, ReportTargetType
from app.models.user import UserRole
from app.schemas.user import UserBrief


class CreateReportRequest(BaseModel):
    target_type: ReportTargetType
    target_id:   UUID
    reason:      ReportReason = ReportReason.other
    details:     Optional[str] = Field(None, max_length=1000)


class ResolveReportRequest(BaseModel):
    status:     ReportStatus
    resolution: Optional[str] = Field(None, max_length=1000)
    # Optional enforcement carried out alongside the decision.
    unpublish_target: bool = False


class ReportOut(BaseModel):
    id:          UUID
    target_type: ReportTargetType
    target_id:   UUID
    reason:      ReportReason
    details:     Optional[str] = None
    status:      ReportStatus
    resolution:  Optional[str] = None
    reporter:    Optional[UserBrief] = None
    reviewer:    Optional[UserBrief] = None
    reviewed_at: Optional[datetime] = None
    created_at:  datetime
    # Small preview of the reported content so moderators need not go hunting.
    target_preview: Optional[Dict[str, Any]] = None

    model_config = {"from_attributes": True}


class AuditLogOut(BaseModel):
    id:          UUID
    action:      str
    target_type: Optional[str] = None
    target_id:   Optional[str] = None
    detail:      Optional[Dict[str, Any]] = None
    ip_address:  Optional[str] = None
    actor:       Optional[UserBrief] = None
    created_at:  datetime

    model_config = {"from_attributes": True}

    @field_validator("ip_address", mode="before")
    @classmethod
    def _stringify_inet(cls, v):
        """Postgres INET round-trips as an ipaddress object, not a string."""
        return None if v is None else str(v)


class AdminUserOut(UserBrief):
    """Admin user listing - never includes the password hash."""
    email:          str
    role:           UserRole
    email_verified: bool
    is_active:      bool
    is_suspended:   bool
    suspended_reason: Optional[str] = None
    created_at:     datetime
    last_seen_at:   Optional[datetime] = None

    model_config = {"from_attributes": True}


class SuspendUserRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


class ChangeRoleRequest(BaseModel):
    role: UserRole


class TimeSeriesPoint(BaseModel):
    date:  str
    count: int


class PlatformStats(BaseModel):
    users:      Dict[str, int]
    problems:   Dict[str, int]
    teams:      Dict[str, int]
    projects:   Dict[str, int]
    engagement: Dict[str, int]
    moderation: Dict[str, int]
    signups_last_30_days:  List[TimeSeriesPoint] = []
    problems_last_30_days: List[TimeSeriesPoint] = []
    top_domains: List[Dict[str, Any]] = []
