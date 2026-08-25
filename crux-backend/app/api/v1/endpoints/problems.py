"""CRUX API — Problem marketplace (Feature 3) and its discussions (Feature 6)."""
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Query

from app.core.dependencies import CurrentUser, DBSession, OptionalUser, Pagination
from app.core.exceptions import NotFoundError
from app.models.problem import ImpactCategory, ProblemDuration, ProblemStatus
from app.schemas.common import Page
from app.schemas.problem import (
    CommentOut, CreateCommentRequest, CreateDiscussionRequest, CreateProblemRequest,
    DiscussionDetail, DiscussionOut, MatchOut, ProblemBrief, ProblemDetail,
    TeamBrief, UpdateCommentRequest, UpdateDiscussionRequest, UpdateProblemRequest,
)
from app.services.discussion_service import DiscussionService
from app.services.problem_service import ProblemService

router = APIRouter(prefix="/problems", tags=["Problems"])


# -- MARKETPLACE ------------------------------------------------
@router.get("", response_model=Page[ProblemBrief])
async def list_problems(
    db: DBSession,
    pagination: Pagination,
    viewer: OptionalUser = None,
    q: Optional[str] = Query(None, max_length=200, description="Keyword search"),
    domain: Optional[str] = Query(None, description="Domain slug"),
    status: Optional[ProblemStatus] = None,
    impact: Optional[ImpactCategory] = None,
    duration: Optional[ProblemDuration] = None,
    skills: Optional[str] = Query(None, description="Comma-separated skill slugs"),
    is_remote: Optional[bool] = None,
    saved: bool = Query(False, description="Only problems you have saved"),
    mine: bool = Query(False, description="Only problems you posted"),
    sort: str = Query("recent", pattern="^(recent|popular|saved|oldest)$"),
):
    problems, total = await ProblemService(db).list_problems(
        pagination=pagination,
        q=q,
        domain_slug=domain,
        status=status,
        impact_category=impact,
        duration=duration,
        skill_slugs=[s.strip() for s in skills.split(",") if s.strip()] if skills else None,
        is_remote=is_remote,
        created_by=viewer.id if (mine and viewer) else None,
        saved_by=viewer.id if (saved and viewer) else None,
        sort=sort,
        viewer=viewer,
    )
    return Page.build([ProblemBrief.model_validate(p) for p in problems], total, pagination)


@router.post("", response_model=ProblemDetail, status_code=201)
async def create_problem(body: CreateProblemRequest, current_user: CurrentUser, db: DBSession):
    problem = await ProblemService(db).create_problem(body, current_user)
    return ProblemDetail.model_validate(problem)


@router.get("/domains", response_model=List[dict], tags=["Lookups"])
async def list_domains(db: DBSession):
    """Domains with live problem counts - powers the landing page and filters."""
    return await ProblemService(db).list_domains()


@router.get("/{identifier}", response_model=ProblemDetail)
async def get_problem(identifier: str, db: DBSession, viewer: OptionalUser = None):
    service = ProblemService(db)
    problem = await service.get_by_slug_or_id(identifier)
    if problem is None or not problem.is_published:
        raise NotFoundError("Problem")

    await service.increment_views(problem.id)
    problem.view_count += 1  # reflect this view in the response
    await service.attach_counts([problem], viewer=viewer)
    return ProblemDetail.model_validate(problem)


@router.patch("/{problem_id}", response_model=ProblemDetail)
async def update_problem(
    problem_id: UUID, body: UpdateProblemRequest, current_user: CurrentUser, db: DBSession
):
    problem = await ProblemService(db).update_problem(problem_id, body, current_user)
    return ProblemDetail.model_validate(problem)


@router.delete("/{problem_id}", status_code=204)
async def delete_problem(problem_id: UUID, current_user: CurrentUser, db: DBSession):
    """Unpublishes the problem - teams and discussion history are preserved."""
    await ProblemService(db).delete_problem(problem_id, current_user)


@router.post("/{problem_id}/save")
async def save_problem(problem_id: UUID, current_user: CurrentUser, db: DBSession):
    """Toggles the saved state. Returns `{"saved": true|false}`."""
    return await ProblemService(db).toggle_save(problem_id, current_user.id)


@router.get("/{problem_id}/teams", response_model=Page[TeamBrief])
async def get_problem_teams(problem_id: UUID, db: DBSession, pagination: Pagination):
    teams, total = await ProblemService(db).get_teams_for_problem(problem_id, pagination)
    return Page.build([TeamBrief.model_validate(t) for t in teams], total, pagination)


