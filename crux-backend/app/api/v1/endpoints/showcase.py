"""CRUX API — Project Showcase (Feature 7)."""
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Query, UploadFile

from app.core.dependencies import CurrentUser, DBSession, OptionalUser, Pagination
from app.core.exceptions import ForbiddenError, NotFoundError
from app.schemas.common import Page
from app.schemas.problem import (
    CreateShowcaseRequest, ShowcaseImageOut, ShowcaseOut, UpdateShowcaseRequest,
)
from app.services.showcase_service import ShowcaseService
from app.services.team_service import TeamService

router = APIRouter(prefix="/showcases", tags=["Showcase"])


@router.get("", response_model=Page[ShowcaseOut])
async def list_showcases(
    db: DBSession,
    pagination: Pagination,
    q: Optional[str] = Query(None, max_length=200),
    domain: Optional[str] = Query(None, description="Domain slug"),
    sort: str = Query("recent", pattern="^(recent|popular)$"),
):
    """Published projects - the public proof that problems become solutions."""
    showcases, total = await ShowcaseService(db).list_published(
        pagination, q=q, domain_slug=domain, sort=sort
    )
    return Page.build([ShowcaseOut.model_validate(s) for s in showcases], total, pagination)


@router.get("/mine", response_model=List[ShowcaseOut])
async def my_showcases(current_user: CurrentUser, db: DBSession):
    showcases = await ShowcaseService(db).list_for_user(current_user.id)
    return [ShowcaseOut.model_validate(s) for s in showcases]


@router.get("/team/{identifier}", response_model=Optional[ShowcaseOut])
async def get_team_showcase(identifier: str, current_user: CurrentUser, db: DBSession):
    """The showcase for one team - drafts included, for members."""
    team = await TeamService(db).resolve(identifier)
    showcase = await ShowcaseService(db).get_for_team(team.id)
    if showcase is None:
        return None
    if not showcase.is_published and not await TeamService(db).is_member(team.id, current_user.id):
        raise ForbiddenError("This project has not been published yet")
    return ShowcaseOut.model_validate(showcase)


@router.post("/team/{identifier}", response_model=ShowcaseOut, status_code=201)
async def create_showcase(
    identifier: str, body: CreateShowcaseRequest, current_user: CurrentUser, db: DBSession
):
    team = await TeamService(db).resolve(identifier)
    showcase = await ShowcaseService(db).create(team.id, body, current_user)
    return ShowcaseOut.model_validate(showcase)


@router.get("/{showcase_id}", response_model=ShowcaseOut)
async def get_showcase(showcase_id: UUID, db: DBSession, viewer: OptionalUser = None):
    service = ShowcaseService(db)
    showcase = await service.get(showcase_id)
    if showcase is None:
        raise NotFoundError("Showcase")

    if not showcase.is_published:
        if viewer is None or not await TeamService(db).is_member(showcase.team_id, viewer.id):
            raise NotFoundError("Showcase")
    else:
        await service.increment_views(showcase_id)
        showcase.view_count += 1

    return ShowcaseOut.model_validate(showcase)


@router.patch("/{showcase_id}", response_model=ShowcaseOut)
async def update_showcase(
    showcase_id: UUID, body: UpdateShowcaseRequest, current_user: CurrentUser, db: DBSession
):
    showcase = await ShowcaseService(db).update(showcase_id, body, current_user)
    return ShowcaseOut.model_validate(showcase)


@router.delete("/{showcase_id}", status_code=204)
async def delete_showcase(showcase_id: UUID, current_user: CurrentUser, db: DBSession):
    await ShowcaseService(db).delete(showcase_id, current_user)


@router.post("/{showcase_id}/images", response_model=ShowcaseImageOut, status_code=201)
async def upload_showcase_image(
    showcase_id: UUID,
    file: UploadFile,
    current_user: CurrentUser,
    db: DBSession,
    caption: Optional[str] = Query(None, max_length=200),
):
    from app.core.config import settings
    from app.services.storage_service import StorageService

    service = ShowcaseService(db)
    showcase = await service.get(showcase_id)
    if showcase is None:
        raise NotFoundError("Showcase")

    key, url = await StorageService().upload_image(
        file, prefix=f"showcases/{showcase_id}", max_bytes=settings.max_upload_bytes
    )
    image = await service.add_image(showcase_id, url, key, caption, current_user)
    return ShowcaseImageOut.model_validate(image)


@router.delete("/images/{image_id}", status_code=204)
async def delete_showcase_image(image_id: UUID, current_user: CurrentUser, db: DBSession):
    await ShowcaseService(db).delete_image(image_id, current_user)
