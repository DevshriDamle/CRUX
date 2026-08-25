"""
CRUX ORM Models — Problem, Domain, Team, Task, Milestone, Discussion, Showcase.
"""
import enum
import uuid

from sqlalchemy import (
    Boolean, CheckConstraint, Column, DateTime, Enum, ForeignKey,
    Index, Integer, SmallInteger, String, Text, UniqueConstraint, func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship

from app.db.base import Base


# ── ENUMS ─────────────────────────────────────────────────────
class ProblemStatus(str, enum.Enum):
    open        = "open"
    forming     = "forming"
    in_progress = "in_progress"
    completed   = "completed"
    archived    = "archived"


class ImpactCategory(str, enum.Enum):
    social       = "social"
    environmental = "environmental"
    economic     = "economic"
    health       = "health"
    education    = "education"
    technology   = "technology"
    other        = "other"


class ProblemDuration(str, enum.Enum):
    less_1_month  = "less_1_month"
    one_3_months  = "1_3_months"
    three_6_months = "3_6_months"
    six_12_months = "6_12_months"
    over_1_year   = "over_1_year"


class TeamMemberRole(str, enum.Enum):
    leader = "leader"
    member = "member"
    mentor = "mentor"


class JoinRequestStatus(str, enum.Enum):
    pending  = "pending"
    accepted = "accepted"
    rejected = "rejected"
    withdrawn = "withdrawn"


class TaskStatus(str, enum.Enum):
    backlog     = "backlog"
    in_progress = "in_progress"
    in_review   = "in_review"
    done        = "done"


class TaskPriority(str, enum.Enum):
    low      = "low"
    medium   = "medium"
    high     = "high"
    critical = "critical"


# ── DOMAIN ────────────────────────────────────────────────────
class Domain(Base):
    __tablename__ = "domains"

    id          = Column(Integer, primary_key=True, autoincrement=True)
    name        = Column(String, nullable=False, unique=True)
    slug        = Column(String, nullable=False, unique=True)
    icon        = Column(String)
    description = Column(Text)
    created_at  = Column(DateTime(timezone=True), server_default=func.now())

    problems = relationship("Problem", back_populates="domain")


# ── PROBLEM ───────────────────────────────────────────────────
class Problem(Base):
    __tablename__ = "problems"
    __table_args__ = (
        Index("ix_problems_published_created", "is_published", "created_at"),
        Index("ix_problems_status", "status"),
        Index("ix_problems_domain", "domain_id"),
    )

    id                 = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    created_by         = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    domain_id          = Column(Integer, ForeignKey("domains.id", ondelete="SET NULL"))
    title              = Column(String, nullable=False)
    slug               = Column(String, nullable=False, unique=True)
    description        = Column(Text, nullable=False)
    status             = Column(Enum(ProblemStatus), nullable=False, default=ProblemStatus.open)
    impact_category    = Column(Enum(ImpactCategory), nullable=False, default=ImpactCategory.other)
    duration           = Column(Enum(ProblemDuration))
    expected_team_size = Column(Integer)
    location           = Column(String)
    is_remote          = Column(Boolean, nullable=False, default=True)
    view_count         = Column(Integer, nullable=False, default=0)
    save_count         = Column(Integer, nullable=False, default=0)
    is_published       = Column(Boolean, nullable=False, default=True)
    is_flagged         = Column(Boolean, nullable=False, default=False)
    created_at         = Column(DateTime(timezone=True), server_default=func.now())
    updated_at         = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    domain         = relationship("Domain", back_populates="problems")
    author         = relationship("User", foreign_keys=[created_by])
    problem_skills = relationship("ProblemSkill", back_populates="problem", cascade="all, delete-orphan")
    teams          = relationship("Team", back_populates="problem", cascade="all, delete-orphan")
    discussions    = relationship("Discussion", back_populates="problem", cascade="all, delete-orphan")
    embedding      = relationship("ProblemEmbedding", back_populates="problem", uselist=False, cascade="all, delete-orphan")
    saved_by       = relationship("SavedProblem", back_populates="problem", cascade="all, delete-orphan")


class ProblemSkill(Base):
    __tablename__ = "problem_skills"
    __table_args__ = (UniqueConstraint("problem_id", "skill_id"),)

    id          = Column(Integer, primary_key=True, autoincrement=True)
    problem_id  = Column(UUID(as_uuid=True), ForeignKey("problems.id", ondelete="CASCADE"), nullable=False)
    skill_id    = Column(Integer, ForeignKey("skills.id", ondelete="CASCADE"), nullable=False)
    is_required = Column(Boolean, nullable=False, default=True)

    problem = relationship("Problem", back_populates="problem_skills")
    skill   = relationship("Skill", back_populates="problem_skills")


class SavedProblem(Base):
    __tablename__ = "saved_problems"
    __table_args__ = (UniqueConstraint("user_id", "problem_id"),)

    id         = Column(Integer, primary_key=True, autoincrement=True)
    user_id    = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    problem_id = Column(UUID(as_uuid=True), ForeignKey("problems.id", ondelete="CASCADE"), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    problem = relationship("Problem", back_populates="saved_by")


# ── TEAM ──────────────────────────────────────────────────────
class Team(Base):
    __tablename__ = "teams"

    id            = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    problem_id    = Column(UUID(as_uuid=True), ForeignKey("problems.id", ondelete="CASCADE"), nullable=False)
    name          = Column(String, nullable=False)
    slug          = Column(String, nullable=False, unique=True)
    mission       = Column(Text)
    avatar_url    = Column(String)
    is_recruiting = Column(Boolean, nullable=False, default=True)
    max_size      = Column(Integer, nullable=False, default=6)
    is_active     = Column(Boolean, nullable=False, default=True, index=True)
    created_at    = Column(DateTime(timezone=True), server_default=func.now())
    updated_at    = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    problem       = relationship("Problem", back_populates="teams")
    members       = relationship("TeamMember", back_populates="team", cascade="all, delete-orphan")
    join_requests = relationship("JoinRequest", back_populates="team", cascade="all, delete-orphan")
    tasks         = relationship("Task", back_populates="team", cascade="all, delete-orphan")
    milestones    = relationship("Milestone", back_populates="team", cascade="all, delete-orphan")
    notes         = relationship("Note", back_populates="team", cascade="all, delete-orphan")
    files         = relationship("File", back_populates="team", cascade="all, delete-orphan")
    channels      = relationship("ChatChannel", back_populates="team", cascade="all, delete-orphan")
    showcase      = relationship("Showcase", back_populates="team", uselist=False, cascade="all, delete-orphan")
    invites       = relationship("TeamInvite", back_populates="team", cascade="all, delete-orphan")
    # Read-only: Review.team owns the write side of this foreign key.
    reviews       = relationship("Review", viewonly=True)


class TeamMember(Base):
    __tablename__ = "team_members"
    __table_args__ = (UniqueConstraint("team_id", "user_id"),)

    id        = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    team_id   = Column(UUID(as_uuid=True), ForeignKey("teams.id", ondelete="CASCADE"), nullable=False)
    user_id   = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    role      = Column(Enum(TeamMemberRole), nullable=False, default=TeamMemberRole.member)
    joined_at = Column(DateTime(timezone=True), server_default=func.now())

    team = relationship("Team", back_populates="members")
    user = relationship("User")


class JoinRequest(Base):
    __tablename__ = "join_requests"
    __table_args__ = (UniqueConstraint("team_id", "user_id"),)

    id          = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    team_id     = Column(UUID(as_uuid=True), ForeignKey("teams.id", ondelete="CASCADE"), nullable=False)
    user_id     = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    message     = Column(Text)
    status      = Column(Enum(JoinRequestStatus), nullable=False, default=JoinRequestStatus.pending)
    reviewed_by = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    reviewed_at = Column(DateTime(timezone=True))
    created_at  = Column(DateTime(timezone=True), server_default=func.now())
    updated_at  = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    team     = relationship("Team", back_populates="join_requests")
    user     = relationship("User", foreign_keys=[user_id])
    reviewer = relationship("User", foreign_keys=[reviewed_by])


# ── MILESTONE ─────────────────────────────────────────────────
class Milestone(Base):
    __tablename__ = "milestones"

    id           = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    team_id      = Column(UUID(as_uuid=True), ForeignKey("teams.id", ondelete="CASCADE"), nullable=False)
    created_by   = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    title        = Column(String, nullable=False)
    description  = Column(Text)
    due_date     = Column(DateTime(timezone=True))
    is_complete  = Column(Boolean, nullable=False, default=False)
    completed_at = Column(DateTime(timezone=True))
    sort_order   = Column(Integer, nullable=False, default=0)
    created_at   = Column(DateTime(timezone=True), server_default=func.now())
    updated_at   = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    team  = relationship("Team", back_populates="milestones")
    tasks = relationship("Task", back_populates="milestone")


# ── TASK ──────────────────────────────────────────────────────
class Task(Base):
    __tablename__ = "tasks"
    __table_args__ = (
        Index("ix_tasks_team_status", "team_id", "status"),
        CheckConstraint("progress_pct BETWEEN 0 AND 100", name="ck_task_progress_range"),
    )

    id           = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    team_id      = Column(UUID(as_uuid=True), ForeignKey("teams.id", ondelete="CASCADE"), nullable=False)
    milestone_id = Column(UUID(as_uuid=True), ForeignKey("milestones.id", ondelete="SET NULL"))
    created_by   = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    title        = Column(String, nullable=False)
    description  = Column(Text)
    status       = Column(Enum(TaskStatus), nullable=False, default=TaskStatus.backlog)
    priority     = Column(Enum(TaskPriority), nullable=False, default=TaskPriority.medium)
    due_date     = Column(DateTime(timezone=True))
    sort_order   = Column(Integer, nullable=False, default=0)
    progress_pct = Column(SmallInteger, nullable=False, default=0)
    completed_at = Column(DateTime(timezone=True))
    created_at   = Column(DateTime(timezone=True), server_default=func.now())
    updated_at   = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    team      = relationship("Team", back_populates="tasks")
    milestone = relationship("Milestone", back_populates="tasks")
    creator   = relationship("User", foreign_keys=[created_by])
    assignees = relationship("TaskAssignee", back_populates="task", cascade="all, delete-orphan")


class TaskAssignee(Base):
    __tablename__ = "task_assignees"
    __table_args__ = (UniqueConstraint("task_id", "user_id"),)

    id          = Column(Integer, primary_key=True, autoincrement=True)
    task_id     = Column(UUID(as_uuid=True), ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False)
    user_id     = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    assigned_at = Column(DateTime(timezone=True), server_default=func.now())

    task = relationship("Task", back_populates="assignees")
    user = relationship("User")


# ── NOTE ──────────────────────────────────────────────────────
class Note(Base):
    __tablename__ = "notes"

    id         = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    team_id    = Column(UUID(as_uuid=True), ForeignKey("teams.id", ondelete="CASCADE"), nullable=False)
    created_by = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    title      = Column(String, nullable=False, default="Untitled")
    content    = Column(Text)
    is_pinned  = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    team   = relationship("Team", back_populates="notes")
    author = relationship("User", foreign_keys=[created_by])


# ── FILE ──────────────────────────────────────────────────────
class File(Base):
    __tablename__ = "files"

    id          = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    team_id     = Column(UUID(as_uuid=True), ForeignKey("teams.id", ondelete="CASCADE"), nullable=False)
    uploaded_by = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    file_name   = Column(String, nullable=False)
    storage_key = Column(String, nullable=False, unique=True)
    mime_type   = Column(String, nullable=False)
    size_bytes  = Column(Integer, nullable=False)
    is_pinned   = Column(Boolean, nullable=False, default=False)
    created_at  = Column(DateTime(timezone=True), server_default=func.now())

    team     = relationship("Team", back_populates="files")
    uploader = relationship("User", foreign_keys=[uploaded_by])


# ── CHAT ──────────────────────────────────────────────────────
class ChatChannel(Base):
    __tablename__ = "chat_channels"
    __table_args__ = (UniqueConstraint("team_id", "name"),)

    id          = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    team_id     = Column(UUID(as_uuid=True), ForeignKey("teams.id", ondelete="CASCADE"), nullable=False)
    name        = Column(String, nullable=False)
    description = Column(Text)
    is_default  = Column(Boolean, nullable=False, default=False)
    created_by  = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    created_at  = Column(DateTime(timezone=True), server_default=func.now())

    team     = relationship("Team", back_populates="channels")
    messages = relationship("ChatMessage", back_populates="channel", cascade="all, delete-orphan")


class ChatMessage(Base):
    __tablename__ = "chat_messages"
    __table_args__ = (Index("ix_chat_messages_channel_created", "channel_id", "created_at"),)

    id          = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    channel_id  = Column(UUID(as_uuid=True), ForeignKey("chat_channels.id", ondelete="CASCADE"), nullable=False)
    sender_id   = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    content     = Column(Text, nullable=False)
    is_edited   = Column(Boolean, nullable=False, default=False)
    is_deleted  = Column(Boolean, nullable=False, default=False)
    reply_to_id = Column(UUID(as_uuid=True), ForeignKey("chat_messages.id", ondelete="SET NULL"))
    created_at  = Column(DateTime(timezone=True), server_default=func.now())
    edited_at   = Column(DateTime(timezone=True))

    channel   = relationship("ChatChannel", back_populates="messages")
    sender    = relationship("User", foreign_keys=[sender_id])
    reactions = relationship("MessageReaction", back_populates="message", cascade="all, delete-orphan")


class MessageReaction(Base):
    __tablename__ = "message_reactions"
    __table_args__ = (UniqueConstraint("message_id", "user_id", "emoji"),)

    id         = Column(Integer, primary_key=True, autoincrement=True)
    message_id = Column(UUID(as_uuid=True), ForeignKey("chat_messages.id", ondelete="CASCADE"), nullable=False)
    user_id    = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    emoji      = Column(String, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    message = relationship("ChatMessage", back_populates="reactions")
    user    = relationship("User")


# ── DISCUSSION ────────────────────────────────────────────────
class Discussion(Base):
    __tablename__ = "discussions"
    __table_args__ = (Index("ix_discussions_problem_created", "problem_id", "created_at"),)

    id         = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    problem_id = Column(UUID(as_uuid=True), ForeignKey("problems.id", ondelete="CASCADE"), nullable=False)
    created_by = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    title      = Column(String, nullable=False)
    category   = Column(String, nullable=False, default="general")
    is_pinned  = Column(Boolean, nullable=False, default=False)
    is_locked  = Column(Boolean, nullable=False, default=False)
    view_count = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    problem  = relationship("Problem", back_populates="discussions")
    author   = relationship("User", foreign_keys=[created_by])
    comments = relationship("Comment", back_populates="discussion", cascade="all, delete-orphan")


class Comment(Base):
    __tablename__ = "comments"
    __table_args__ = (Index("ix_comments_discussion_created", "discussion_id", "created_at"),)

    id            = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    discussion_id = Column(UUID(as_uuid=True), ForeignKey("discussions.id", ondelete="CASCADE"), nullable=False)
    parent_id     = Column(UUID(as_uuid=True), ForeignKey("comments.id", ondelete="CASCADE"))
    author_id     = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    body          = Column(Text, nullable=False)
    upvotes       = Column(Integer, nullable=False, default=0)
    is_deleted    = Column(Boolean, nullable=False, default=False)
    created_at    = Column(DateTime(timezone=True), server_default=func.now())
    updated_at    = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    discussion = relationship("Discussion", back_populates="comments")
    author     = relationship("User", foreign_keys=[author_id])
    replies    = relationship(
        "Comment", back_populates="parent", cascade="all, delete-orphan",
    )
    parent     = relationship("Comment", back_populates="replies", remote_side="Comment.id")
    votes      = relationship("CommentVote", back_populates="comment", cascade="all, delete-orphan")


# ── SHOWCASE ──────────────────────────────────────────────────
class Showcase(Base):
    __tablename__ = "showcases"
    __table_args__ = (
        UniqueConstraint("team_id"),
        Index("ix_showcases_published_created", "is_published", "created_at"),
    )

    id             = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    team_id        = Column(UUID(as_uuid=True), ForeignKey("teams.id", ondelete="CASCADE"), nullable=False)
    problem_id     = Column(UUID(as_uuid=True), ForeignKey("problems.id", ondelete="CASCADE"), nullable=False)
    title          = Column(String, nullable=False)
    description    = Column(Text, nullable=False)
    demo_url       = Column(String)
    github_url     = Column(String)
    thumbnail_url  = Column(String)
    impact_metrics = Column(JSONB)
    is_published   = Column(Boolean, nullable=False, default=False)
    view_count     = Column(Integer, nullable=False, default=0)
    created_at     = Column(DateTime(timezone=True), server_default=func.now())
    updated_at     = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    team    = relationship("Team", back_populates="showcase")
    problem = relationship("Problem")
    images  = relationship(
        "ShowcaseImage", back_populates="showcase",
        cascade="all, delete-orphan", order_by="ShowcaseImage.sort_order",
    )


# ── TEAM INVITE ───────────────────────────────────────────────
class InviteStatus(str, enum.Enum):
    pending  = "pending"
    accepted = "accepted"
    declined = "declined"
    revoked  = "revoked"


class TeamInvite(Base):
    """A leader-initiated invitation — the mirror image of a JoinRequest."""
    __tablename__ = "team_invites"
    __table_args__ = (
        UniqueConstraint("team_id", "invitee_id"),
        Index("ix_team_invites_invitee_status", "invitee_id", "status"),
    )

    id         = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    team_id    = Column(UUID(as_uuid=True), ForeignKey("teams.id", ondelete="CASCADE"), nullable=False)
    invitee_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    invited_by = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    role       = Column(Enum(TeamMemberRole), nullable=False, default=TeamMemberRole.member)
    message    = Column(Text)
    status     = Column(Enum(InviteStatus), nullable=False, default=InviteStatus.pending)
    responded_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    team    = relationship("Team", back_populates="invites")
    invitee = relationship("User", foreign_keys=[invitee_id])
    inviter = relationship("User", foreign_keys=[invited_by])


# ── SHOWCASE IMAGES ───────────────────────────────────────────
class ShowcaseImage(Base):
    __tablename__ = "showcase_images"

    id          = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    showcase_id = Column(UUID(as_uuid=True), ForeignKey("showcases.id", ondelete="CASCADE"), nullable=False)
    url         = Column(String, nullable=False)
    storage_key = Column(String)
    caption     = Column(String)
    sort_order  = Column(Integer, nullable=False, default=0)
    created_at  = Column(DateTime(timezone=True), server_default=func.now())

    showcase = relationship("Showcase", back_populates="images")


# ── COMMENT VOTES ─────────────────────────────────────────────
class CommentVote(Base):
    """One upvote per user per comment — keeps `comments.upvotes` honest."""
    __tablename__ = "comment_votes"
    __table_args__ = (UniqueConstraint("comment_id", "user_id"),)

    id         = Column(Integer, primary_key=True, autoincrement=True)
    comment_id = Column(UUID(as_uuid=True), ForeignKey("comments.id", ondelete="CASCADE"), nullable=False)
    user_id    = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    comment = relationship("Comment", back_populates="votes")
    user    = relationship("User")
