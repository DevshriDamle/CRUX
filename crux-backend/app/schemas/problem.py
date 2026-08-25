"""
CRUX Pydantic Schemas — problems, teams, workspace, discussions and showcases.

Response models built from ORM rows flatten association objects in a
`mode="before"` validator so the frontend receives the shape it expects
(`required_skills`, `assignees`, `created_by`, ...).
"""
from datetime import datetime
from typing import Any, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

from app.models.problem import (
    ImpactCategory, InviteStatus, JoinRequestStatus, ProblemDuration,
    ProblemStatus, TaskPriority, TaskStatus, TeamMemberRole,
)
from app.schemas.common import loaded, normalise_link
from app.schemas.user import SkillOut, UserBrief


def _safe_url(v: Optional[str]) -> Optional[str]:
    """Normalise a user-supplied link and reject non-http schemes."""
    return normalise_link(v, "Link")


# -- DOMAIN -----------------------------------------------------
class DomainOut(BaseModel):
    id: int
    name: str
    slug: str
    icon: Optional[str] = None
    description: Optional[str] = None

    model_config = {"from_attributes": True}


# -- PROBLEM ----------------------------------------------------
class ProblemSkillOut(BaseModel):
    skill: SkillOut
    is_required: bool

    model_config = {"from_attributes": True}


class CreateProblemRequest(BaseModel):
    title:              str = Field(min_length=10, max_length=200)
    description:        str = Field(min_length=50, max_length=5000)
    domain_id:          Optional[int] = None
    impact_category:    ImpactCategory = ImpactCategory.other
    duration:           Optional[ProblemDuration] = None
    expected_team_size: Optional[int] = Field(None, ge=1, le=50)
    location:           Optional[str] = Field(None, max_length=120)
    is_remote:          bool = True
    skill_ids:          List[int] = Field(default_factory=list, max_length=20)

    @field_validator("title", "description", mode="after")
    @classmethod
    def _collapse_whitespace(cls, v: str) -> str:
        cleaned = " ".join(v.split()) if "\n" not in v else v.strip()
        if not cleaned:
            raise ValueError("cannot be blank")
        return cleaned


class UpdateProblemRequest(BaseModel):
    title:              Optional[str] = Field(None, min_length=10, max_length=200)
    description:        Optional[str] = Field(None, min_length=50, max_length=5000)
    domain_id:          Optional[int] = None
    impact_category:    Optional[ImpactCategory] = None
    duration:           Optional[ProblemDuration] = None
    expected_team_size: Optional[int] = Field(None, ge=1, le=50)
    location:           Optional[str] = Field(None, max_length=120)
    status:             Optional[ProblemStatus] = None
    is_remote:          Optional[bool] = None
    skill_ids:          Optional[List[int]] = Field(None, max_length=20)


class ProblemBrief(BaseModel):
    id:                 UUID
    title:              str
    slug:               str
    status:             ProblemStatus
    impact_category:    ImpactCategory
    domain:             Optional[DomainOut] = None
    required_skills:    List[ProblemSkillOut] = []
    expected_team_size: Optional[int] = None
    duration:           Optional[ProblemDuration] = None
    team_count:         int = 0
    member_count:       int = 0
    discussion_count:   int = 0
    view_count:         int = 0
    save_count:         int = 0
    is_saved:           bool = False
    created_at:         datetime
    created_by:         Optional[UserBrief] = None

    model_config = {"from_attributes": True}

    @model_validator(mode="before")
    @classmethod
    def _flatten(cls, value: Any) -> Any:
        if isinstance(value, dict) or not hasattr(value, "slug"):
            return value
        data = {
            field: getattr(value, field, None)
            for field in (
                "id", "title", "slug", "status", "impact_category",
                "expected_team_size", "duration", "view_count", "save_count",
                "created_at", "description", "location", "is_remote", "updated_at",
            )
        }
        data["domain"] = loaded(value, "domain")
        data["required_skills"] = list(loaded(value, "problem_skills") or [])
        # `author` is the relationship; `created_by` on the model is a raw UUID.
        data["created_by"] = loaded(value, "author")
        # Counters are attached transiently by ProblemService.
        for counter in ("team_count", "member_count", "discussion_count"):
            data[counter] = getattr(value, counter, 0) or 0
        data["is_saved"] = bool(getattr(value, "is_saved", False))
        return data


