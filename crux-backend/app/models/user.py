"""
CRUX ORM Models — User and related lookup tables.
"""
import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger, Boolean, CheckConstraint, Column, DateTime, Enum, ForeignKey,
    Index, Integer, SmallInteger, String, Text, UniqueConstraint, func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship

from app.db.base import Base


# ── ENUMS ─────────────────────────────────────────────────────
class UserRole(str, enum.Enum):
    user      = "user"
    admin     = "admin"
    moderator = "moderator"


class ReputationLevel(str, enum.Enum):
    explorer      = "explorer"
    collaborator  = "collaborator"
    builder       = "builder"
    innovator     = "innovator"
    impact_leader = "impact_leader"


class SkillLevel(str, enum.Enum):
    beginner     = "beginner"
    intermediate = "intermediate"
    advanced     = "advanced"
    expert       = "expert"


class Availability(str, enum.Enum):
    full_time  = "full_time"
    part_time  = "part_time"
    weekends   = "weekends"
    unavailable = "unavailable"


class ProfileVisibility(str, enum.Enum):
    public      = "public"
    connections = "connections"
    private     = "private"


class LookingForType(str, enum.Enum):
    hackathon_team        = "hackathon_team"
    startup_cofounder     = "startup_cofounder"
    research_collaborator = "research_collaborator"
    mentor                = "mentor"
    mentee                = "mentee"
    social_impact         = "social_impact"


# ── USER ──────────────────────────────────────────────────────
class User(Base):
    __tablename__ = "users"

    id                 = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email              = Column(String, nullable=False, unique=True, index=True)
    username           = Column(String, nullable=False, unique=True, index=True)
    hashed_password    = Column(String, nullable=True)
    full_name          = Column(String, nullable=False)
    avatar_url         = Column(String)
    bio                = Column(Text)
    mission_statement  = Column(Text)
    location           = Column(String)

    role               = Column(Enum(UserRole), nullable=False, default=UserRole.user)
    availability       = Column(Enum(Availability), nullable=False, default=Availability.part_time)
    profile_visibility = Column(Enum(ProfileVisibility), nullable=False, default=ProfileVisibility.public)

    reputation_score   = Column(Integer, nullable=False, default=0)
    reputation_level   = Column(Enum(ReputationLevel), nullable=False, default=ReputationLevel.explorer)

    google_id          = Column(String, unique=True)
    email_verified     = Column(Boolean, nullable=False, default=False)

    github_url         = Column(String)
    linkedin_url       = Column(String)
    portfolio_url      = Column(String)

    show_email         = Column(Boolean, nullable=False, default=False)
    show_skills        = Column(Boolean, nullable=False, default=True)
    show_reputation    = Column(Boolean, nullable=False, default=True)
    allow_ai_matching  = Column(Boolean, nullable=False, default=True)

    is_active          = Column(Boolean, nullable=False, default=True, index=True)
    is_suspended       = Column(Boolean, nullable=False, default=False)
    suspended_reason   = Column(Text)

    created_at         = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at         = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())
    last_seen_at       = Column(DateTime(timezone=True))

    # ── Relationships ────────────────────────────────────────
    user_skills        = relationship("UserSkill", back_populates="user", cascade="all, delete-orphan")
    user_interests     = relationship("UserInterest", back_populates="user", cascade="all, delete-orphan")
    looking_for        = relationship("UserLookingFor", back_populates="user", cascade="all, delete-orphan")
    notifications      = relationship("Notification", back_populates="user", cascade="all, delete-orphan")
    reputation_events  = relationship("ReputationEvent", back_populates="user", cascade="all, delete-orphan")
    user_badges        = relationship("UserBadge", back_populates="user", cascade="all, delete-orphan")
    embedding          = relationship("UserEmbedding", back_populates="user", uselist=False, cascade="all, delete-orphan")


# ── SKILL ─────────────────────────────────────────────────────
class Skill(Base):
    __tablename__ = "skills"

    id         = Column(Integer, primary_key=True, autoincrement=True)
    name       = Column(String, nullable=False, unique=True)
    slug       = Column(String, nullable=False, unique=True)
    category   = Column(String)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    user_skills    = relationship("UserSkill", back_populates="skill")
    problem_skills = relationship("ProblemSkill", back_populates="skill")


class UserSkill(Base):
    __tablename__ = "user_skills"
    __table_args__ = (UniqueConstraint("user_id", "skill_id"),)

    id         = Column(Integer, primary_key=True, autoincrement=True)
    user_id    = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    skill_id   = Column(Integer, ForeignKey("skills.id", ondelete="CASCADE"), nullable=False)
    level      = Column(Enum(SkillLevel), nullable=False, default=SkillLevel.intermediate)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    user  = relationship("User", back_populates="user_skills")
    skill = relationship("Skill", back_populates="user_skills")


# ── INTEREST ──────────────────────────────────────────────────
class Interest(Base):
    __tablename__ = "interests"

    id         = Column(Integer, primary_key=True, autoincrement=True)
    name       = Column(String, nullable=False, unique=True)
    slug       = Column(String, nullable=False, unique=True)
    icon       = Column(String)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    user_interests = relationship("UserInterest", back_populates="interest")


