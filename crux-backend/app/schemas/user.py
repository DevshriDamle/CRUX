"""
CRUX Pydantic Schemas — auth, profile and reputation payloads.

Response models that are built straight from ORM rows use a `mode="before"`
validator to flatten the association objects (`user_skills`, `user_badges`, ...)
into the shape the frontend consumes. Doing it here keeps the services free of
serialization plumbing.
"""
from datetime import datetime
from typing import Any, List, Optional
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

from app.core.security import validate_password_strength
from app.schemas.common import loaded, normalise_link
from app.models.user import (
    Availability, LookingForType, ProfileVisibility, ReputationLevel, SkillLevel, UserRole,
)

USERNAME_PATTERN = r"^[a-z0-9_]+$"
RESERVED_USERNAMES = {
    "admin", "root", "api", "auth", "login", "logout", "register", "me",
    "settings", "dashboard", "crux", "support", "help", "about", "null",
    "undefined", "system", "moderator", "new", "edit", "delete",
}


def _password_field(**kwargs) -> Any:
    return Field(min_length=8, max_length=128, **kwargs)


class _PasswordMixin(BaseModel):
    @field_validator("password", "new_password", check_fields=False)
    @classmethod
    def _strong_enough(cls, v: str) -> str:
        problems = validate_password_strength(v)
        if problems:
            raise ValueError("Password " + "; ".join(problems))
        return v


# -- AUTH -------------------------------------------------------
class RegisterRequest(_PasswordMixin):
    email: EmailStr
    username: str = Field(min_length=3, max_length=30, pattern=USERNAME_PATTERN)
    full_name: str = Field(min_length=2, max_length=100)
    password: str = _password_field()

    @field_validator("username", mode="before")
    @classmethod
    def _normalise_username(cls, v: str) -> str:
        return v.strip().lower() if isinstance(v, str) else v

    @field_validator("username", mode="after")
    @classmethod
    def _not_reserved(cls, v: str) -> str:
        if v in RESERVED_USERNAMES:
            raise ValueError("That username is reserved")
        return v

    @field_validator("email", mode="after")
    @classmethod
    def _lower_email(cls, v: str) -> str:
        return v.lower()

    @field_validator("full_name", mode="after")
    @classmethod
    def _clean_name(cls, v: str) -> str:
        cleaned = " ".join(v.split())
        if len(cleaned) < 2:
            raise ValueError("Full name is too short")
        return cleaned


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email", mode="after")
    @classmethod
    def _lower_email(cls, v: str) -> str:
        return v.lower()


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int  # seconds


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=10)


class GoogleAuthUrlResponse(BaseModel):
    auth_url: str
    state: str


class GoogleCallbackRequest(BaseModel):
    code: str = Field(min_length=1)
    state: Optional[str] = None


class ForgotPasswordRequest(BaseModel):
    email: EmailStr

    @field_validator("email", mode="after")
    @classmethod
    def _lower_email(cls, v: str) -> str:
        return v.lower()


class ResetPasswordRequest(_PasswordMixin):
    token: str = Field(min_length=10)
    new_password: str = _password_field()


class ChangePasswordRequest(_PasswordMixin):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = _password_field()


class VerifyEmailRequest(BaseModel):
    token: str = Field(min_length=10)


# -- LOOKUPS ----------------------------------------------------
class SkillOut(BaseModel):
    id: int
    name: str
    slug: str
    category: Optional[str] = None

    model_config = {"from_attributes": True}


class UserSkillOut(BaseModel):
    skill: SkillOut
    level: SkillLevel

    model_config = {"from_attributes": True}


class InterestOut(BaseModel):
    id: int
    name: str
    slug: str
    icon: Optional[str] = None

    model_config = {"from_attributes": True}


class BadgeOut(BaseModel):
    slug: str
    name: str
    description: str
    icon: str
    points: int
    awarded_at: Optional[datetime] = None

    model_config = {"from_attributes": True}

    @model_validator(mode="before")
    @classmethod
    def _flatten(cls, value: Any) -> Any:
        """Accept either a Badge or a UserBadge (which nests the Badge)."""
        badge = getattr(value, "badge", None)
        if badge is None:
            return value
        return {
            "slug": badge.slug,
            "name": badge.name,
            "description": badge.description,
            "icon": badge.icon,
            "points": badge.points,
            "awarded_at": getattr(value, "awarded_at", None),
        }


# -- USER -------------------------------------------------------
class UserBrief(BaseModel):
    """Compact user card - used in lists, team members, match results."""
    id: UUID
    username: str
    full_name: str
    avatar_url: Optional[str] = None
    reputation_level: ReputationLevel
    reputation_score: int

    model_config = {"from_attributes": True}


PUBLIC_PROFILE_FIELDS = (
    "id", "username", "full_name", "avatar_url", "bio", "mission_statement",
    "location", "availability", "reputation_score", "reputation_level",
    "github_url", "linkedin_url", "portfolio_url", "created_at",
)

PRIVATE_PROFILE_FIELDS = (
    "email", "role", "email_verified", "profile_visibility", "show_email",
    "show_skills", "show_reputation", "allow_ai_matching", "updated_at",
)


def flatten_user(value: Any) -> Any:
    """Turn a `User` ORM row into the flat dict the profile schemas expect."""
    if isinstance(value, dict) or not hasattr(value, "user_skills"):
        return value
    return {
        **{field: getattr(value, field, None) for field in PUBLIC_PROFILE_FIELDS},
        "skills": [us for us in (loaded(value, "user_skills") or []) if loaded(us, "skill")],
        "interests": [
            ui.interest for ui in (loaded(value, "user_interests") or []) if loaded(ui, "interest")
        ],
        "looking_for": [lf.looking_for for lf in (loaded(value, "looking_for") or [])],
        "badges": [ub for ub in (loaded(value, "user_badges") or []) if loaded(ub, "badge")],
    }