class ProblemDetail(ProblemBrief):
    description: str
    location:    Optional[str] = None
    is_remote:   bool = True
    updated_at:  Optional[datetime] = None


# -- TEAM -------------------------------------------------------
class CreateTeamRequest(BaseModel):
    problem_id: UUID
    name:       str = Field(min_length=2, max_length=100)
    mission:    Optional[str] = Field(None, max_length=400)
    max_size:   int = Field(default=6, ge=2, le=50)


class UpdateTeamRequest(BaseModel):
    name:          Optional[str] = Field(None, min_length=2, max_length=100)
    mission:       Optional[str] = Field(None, max_length=400)
    max_size:      Optional[int] = Field(None, ge=2, le=50)
    is_recruiting: Optional[bool] = None


class TeamMemberOut(BaseModel):
    user:      UserBrief
    role:      TeamMemberRole
    joined_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


def flatten_team(value: Any, *, detailed: bool = False) -> Any:
    """Turn a `Team` ORM row into the dict the team schemas expect."""
    if isinstance(value, dict) or not hasattr(value, "slug"):
        return value
    members = [m for m in (loaded(value, "members") or []) if loaded(m, "user")]
    data = {
        field: getattr(value, field, None)
        for field in ("id", "name", "slug", "mission", "is_recruiting", "max_size", "created_at")
    }
    data["members"] = members
    data["member_count"] = getattr(value, "member_count", None) or len(members)
    if detailed:
        data["problem"] = loaded(value, "problem")
        for field in ("progress_pct", "total_tasks", "done_tasks", "open_requests"):
            data[field] = getattr(value, field, 0) or 0
        data["my_role"] = getattr(value, "my_role", None)
    return data


class TeamBrief(BaseModel):
    id:            UUID
    name:          str
    slug:          str
    mission:       Optional[str] = None
    is_recruiting: bool
    max_size:      int
    member_count:  int = 0
    members:       List[TeamMemberOut] = []
    created_at:    datetime

    model_config = {"from_attributes": True}

    @model_validator(mode="before")
    @classmethod
    def _flatten(cls, value: Any) -> Any:
        return flatten_team(value, detailed=cls is not TeamBrief)


class TeamOut(TeamBrief):
    progress_pct:  int = 0
    total_tasks:   int = 0
    done_tasks:    int = 0
    open_requests: int = 0
    my_role:       Optional[TeamMemberRole] = None
    problem:       Optional[ProblemBrief] = None


class JoinRequestCreate(BaseModel):
    message: Optional[str] = Field(None, max_length=500)


class JoinRequestOut(BaseModel):
    id:         UUID
    user:       Optional[UserBrief] = None
    team:       Optional[TeamBrief] = None
    message:    Optional[str] = None
    status:     JoinRequestStatus
    created_at: datetime

    model_config = {"from_attributes": True}

    @model_validator(mode="before")
    @classmethod
    def _flatten(cls, value: Any) -> Any:
        if isinstance(value, dict) or not hasattr(value, "status"):
            return value
        return {
            "id": value.id,
            "message": value.message,
            "status": value.status,
            "created_at": value.created_at,
            "user": loaded(value, "user"),
            "team": loaded(value, "team"),
        }


class ReviewJoinRequest(BaseModel):
    status: JoinRequestStatus

    @field_validator("status", mode="after")
    @classmethod
    def _decidable(cls, v: JoinRequestStatus) -> JoinRequestStatus:
        if v not in (JoinRequestStatus.accepted, JoinRequestStatus.rejected):
            raise ValueError("status must be 'accepted' or 'rejected'")
        return v


class CreateInviteRequest(BaseModel):
    username: Optional[str] = Field(None, min_length=3, max_length=30)
    user_id:  Optional[UUID] = None
    role:     TeamMemberRole = TeamMemberRole.member
    message:  Optional[str] = Field(None, max_length=500)

    @model_validator(mode="after")
    def _need_a_target(self) -> "CreateInviteRequest":
        if not self.username and not self.user_id:
            raise ValueError("Provide either username or user_id")
        return self


