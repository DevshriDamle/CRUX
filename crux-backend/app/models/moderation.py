"""
CRUX ORM Models — Moderation: content reports and the immutable audit log.

Both tables back Feature 11 (Admin Panel): `reports` is the queue moderators
work through, `audit_logs` is the append-only record of every privileged action
so moderation decisions can always be traced back to an actor.
"""
import enum
import uuid

from sqlalchemy import (
    Column, DateTime, Enum, ForeignKey, Index, String, Text, func,
)
from sqlalchemy.dialects.postgresql import INET, JSONB, UUID
from sqlalchemy.orm import relationship

from app.db.base import Base


class ReportTargetType(str, enum.Enum):
    problem    = "problem"
    comment    = "comment"
    discussion = "discussion"
    user       = "user"
    showcase   = "showcase"
    message    = "message"


class ReportReason(str, enum.Enum):
    spam            = "spam"
    harassment      = "harassment"
    off_topic       = "off_topic"
    misinformation  = "misinformation"
    inappropriate   = "inappropriate"
    other           = "other"


class ReportStatus(str, enum.Enum):
    open        = "open"
    reviewing   = "reviewing"
    actioned    = "actioned"
    dismissed   = "dismissed"


class Report(Base):
    __tablename__ = "reports"
    __table_args__ = (
        Index("ix_reports_status_created", "status", "created_at"),
        Index("ix_reports_target", "target_type", "target_id"),
    )

    id           = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    reporter_id  = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    target_type  = Column(Enum(ReportTargetType), nullable=False)
    target_id    = Column(UUID(as_uuid=True), nullable=False)
    reason       = Column(Enum(ReportReason), nullable=False, default=ReportReason.other)
    details      = Column(Text)
    status       = Column(Enum(ReportStatus), nullable=False, default=ReportStatus.open, index=True)
    resolution   = Column(Text)
    reviewed_by  = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    reviewed_at  = Column(DateTime(timezone=True))
    created_at   = Column(DateTime(timezone=True), server_default=func.now())

    reporter = relationship("User", foreign_keys=[reporter_id])
    reviewer = relationship("User", foreign_keys=[reviewed_by])


class AuditLog(Base):
    """Append-only record of privileged / security-relevant actions."""
    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_actor_created", "actor_id", "created_at"),
        Index("ix_audit_logs_action_created", "action", "created_at"),
    )

    id          = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    actor_id    = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    action      = Column(String, nullable=False)
    target_type = Column(String)
    target_id   = Column(String)
    detail      = Column(JSONB)
    ip_address  = Column(INET)
    user_agent  = Column(String)
    created_at  = Column(DateTime(timezone=True), server_default=func.now(), index=True)

    actor = relationship("User", foreign_keys=[actor_id])
