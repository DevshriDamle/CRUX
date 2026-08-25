"""
CRUX — FastAPI dependencies injected into route handlers.
"""
from typing import Annotated, Optional
from uuid import UUID

from fastapi import Depends, Query, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.security import get_user_id_from_token
from app.db.base import get_db
from app.models.user import User, UserInterest, UserRole, UserSkill

bearer_scheme = HTTPBearer(auto_error=False, description="JWT access token")


# -- DATABASE SESSION -------------------------------------------
DBSession = Annotated[AsyncSession, Depends(get_db)]


async def _load_user(db: AsyncSession, user_id: UUID) -> Optional[User]:
    """Load a user with everything the profile serializer needs."""
    result = await db.execute(
        select(User)
        .where(User.id == user_id)
        .options(
            selectinload(User.user_skills).selectinload(UserSkill.skill),
            selectinload(User.user_interests).selectinload(UserInterest.interest),
            selectinload(User.looking_for),
            selectinload(User.user_badges),
        )
    )
    return result.scalar_one_or_none()


# -- AUTH -------------------------------------------------------
async def get_current_user(
    request: Request,
    db: DBSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)] = None,
) -> User:
    if credentials is None or not credentials.credentials:
        raise UnauthorizedError("Not authenticated")

    try:
        user_id = get_user_id_from_token(credentials.credentials)
    except JWTError:
        raise UnauthorizedError("Invalid or expired token")

    user = await _load_user(db, user_id)
    if not user or not user.is_active:
        raise UnauthorizedError("User not found")
    if user.is_suspended:
        raise ForbiddenError(
            f"Account suspended: {user.suspended_reason or 'contact support'}"
        )

    request.state.user_id = str(user.id)
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


async def get_verified_user(current_user: CurrentUser) -> User:
    """For actions that should require a confirmed email address."""
    if not current_user.email_verified:
        raise ForbiddenError("Please verify your email address to do that")
    return current_user


VerifiedUser = Annotated[User, Depends(get_verified_user)]


async def get_current_moderator(current_user: CurrentUser) -> User:
    if current_user.role not in (UserRole.admin, UserRole.moderator):
        raise ForbiddenError("Moderator access required")
    return current_user


CurrentAdmin = Annotated[User, Depends(get_current_moderator)]


async def get_current_superadmin(current_user: CurrentUser) -> User:
    if current_user.role != UserRole.admin:
        raise ForbiddenError("Administrator access required")
    return current_user


SuperAdmin = Annotated[User, Depends(get_current_superadmin)]


# -- OPTIONAL AUTH (public endpoints that show more when logged in) --
async def get_optional_user(
    db: DBSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)] = None,
) -> Optional[User]:
    if credentials is None or not credentials.credentials:
        return None
    try:
        user_id = get_user_id_from_token(credentials.credentials)
    except JWTError:
        return None
    user = await _load_user(db, user_id)
    if not user or not user.is_active or user.is_suspended:
        return None
    return user


OptionalUser = Annotated[Optional[User], Depends(get_optional_user)]


# -- PAGINATION -------------------------------------------------
class PaginationParams:
    def __init__(
        self,
        page: int = Query(default=1, ge=1, le=10_000, description="Page number"),
        page_size: int = Query(default=20, ge=1, le=100, description="Items per page"),
    ):
        self.page = page
        self.page_size = page_size
        self.offset = (page - 1) * page_size
        self.limit = page_size


Pagination = Annotated[PaginationParams, Depends(PaginationParams)]

__all__ = [
    "DBSession", "CurrentUser", "VerifiedUser", "CurrentAdmin", "SuperAdmin",
    "OptionalUser", "Pagination", "PaginationParams", "get_current_user",
    "get_optional_user", "status",
]