class InviteOut(BaseModel):
    id:         UUID
    team:       Optional[TeamBrief] = None
    invitee:    Optional[UserBrief] = None
    inviter:    Optional[UserBrief] = None
    role:       TeamMemberRole
    message:    Optional[str] = None
    status:     InviteStatus
    created_at: datetime

    model_config = {"from_attributes": True}

    @model_validator(mode="before")
    @classmethod
    def _flatten(cls, value: Any) -> Any:
        if isinstance(value, dict) or not hasattr(value, "status"):
            return value
        return {
            "id": value.id,
            "role": value.role,
            "message": value.message,
            "status": value.status,
            "created_at": value.created_at,
            "team": loaded(value, "team"),
            "invitee": loaded(value, "invitee"),
            "inviter": loaded(value, "inviter"),
        }


class RespondInviteRequest(BaseModel):
    action: str = Field(pattern="^(accept|decline)$")


class UpdateMemberRoleRequest(BaseModel):
    role: TeamMemberRole


# -- TASK -------------------------------------------------------
class CreateTaskRequest(BaseModel):
    title:        str = Field(min_length=2, max_length=200)
    description:  Optional[str] = Field(None, max_length=5000)
    status:       TaskStatus   = TaskStatus.backlog
    priority:     TaskPriority = TaskPriority.medium
    due_date:     Optional[datetime] = None
    milestone_id: Optional[UUID] = None
    assignee_ids: List[UUID] = Field(default_factory=list, max_length=20)


class UpdateTaskRequest(BaseModel):
    title:        Optional[str] = Field(None, min_length=2, max_length=200)
    description:  Optional[str] = Field(None, max_length=5000)
    status:       Optional[TaskStatus] = None
    priority:     Optional[TaskPriority] = None
    due_date:     Optional[datetime] = None
    milestone_id: Optional[UUID] = None
    assignee_ids: Optional[List[UUID]] = Field(None, max_length=20)
    progress_pct: Optional[int] = Field(None, ge=0, le=100)
    sort_order:   Optional[int] = Field(None, ge=0, le=100_000)


class TaskOut(BaseModel):
    id:           UUID
    title:        str
    description:  Optional[str] = None
    status:       TaskStatus
    priority:     TaskPriority
    due_date:     Optional[datetime] = None
    progress_pct: int = 0
    milestone_id: Optional[UUID] = None
    sort_order:   int = 0
    assignees:    List[UserBrief] = []
    creator:      Optional[UserBrief] = None
    created_at:   datetime
    updated_at:   Optional[datetime] = None

    model_config = {"from_attributes": True}

    @model_validator(mode="before")
    @classmethod
    def _flatten(cls, value: Any) -> Any:
        if isinstance(value, dict) or not hasattr(value, "status"):
            return value
        data = {
            field: getattr(value, field, None)
            for field in (
                "id", "title", "description", "status", "priority", "due_date",
                "progress_pct", "milestone_id", "sort_order", "created_at", "updated_at",
            )
        }
        data["assignees"] = [
            a.user for a in (loaded(value, "assignees") or []) if loaded(a, "user")
        ]
        data["creator"] = loaded(value, "creator")
        return data


class BoardOut(BaseModel):
    backlog:     List[TaskOut] = []
    in_progress: List[TaskOut] = []
    in_review:   List[TaskOut] = []
    done:        List[TaskOut] = []


# -- MILESTONE --------------------------------------------------
class CreateMilestoneRequest(BaseModel):
    title:       str = Field(min_length=2, max_length=200)
    description: Optional[str] = Field(None, max_length=2000)
    due_date:    Optional[datetime] = None


class MilestoneOut(BaseModel):
    id:          UUID
    title:       str
    description: Optional[str] = None
    due_date:    Optional[datetime] = None
    is_complete: bool
    sort_order:  int
    created_at:  datetime

    model_config = {"from_attributes": True}