@router.get("/{problem_id}/matches", response_model=List[MatchOut], tags=["AI Matches"])
async def get_problem_matches(
    problem_id: UUID,
    current_user: CurrentUser,
    db: DBSession,
    top_k: int = Query(10, ge=1, le=50),
):
    """Problem -> People: who should be invited to work on this problem."""
    from app.services.matching_service import MatchingService

    problem = await ProblemService(db).get_by_id(problem_id)
    if problem is None:
        raise NotFoundError("Problem")
    return await MatchingService(db).get_user_matches_for_problem(problem, top_k)


# -- DISCUSSIONS (Feature 6) ------------------------------------
@router.get("/{identifier}/discussions", response_model=Page[DiscussionOut], tags=["Discussions"])
async def list_discussions(
    identifier: str,
    db: DBSession,
    pagination: Pagination,
    category: Optional[str] = Query(
        None, pattern="^(general|idea|feedback|resource|question)$"
    ),
):
    problem = await ProblemService(db).get_by_slug_or_id(identifier)
    if problem is None:
        raise NotFoundError("Problem")

    discussions, total = await DiscussionService(db).list_for_problem(
        problem.id, pagination, category
    )
    return Page.build(
        [DiscussionOut.model_validate(d) for d in discussions], total, pagination
    )


@router.post(
    "/{identifier}/discussions",
    response_model=DiscussionOut,
    status_code=201,
    tags=["Discussions"],
)
async def create_discussion(
    identifier: str,
    body: CreateDiscussionRequest,
    current_user: CurrentUser,
    db: DBSession,
):
    problem = await ProblemService(db).get_by_slug_or_id(identifier)
    if problem is None:
        raise NotFoundError("Problem")
    discussion = await DiscussionService(db).create(problem.id, body, current_user)
    return DiscussionOut.model_validate(discussion)


# -- A separate router keeps discussion-scoped paths flat --------
discussions_router = APIRouter(prefix="/discussions", tags=["Discussions"])


@discussions_router.get("/{discussion_id}", response_model=DiscussionDetail)
async def get_discussion(discussion_id: UUID, db: DBSession, viewer: OptionalUser = None):
    service = DiscussionService(db)
    discussion = await service.get(discussion_id)
    if discussion is None:
        raise NotFoundError("Discussion")

    await service.increment_views(discussion_id)
    discussion.view_count += 1
    await service.attach_comment_counts([discussion])

    # Attached transiently so DiscussionOut serializes the tree instead of
    # lazy-loading the flat `comments` relationship.
    discussion.comment_tree = await service.list_comments(discussion_id, viewer)
    return DiscussionDetail.model_validate(discussion)


@discussions_router.patch("/{discussion_id}", response_model=DiscussionOut)
async def update_discussion(
    discussion_id: UUID,
    body: UpdateDiscussionRequest,
    current_user: CurrentUser,
    db: DBSession,
):
    discussion = await DiscussionService(db).update(discussion_id, body, current_user)
    return DiscussionOut.model_validate(discussion)


@discussions_router.delete("/{discussion_id}", status_code=204)
async def delete_discussion(discussion_id: UUID, current_user: CurrentUser, db: DBSession):
    await DiscussionService(db).delete(discussion_id, current_user)


@discussions_router.get("/{discussion_id}/comments", response_model=List[CommentOut])
async def list_comments(discussion_id: UUID, db: DBSession, viewer: OptionalUser = None):
    comments = await DiscussionService(db).list_comments(discussion_id, viewer)
    return [CommentOut.model_validate(c) for c in comments]


@discussions_router.post(
    "/{discussion_id}/comments", response_model=CommentOut, status_code=201
)
async def add_comment(
    discussion_id: UUID,
    body: CreateCommentRequest,
    current_user: CurrentUser,
    db: DBSession,
):
    comment = await DiscussionService(db).add_comment(discussion_id, body, current_user)
    return CommentOut.model_validate(comment)


# -- COMMENT-SCOPED ACTIONS -------------------------------------
comments_router = APIRouter(prefix="/comments", tags=["Discussions"])


@comments_router.patch("/{comment_id}", response_model=CommentOut)
async def update_comment(
    comment_id: UUID,
    body: UpdateCommentRequest,
    current_user: CurrentUser,
    db: DBSession,
):
    comment = await DiscussionService(db).update_comment(comment_id, body, current_user)
    return CommentOut.model_validate(comment)


@comments_router.delete("/{comment_id}", status_code=204)
async def delete_comment(comment_id: UUID, current_user: CurrentUser, db: DBSession):
    await DiscussionService(db).delete_comment(comment_id, current_user)


@comments_router.post("/{comment_id}/upvote")
async def toggle_upvote(comment_id: UUID, current_user: CurrentUser, db: DBSession):
    """Toggles the upvote. Returns `{"upvoted": bool, "upvotes": int}`."""
    return await DiscussionService(db).toggle_upvote(comment_id, current_user)
