"""CRUX API — Users, profiles, connections and reputation (Features 2 & 8)."""
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Query, UploadFile

from app.core.dependencies import CurrentUser, DBSession, OptionalUser, Pagination
from app.core.exceptions import ForbiddenError, NotFoundError
from app.schemas.common import Message, Page
from app.schemas.problem import ShowcaseOut, TeamBrief
from app.schemas.user import (
    AvatarResponse, PrivateUserProfile, ReputationSummary, ReviewOut,
    UpdateInterestsRequest, UpdateLookingForRequest, UpdateProfileRequest,
    UpdateSkillsRequest, UserProfile,
)
from app.services.matching_service import MatchingService, upsert_user_embedding
from app.services.reputation_service import ReputationService
from app.services.user_service import UserService

router = APIRouter(prefix="/users", tags=["Users"])


# -- ME ---------------------------------------------------------
@router.get("/me", response_model=PrivateUserProfile)
async def get_me(current_user: CurrentUser):
    return current_user


@router.patch("/me", response_model=PrivateUserProfile)
async def update_me(body: UpdateProfileRequest, current_user: CurrentUser, db: DBSession):
    user = await UserService(db).update_profile(current_user.id, body)
    await _refresh_matching_profile(db, user)
    return user


@router.delete("/me", response_model=Message)
async def deactivate_me(current_user: CurrentUser, db: DBSession):
    """Soft-delete: the account stops working, contributions stay attributed."""
    await UserService(db).deactivate(current_user)
    return Message(message="Your account has been deactivated")


@router.patch("/me/skills", response_model=PrivateUserProfile)
async def update_skills(body: UpdateSkillsRequest, current_user: CurrentUser, db: DBSession):
    service = UserService(db)
    await service.update_skills(current_user.id, body.skills)
    user = await service.get_by_id(current_user.id, refresh=True)
    await _refresh_matching_profile(db, user)
    return user


@router.patch("/me/interests", response_model=PrivateUserProfile)
async def update_interests(
    body: UpdateInterestsRequest, current_user: CurrentUser, db: DBSession
):
    service = UserService(db)
    await service.update_interests(current_user.id, body.interest_ids)
    user = await service.get_by_id(current_user.id, refresh=True)
    await _refresh_matching_profile(db, user)
    return user


@router.patch("/me/looking-for", response_model=PrivateUserProfile)
async def update_looking_for(
    body: UpdateLookingForRequest, current_user: CurrentUser, db: DBSession
):
    service = UserService(db)
    await service.update_looking_for(current_user.id, body.looking_for)
    user = await service.get_by_id(current_user.id, refresh=True)
    await _refresh_matching_profile(db, user)
    return user


@router.post("/me/avatar", response_model=AvatarResponse)
async def upload_avatar(file: UploadFile, current_user: CurrentUser, db: DBSession):
    from app.services.storage_service import StorageService

    _, url = await StorageService().upload_avatar(file, str(current_user.id))
    current_user.avatar_url = url
    await db.flush()
    return AvatarResponse(avatar_url=url)


# -- REPUTATION -------------------------------------------------
@router.get("/me/reputation", response_model=ReputationSummary, tags=["Reputation"])
async def my_reputation(current_user: CurrentUser, db: DBSession):
    return await ReputationService(db).summary(current_user.id)


@router.get("/me/reviews", response_model=List[ReviewOut], tags=["Reputation"])
async def my_reviews(current_user: CurrentUser, db: DBSession):
    return await ReputationService(db).reviews_for_user(current_user.id)


# -- CONNECTIONS ------------------------------------------------
@router.get("/me/connections", tags=["Connections"])
async def get_connections(
    current_user: CurrentUser,
    db: DBSession,
    pagination: Pagination,
    status: str = Query("accepted", pattern="^(accepted|pending|blocked)$"),
):
    return await UserService(db).get_connections(current_user.id, pagination, status)


@router.post("/{user_id}/connect", tags=["Connections"])
async def send_connection(user_id: UUID, current_user: CurrentUser, db: DBSession):
    return await UserService(db).send_connection_request(current_user.id, user_id)


@router.patch("/connections/{connection_id}", tags=["Connections"])
async def respond_connection(
    connection_id: UUID,
    current_user: CurrentUser,
    db: DBSession,
    action: str = Query(pattern="^(accept|decline|block)$"),
):
    return await UserService(db).respond_connection(connection_id, current_user.id, action)


# -- DIRECTORY --------------------------------------------------
@router.get("", response_model=Page[UserProfile], tags=["Users"])
async def list_people(
    db: DBSession,
    pagination: Pagination,
    viewer: OptionalUser = None,
    q: Optional[str] = Query(None, max_length=100, description="Name, username or mission"),
    skills: Optional[str] = Query(None, description="Comma-separated skill slugs"),
    interests: Optional[str] = Query(None, description="Comma-separated interest slugs"),
    looking_for: Optional[str] = None,
    availability: Optional[str] = None,
):
    """Browse public profiles - the 'find collaborators' directory."""
    people, total = await UserService(db).list_people(
        pagination=pagination,
        q=q,
        skill_slugs=_split(skills),
        interest_slugs=_split(interests),
        looking_for=looking_for,
        availability=availability,
    )
    return Page.build([UserProfile.model_validate(p) for p in people], total, pagination)


# -- PUBLIC PROFILE (must stay below the literal routes above) --
@router.get("/{username}", response_model=UserProfile)
async def get_user(username: str, db: DBSession, viewer: OptionalUser = None):
    service = UserService(db)
    user = await service.get_by_username(username)
    if user is None or not user.is_active:
        raise NotFoundError("User")
    if not await service.can_view_profile(user, viewer):
        raise ForbiddenError("This profile is private")
    return user


@router.get("/{username}/teams", response_model=List[TeamBrief])
async def get_user_teams(username: str, db: DBSession, viewer: OptionalUser = None):
    from app.services.team_service import TeamService

    service = UserService(db)
    user = await service.get_by_username(username)
    if user is None:
        raise NotFoundError("User")
    if not await service.can_view_profile(user, viewer):
        raise ForbiddenError("This profile is private")
    return await TeamService(db).get_user_teams(user.id)


@router.get("/{username}/showcases", response_model=List[ShowcaseOut])
async def get_user_showcases(username: str, db: DBSession, viewer: OptionalUser = None):
    from app.services.showcase_service import ShowcaseService

    user = await UserService(db).get_by_username(username)
    if user is None:
        raise NotFoundError("User")
    showcases = await ShowcaseService(db).list_for_user(user.id)
    is_self = viewer is not None and viewer.id == user.id
    return [s for s in showcases if s.is_published or is_self]


@router.get("/{username}/reputation", response_model=ReputationSummary, tags=["Reputation"])
async def get_user_reputation(username: str, db: DBSession, viewer: OptionalUser = None):
    service = UserService(db)
    user = await service.get_by_username(username)
    if user is None:
        raise NotFoundError("User")
    if not user.show_reputation and (viewer is None or viewer.id != user.id):
        raise ForbiddenError("This user keeps their reputation private")
    return await ReputationService(db).summary(user.id)


# -- HELPERS ----------------------------------------------------
def _split(value: Optional[str]) -> Optional[List[str]]:
    if not value:
        return None
    return [item.strip() for item in value.split(",") if item.strip()]


async def _refresh_matching_profile(db: DBSession, user) -> None:
    """Keep the profile vector and cached matches in step with profile edits."""
    if user is None:
        return
    await upsert_user_embedding(user, db)
    await MatchingService(db).refresh_cache_for_user(user)