# -- NOTE -------------------------------------------------------
class CreateNoteRequest(BaseModel):
    title:   str = Field(default="Untitled", max_length=200)
    content: Optional[str] = Field(None, max_length=100_000)


class UpdateNoteRequest(BaseModel):
    title:     Optional[str] = Field(None, max_length=200)
    content:   Optional[str] = Field(None, max_length=100_000)
    is_pinned: Optional[bool] = None


class NoteOut(BaseModel):
    id:         UUID
    title:      str
    content:    Optional[str] = None
    is_pinned:  bool
    author:     Optional[UserBrief] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


# -- FILES ------------------------------------------------------
class FileOut(BaseModel):
    id:          UUID
    file_name:   str
    url:         str
    mime_type:   str
    size_bytes:  int
    is_pinned:   bool = False
    uploader:    Optional[UserBrief] = None
    created_at:  datetime


# -- CHAT -------------------------------------------------------
class ChannelOut(BaseModel):
    id:          UUID
    name:        str
    description: Optional[str] = None
    is_default:  bool
    created_at:  datetime

    model_config = {"from_attributes": True}


class CreateChannelRequest(BaseModel):
    name:        str = Field(min_length=1, max_length=40, pattern=r"^[a-z0-9][a-z0-9-_]*$")
    description: Optional[str] = Field(None, max_length=200)


class SendMessageRequest(BaseModel):
    content:     str = Field(min_length=1, max_length=4000)
    reply_to_id: Optional[UUID] = None

    @field_validator("content", mode="after")
    @classmethod
    def _not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Message cannot be blank")
        return v


class MessageOut(BaseModel):
    id:          UUID
    content:     str
    is_edited:   bool
    sender:      Optional[UserBrief] = None
    reply_to_id: Optional[UUID] = None
    created_at:  datetime

    model_config = {"from_attributes": True}


# -- DISCUSSION -------------------------------------------------
class CreateDiscussionRequest(BaseModel):
    title:    str = Field(min_length=5, max_length=200)
    category: str = Field(default="general", pattern="^(general|idea|feedback|resource|question)$")
    body:     Optional[str] = Field(None, max_length=5000)


class UpdateDiscussionRequest(BaseModel):
    title:     Optional[str] = Field(None, min_length=5, max_length=200)
    category:  Optional[str] = Field(None, pattern="^(general|idea|feedback|resource|question)$")
    is_pinned: Optional[bool] = None
    is_locked: Optional[bool] = None


class CreateCommentRequest(BaseModel):
    body:      str = Field(min_length=1, max_length=5000)
    parent_id: Optional[UUID] = None

    @field_validator("body", mode="after")
    @classmethod
    def _not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Comment cannot be blank")
        return v


class UpdateCommentRequest(BaseModel):
    body: str = Field(min_length=1, max_length=5000)


class CommentOut(BaseModel):
    id:            UUID
    body:          str
    upvotes:       int
    has_upvoted:   bool = False
    author:        Optional[UserBrief] = None
    parent_id:     Optional[UUID] = None
    is_deleted:    bool = False
    created_at:    datetime
    updated_at:    Optional[datetime] = None
    replies:       List["CommentOut"] = []

    model_config = {"from_attributes": True}

    @model_validator(mode="before")
    @classmethod
    def _flatten(cls, value: Any) -> Any:
        if isinstance(value, dict) or not hasattr(value, "body"):
            return value
        return {
            field: getattr(value, field, None)
            for field in (
                "id", "body", "upvotes", "parent_id",
                "is_deleted", "created_at", "updated_at",
            )
        } | {
            "author": loaded(value, "author"),
            "has_upvoted": bool(getattr(value, "has_upvoted", False)),
            # DiscussionService builds the tree in `replies_list`; the ORM
            # `replies` relationship is never lazy-loaded in async context.
            "replies": getattr(value, "replies_list", None) or [],
        }