class UserInterest(Base):
    __tablename__ = "user_interests"
    __table_args__ = (UniqueConstraint("user_id", "interest_id"),)

    id          = Column(Integer, primary_key=True, autoincrement=True)
    user_id     = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    interest_id = Column(Integer, ForeignKey("interests.id", ondelete="CASCADE"), nullable=False)
    created_at  = Column(DateTime(timezone=True), server_default=func.now())

    user     = relationship("User", back_populates="user_interests")
    interest = relationship("Interest", back_populates="user_interests")


# ── LOOKING FOR ───────────────────────────────────────────────
class UserLookingFor(Base):
    __tablename__ = "user_looking_for"
    __table_args__ = (UniqueConstraint("user_id", "looking_for"),)

    id          = Column(Integer, primary_key=True, autoincrement=True)
    user_id     = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    looking_for = Column(Enum(LookingForType), nullable=False)
    created_at  = Column(DateTime(timezone=True), server_default=func.now())

    user = relationship("User", back_populates="looking_for")


# ── CONNECTIONS ───────────────────────────────────────────────
class Connection(Base):
    __tablename__ = "connections"
    __table_args__ = (
        UniqueConstraint("requester_id", "addressee_id"),
        CheckConstraint("requester_id <> addressee_id", name="ck_connection_not_self"),
        Index("ix_connections_addressee_status", "addressee_id", "status"),
    )

    id           = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    requester_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    addressee_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    status       = Column(String, nullable=False, default="pending")
    created_at   = Column(DateTime(timezone=True), server_default=func.now())
    updated_at   = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


# ── BADGES ────────────────────────────────────────────────────
class Badge(Base):
    __tablename__ = "badges"

    id          = Column(Integer, primary_key=True, autoincrement=True)
    slug        = Column(String, nullable=False, unique=True)
    name        = Column(String, nullable=False)
    description = Column(String, nullable=False)
    icon        = Column(String, nullable=False)
    points      = Column(Integer, nullable=False, default=0)
    created_at  = Column(DateTime(timezone=True), server_default=func.now())

    user_badges = relationship("UserBadge", back_populates="badge")


class UserBadge(Base):
    __tablename__ = "user_badges"
    __table_args__ = (UniqueConstraint("user_id", "badge_id"),)

    id         = Column(Integer, primary_key=True, autoincrement=True)
    user_id    = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    badge_id   = Column(Integer, ForeignKey("badges.id", ondelete="CASCADE"), nullable=False)
    awarded_at = Column(DateTime(timezone=True), server_default=func.now())
    context    = Column(Text)

    user  = relationship("User", back_populates="user_badges")
    badge = relationship("Badge", back_populates="user_badges")


# ── REPUTATION EVENTS ─────────────────────────────────────────
class ReputationEvent(Base):
    __tablename__ = "reputation_events"

    id           = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id      = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    event_type   = Column(String, nullable=False)
    points       = Column(Integer, nullable=False)
    context_id   = Column(UUID(as_uuid=True))
    context_type = Column(String)
    description  = Column(Text)
    created_at   = Column(DateTime(timezone=True), server_default=func.now())

    user = relationship("User", back_populates="reputation_events")


# ── NOTIFICATIONS ─────────────────────────────────────────────
class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (Index("ix_notifications_user_unread", "user_id", "is_read"),)

    id         = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id    = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    type       = Column(String, nullable=False)
    title      = Column(String, nullable=False)
    body       = Column(Text)
    action_url = Column(String)
    is_read    = Column(Boolean, nullable=False, default=False)
    metadata_  = Column("metadata", JSONB)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    user = relationship("User", back_populates="notifications")


# ── AUTH TOKENS ───────────────────────────────────────────────
class AuthToken(Base):
    __tablename__ = "auth_tokens"
    __table_args__ = (Index("ix_auth_tokens_user_type", "user_id", "token_type"),)

    id         = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id    = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    token_hash = Column(String, nullable=False, unique=True)
    token_type = Column(String, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    used_at    = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), server_default=func.now())


# ── PEER REVIEWS ──────────────────────────────────────────────
class Review(Base):
    """A teammate's review of another teammate, scoped to one team."""
    __tablename__ = "reviews"
    __table_args__ = (
        UniqueConstraint("team_id", "reviewer_id", "reviewee_id"),
        CheckConstraint("reviewer_id <> reviewee_id", name="ck_review_not_self"),
        CheckConstraint("rating BETWEEN 1 AND 5", name="ck_review_rating_range"),
        Index("ix_reviews_reviewee", "reviewee_id"),
    )

    id          = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    team_id     = Column(UUID(as_uuid=True), ForeignKey("teams.id", ondelete="CASCADE"), nullable=False)
    reviewer_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    reviewee_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    rating      = Column(SmallInteger, nullable=False)
    comment     = Column(Text)
    created_at  = Column(DateTime(timezone=True), server_default=func.now())

    reviewer = relationship("User", foreign_keys=[reviewer_id])
    reviewee = relationship("User", foreign_keys=[reviewee_id])
    team     = relationship("Team")