class UserProfile(BaseModel):
    """Full profile as shown on a profile page."""
    id: UUID
    username: str
    full_name: str
    avatar_url: Optional[str] = None
    bio: Optional[str] = None
    mission_statement: Optional[str] = None
    location: Optional[str] = None
    availability: Availability
    reputation_score: int
    reputation_level: ReputationLevel
    github_url: Optional[str] = None
    linkedin_url: Optional[str] = None
    portfolio_url: Optional[str] = None
    skills: List[UserSkillOut] = []
    interests: List[InterestOut] = []
    looking_for: List[LookingForType] = []
    badges: List[BadgeOut] = []
    created_at: datetime

    model_config = {"from_attributes": True}

    @model_validator(mode="before")
    @classmethod
    def _flatten(cls, value: Any) -> Any:
        base = flatten_user(value)
        if isinstance(base, dict) and cls is not UserProfile:
            # PrivateUserProfile and friends also need the owner-only fields.
            base.update(
                {field: getattr(value, field, None) for field in PRIVATE_PROFILE_FIELDS}
            )
            base["has_password"] = bool(getattr(value, "hashed_password", None))
        return base


class PrivateUserProfile(UserProfile):
    """Everything in UserProfile plus the fields only the owner may see."""
    email: EmailStr
    role: UserRole
    email_verified: bool
    profile_visibility: ProfileVisibility
    show_email: bool
    show_skills: bool
    show_reputation: bool
    allow_ai_matching: bool
    has_password: bool = False
    updated_at: Optional[datetime] = None


class UpdateProfileRequest(BaseModel):
    full_name:          Optional[str] = Field(None, min_length=2, max_length=100)
    username:           Optional[str] = Field(None, min_length=3, max_length=30, pattern=USERNAME_PATTERN)
    bio:                Optional[str] = Field(None, max_length=500)
    mission_statement:  Optional[str] = Field(None, max_length=400)
    location:           Optional[str] = Field(None, max_length=100)
    availability:       Optional[Availability] = None
    github_url:         Optional[str] = Field(None, max_length=300)
    linkedin_url:       Optional[str] = Field(None, max_length=300)
    portfolio_url:      Optional[str] = Field(None, max_length=300)
    show_email:         Optional[bool] = None
    show_skills:        Optional[bool] = None
    show_reputation:    Optional[bool] = None
    allow_ai_matching:  Optional[bool] = None
    profile_visibility: Optional[ProfileVisibility] = None

    @field_validator("username", mode="before")
    @classmethod
    def _normalise_username(cls, v):
        return v.strip().lower() if isinstance(v, str) else v

    @field_validator("username", mode="after")
    @classmethod
    def _not_reserved(cls, v):
        if v and v in RESERVED_USERNAMES:
            raise ValueError("That username is reserved")
        return v

    @field_validator("github_url", "linkedin_url", "portfolio_url", mode="after")
    @classmethod
    def _safe_url(cls, v: Optional[str]) -> Optional[str]:
        """Only http(s) links - blocks `javascript:` payloads rendered as anchors."""
        return normalise_link(v, "Profile link")


class SkillAssignment(BaseModel):
    skill_id: int = Field(ge=1)
    level: SkillLevel = SkillLevel.intermediate


class UpdateSkillsRequest(BaseModel):
    skills: List[SkillAssignment] = Field(default_factory=list, max_length=40)


class UpdateInterestsRequest(BaseModel):
    interest_ids: List[int] = Field(default_factory=list, max_length=30)


class UpdateLookingForRequest(BaseModel):
    looking_for: List[LookingForType] = Field(default_factory=list, max_length=10)


class AvatarResponse(BaseModel):
    avatar_url: str


# -- CONNECTIONS ------------------------------------------------
class ConnectionOut(BaseModel):
    id: UUID
    status: str
    direction: str          # "incoming" | "outgoing"
    user: UserBrief         # the *other* person
    created_at: datetime

    model_config = {"from_attributes": True}


class ConnectionActionRequest(BaseModel):
    action: str = Field(pattern="^(accept|decline|block)$")


# -- REPUTATION -------------------------------------------------
class ReputationEventOut(BaseModel):
    id: int
    event_type: str
    points: int
    description: Optional[str] = None
    context_type: Optional[str] = None
    context_id: Optional[UUID] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ReputationSummary(BaseModel):
    score: int
    level: ReputationLevel
    next_level: Optional[ReputationLevel] = None
    points_to_next_level: Optional[int] = None
    progress_pct: int
    badges: List[BadgeOut] = []
    recent_events: List[ReputationEventOut] = []
    breakdown: dict = {}


class CreateReviewRequest(BaseModel):
    reviewee_id: UUID
    rating: int = Field(ge=1, le=5)
    comment: Optional[str] = Field(None, max_length=1000)


class ReviewOut(BaseModel):
    id: UUID
    rating: int
    comment: Optional[str] = None
    reviewer: Optional[UserBrief] = None
    created_at: datetime

    model_config = {"from_attributes": True}


# -- NOTIFICATIONS ----------------------------------------------
class NotificationOut(BaseModel):
    id: UUID
    type: str
    title: str
    body: Optional[str] = None
    action_url: Optional[str] = None
    is_read: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class UnreadCountResponse(BaseModel):
    unread: int