class DiscussionOut(BaseModel):
    id:            UUID
    title:         str
    category:      str
    is_pinned:     bool
    is_locked:     bool = False
    view_count:    int
    author:        Optional[UserBrief] = None
    comment_count: int = 0
    last_activity_at: Optional[datetime] = None
    created_at:    datetime

    model_config = {"from_attributes": True}

    @model_validator(mode="before")
    @classmethod
    def _flatten(cls, value: Any) -> Any:
        if isinstance(value, dict) or not hasattr(value, "category"):
            return value
        data = {
            field: getattr(value, field, None)
            for field in (
                "id", "title", "category", "is_pinned", "is_locked",
                "view_count", "created_at", "problem_id",
            )
        }
        data["author"] = loaded(value, "author")
        data["comment_count"] = getattr(value, "comment_count", 0) or 0
        data["last_activity_at"] = getattr(value, "last_activity_at", None)
        # DiscussionService assembles the nested tree here; the ORM `comments`
        # relationship is deliberately never touched during serialization.
        data["comments"] = getattr(value, "comment_tree", None) or []
        return data


class DiscussionDetail(DiscussionOut):
    problem_id: UUID
    comments:   List[CommentOut] = []


# -- SHOWCASE ---------------------------------------------------
class ShowcaseImageOut(BaseModel):
    id:         UUID
    url:        str
    caption:    Optional[str] = None
    sort_order: int = 0

    model_config = {"from_attributes": True}


class CreateShowcaseRequest(BaseModel):
    title:          str = Field(min_length=5, max_length=200)
    description:    str = Field(min_length=20, max_length=5000)
    demo_url:       Optional[str] = Field(None, max_length=400)
    github_url:     Optional[str] = Field(None, max_length=400)
    thumbnail_url:  Optional[str] = Field(None, max_length=400)
    impact_metrics: Optional[dict] = None
    is_published:   bool = False

    _urls = field_validator("demo_url", "github_url", "thumbnail_url", mode="after")(
        staticmethod(_safe_url)
    )


class UpdateShowcaseRequest(BaseModel):
    title:          Optional[str] = Field(None, min_length=5, max_length=200)
    description:    Optional[str] = Field(None, min_length=20, max_length=5000)
    demo_url:       Optional[str] = Field(None, max_length=400)
    github_url:     Optional[str] = Field(None, max_length=400)
    thumbnail_url:  Optional[str] = Field(None, max_length=400)
    impact_metrics: Optional[dict] = None
    is_published:   Optional[bool] = None

    _urls = field_validator("demo_url", "github_url", "thumbnail_url", mode="after")(
        staticmethod(_safe_url)
    )


class ShowcaseOut(BaseModel):
    id:             UUID
    title:          str
    description:    str
    demo_url:       Optional[str] = None
    github_url:     Optional[str] = None
    thumbnail_url:  Optional[str] = None
    impact_metrics: Optional[dict] = None
    is_published:   bool
    view_count:     int
    images:         List[ShowcaseImageOut] = []
    team:           Optional[TeamBrief] = None
    problem:        Optional[ProblemBrief] = None
    created_at:     datetime
    updated_at:     Optional[datetime] = None

    model_config = {"from_attributes": True}


# -- AI MATCH ---------------------------------------------------
class MatchReasons(BaseModel):
    shared_interests:       List[str] = []
    complementary_skills:   List[str] = []
    skills_you_have:        List[str] = []
    skills_you_could_learn: List[str] = []
    your_skills_they_need:  List[str] = []
    summary:                Optional[str] = None


class MatchOut(BaseModel):
    match_score:   float = Field(ge=0.0, le=1.0)
    match_reasons: Optional[MatchReasons] = None
    user:          Optional[UserBrief] = None
    problem:       Optional[ProblemBrief] = None


class TeamRecommendation(BaseModel):
    """A recruiting team on a problem that matches you."""
    team:          TeamBrief
    problem:       Optional[ProblemBrief] = None
    match_score:   float = Field(ge=0.0, le=1.0)
    match_reasons: Optional[MatchReasons] = None
    open_seats:    int


# -- SEARCH -----------------------------------------------------
class SearchResults(BaseModel):
    problems: List[ProblemBrief] = []
    people:   List[UserBrief] = []
    teams:    List[TeamBrief] = []


CommentOut.model_rebuild()
