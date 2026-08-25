"""CRUX API — Team formation (Feature 4) and the team workspace (Feature 5)."""
from typing import List
from uuid import UUID

from fastapi import APIRouter, Query, UploadFile

from app.core.dependencies import CurrentUser, DBSession, Pagination
from app.core.exceptions import NotFoundError
from app.models.problem import TeamMemberRole
from app.schemas.common import Message
from app.schemas.problem import (
    BoardOut, ChannelOut, CreateChannelRequest, CreateInviteRequest,
    CreateMilestoneRequest, CreateNoteRequest, CreateTaskRequest, CreateTeamRequest,
    FileOut, InviteOut, JoinRequestCreate, JoinRequestOut, MessageOut, MilestoneOut,
    NoteOut, RespondInviteRequest, ReviewJoinRequest, SendMessageRequest, TaskOut,
    TeamMemberOut, TeamOut, UpdateMemberRoleRequest, UpdateNoteRequest,
    UpdateTaskRequest, UpdateTeamRequest,
)
from app.schemas.user import CreateReviewRequest, ReviewOut, UserBrief
from app.services.team_service import TeamService

router = APIRouter(prefix="/teams", tags=["Teams"])


# -- TEAM CRUD --------------------------------------------------
@router.post("", response_model=TeamOut, status_code=201)
async def create_team(body: CreateTeamRequest, current_user: CurrentUser, db: DBSession):
    return TeamOut.model_validate(await TeamService(db).create_team(body, current_user))


@router.get("/me", response_model=List[TeamOut])
async def my_teams(current_user: CurrentUser, db: DBSession):
    teams = await TeamService(db).get_user_teams(current_user.id)
    return [TeamOut.model_validate(t) for t in teams]


@router.get("/invites", response_model=List[InviteOut])
async def my_invites(current_user: CurrentUser, db: DBSession):
    """Team invitations waiting on the current user."""
    invites = await TeamService(db).my_invites(current_user.id)
    return [InviteOut.model_validate(i) for i in invites]


@router.get("/requests/mine", response_model=List[JoinRequestOut])
async def my_join_requests(current_user: CurrentUser, db: DBSession):
    requests = await TeamService(db).my_join_requests(current_user.id)
    return [JoinRequestOut.model_validate(r) for r in requests]


@router.patch("/invites/{invite_id}", response_model=InviteOut)
async def respond_to_invite(
    invite_id: UUID, body: RespondInviteRequest, current_user: CurrentUser, db: DBSession
):
    invite = await TeamService(db).respond_to_invite(invite_id, body.action, current_user)
    return InviteOut.model_validate(invite)


@router.patch("/requests/{request_id}", response_model=JoinRequestOut)
async def review_request(
    request_id: UUID, body: ReviewJoinRequest, current_user: CurrentUser, db: DBSession
):
    request = await TeamService(db).review_join_request(request_id, body, current_user)
    return JoinRequestOut.model_validate(request)


@router.delete("/requests/{request_id}", status_code=204)
async def withdraw_request(request_id: UUID, current_user: CurrentUser, db: DBSession):
    await TeamService(db).withdraw_join_request(request_id, current_user)


# -- TASK / NOTE / CHANNEL SCOPED (declared before /{identifier}) --
@router.patch("/tasks/{task_id}", response_model=TaskOut)
async def update_task(
    task_id: UUID, body: UpdateTaskRequest, current_user: CurrentUser, db: DBSession
):
    return TaskOut.model_validate(await TeamService(db).update_task(task_id, body, current_user))


@router.delete("/tasks/{task_id}", status_code=204)
async def delete_task(task_id: UUID, current_user: CurrentUser, db: DBSession):
    await TeamService(db).delete_task(task_id, current_user)


@router.patch("/notes/{note_id}", response_model=NoteOut)
async def update_note(
    note_id: UUID, body: UpdateNoteRequest, current_user: CurrentUser, db: DBSession
):
    return NoteOut.model_validate(await TeamService(db).update_note(note_id, body, current_user))


@router.delete("/notes/{note_id}", status_code=204)
async def delete_note(note_id: UUID, current_user: CurrentUser, db: DBSession):
    await TeamService(db).delete_note(note_id, current_user)


@router.post("/milestones/{milestone_id}/toggle", response_model=MilestoneOut)
async def toggle_milestone(milestone_id: UUID, current_user: CurrentUser, db: DBSession):
    return MilestoneOut.model_validate(
        await TeamService(db).toggle_milestone(milestone_id, current_user)
    )


@router.delete("/milestones/{milestone_id}", status_code=204)
async def delete_milestone(milestone_id: UUID, current_user: CurrentUser, db: DBSession):
    await TeamService(db).delete_milestone(milestone_id, current_user)


@router.get("/channels/{channel_id}/messages", response_model=List[MessageOut])
async def get_messages(
    channel_id: UUID, current_user: CurrentUser, db: DBSession, pagination: Pagination
):
    messages = await TeamService(db).get_messages(channel_id, current_user, pagination)
    return [MessageOut.model_validate(m) for m in messages]


@router.post("/channels/{channel_id}/messages", response_model=MessageOut, status_code=201)
async def send_message(
    channel_id: UUID, body: SendMessageRequest, current_user: CurrentUser, db: DBSession
):
    message = await TeamService(db).send_message(channel_id, body, current_user)
    return MessageOut.model_validate(message)


@router.delete("/messages/{message_id}", status_code=204)
async def delete_message(message_id: UUID, current_user: CurrentUser, db: DBSession):
    await TeamService(db).delete_message(message_id, current_user)


# -- TEAM-SCOPED (identifier = slug or UUID) --------------------
@router.get("/{identifier}", response_model=TeamOut)
async def get_team(identifier: str, current_user: CurrentUser, db: DBSession):
    service = TeamService(db)
    team = await service.resolve(identifier)
    await service.attach_stats([team], viewer_id=current_user.id)
    return TeamOut.model_validate(team)


@router.patch("/{identifier}", response_model=TeamOut)
async def update_team(
    identifier: str, body: UpdateTeamRequest, current_user: CurrentUser, db: DBSession
):
    service = TeamService(db)
    team = await service.resolve(identifier)
    return TeamOut.model_validate(await service.update_team(team.id, body, current_user))


@router.delete("/{identifier}", status_code=204)
async def archive_team(identifier: str, current_user: CurrentUser, db: DBSession):
    service = TeamService(db)
    team = await service.resolve(identifier)
    await service.archive_team(team.id, current_user)


# -- MEMBERSHIP -------------------------------------------------
@router.post("/{identifier}/join", response_model=JoinRequestOut, status_code=201)
async def request_join(
    identifier: str, body: JoinRequestCreate, current_user: CurrentUser, db: DBSession
):
    service = TeamService(db)
    team = await service.resolve(identifier)
    request = await service.request_to_join(team.id, current_user, body.message)
    return JoinRequestOut(
        id=request.id,
        user=UserBrief.model_validate(current_user),
        message=request.message,
        status=request.status,
        created_at=request.created_at,
    )


@router.get("/{identifier}/requests", response_model=List[JoinRequestOut])
async def list_requests(identifier: str, current_user: CurrentUser, db: DBSession):
    service = TeamService(db)
    team = await service.resolve(identifier)
    requests = await service.list_join_requests(team.id, current_user)
    return [JoinRequestOut.model_validate(r) for r in requests]


@router.post("/{identifier}/invites", response_model=InviteOut, status_code=201)
async def invite_member(
    identifier: str, body: CreateInviteRequest, current_user: CurrentUser, db: DBSession
):
    """Invite someone to the team by username or id (leader only)."""
    service = TeamService(db)
    team = await service.resolve(identifier)
    invite = await service.invite_member(team.id, body, current_user)
    return InviteOut.model_validate(invite)


@router.delete("/{identifier}/members/{user_id}", status_code=204)
async def remove_member(
    identifier: str, user_id: UUID, current_user: CurrentUser, db: DBSession
):
    """Remove a member, or leave the team by passing your own id."""
    service = TeamService(db)
    team = await service.resolve(identifier)
    await service.remove_member(team.id, user_id, current_user)


@router.patch("/{identifier}/members/{user_id}", response_model=TeamMemberOut)
async def update_member_role(
    identifier: str,
    user_id: UUID,
    body: UpdateMemberRoleRequest,
    current_user: CurrentUser,
    db: DBSession,
):
    service = TeamService(db)
    team = await service.resolve(identifier)
    member = await service.update_member_role(team.id, user_id, body.role, current_user)
    return TeamMemberOut.model_validate(member)


# -- TASK BOARD -------------------------------------------------
@router.get("/{identifier}/board", response_model=BoardOut)
async def get_board(identifier: str, current_user: CurrentUser, db: DBSession):
    service = TeamService(db)
    team = await service.resolve(identifier)
    board = await service.get_board(team.id, current_user)
    return BoardOut(
        **{
            column: [TaskOut.model_validate(t) for t in tasks]
            for column, tasks in board.items()
        }
    )


@router.post("/{identifier}/tasks", response_model=TaskOut, status_code=201)
async def create_task(
    identifier: str, body: CreateTaskRequest, current_user: CurrentUser, db: DBSession
):
    service = TeamService(db)
    team = await service.resolve(identifier)
    return TaskOut.model_validate(await service.create_task(team.id, body, current_user))


# -- MILESTONES -------------------------------------------------
@router.get("/{identifier}/milestones", response_model=List[MilestoneOut])
async def list_milestones(identifier: str, current_user: CurrentUser, db: DBSession):
    service = TeamService(db)
    team = await service.resolve(identifier)
    milestones = await service.list_milestones(team.id, current_user)
    return [MilestoneOut.model_validate(m) for m in milestones]


@router.post("/{identifier}/milestones", response_model=MilestoneOut, status_code=201)
async def create_milestone(
    identifier: str, body: CreateMilestoneRequest, current_user: CurrentUser, db: DBSession
):
    service = TeamService(db)
    team = await service.resolve(identifier)
    return MilestoneOut.model_validate(
        await service.create_milestone(team.id, body, current_user)
    )


# -- NOTES ------------------------------------------------------
@router.get("/{identifier}/notes", response_model=List[NoteOut])
async def list_notes(identifier: str, current_user: CurrentUser, db: DBSession):
    service = TeamService(db)
    team = await service.resolve(identifier)
    notes = await service.list_notes(team.id, current_user)
    return [NoteOut.model_validate(n) for n in notes]


@router.post("/{identifier}/notes", response_model=NoteOut, status_code=201)
async def create_note(
    identifier: str, body: CreateNoteRequest, current_user: CurrentUser, db: DBSession
):
    service = TeamService(db)
    team = await service.resolve(identifier)
    return NoteOut.model_validate(await service.create_note(team.id, body, current_user))


# -- CHAT -------------------------------------------------------
@router.get("/{identifier}/channels", response_model=List[ChannelOut])
async def list_channels(identifier: str, current_user: CurrentUser, db: DBSession):
    service = TeamService(db)
    team = await service.resolve(identifier)
    channels = await service.list_channels(team.id, current_user)
    return [ChannelOut.model_validate(c) for c in channels]


@router.post("/{identifier}/channels", response_model=ChannelOut, status_code=201)
async def create_channel(
    identifier: str, body: CreateChannelRequest, current_user: CurrentUser, db: DBSession
):
    service = TeamService(db)
    team = await service.resolve(identifier)
    return ChannelOut.model_validate(await service.create_channel(team.id, body, current_user))


# -- FILES ------------------------------------------------------
@router.get("/{identifier}/files", response_model=List[FileOut])
async def list_team_files(identifier: str, current_user: CurrentUser, db: DBSession):
    from sqlalchemy import select
    from sqlalchemy.orm import selectinload

    from app.models.problem import File as FileModel
    from app.services.storage_service import StorageService

    service = TeamService(db)
    team = await service.resolve(identifier)
    await service._require_member(team.id, current_user.id)

    result = await db.execute(
        select(FileModel)
        .where(FileModel.team_id == team.id)
        .options(selectinload(FileModel.uploader))
        .order_by(FileModel.is_pinned.desc(), FileModel.created_at.desc())
    )
    storage = StorageService()
    return [
        FileOut(
            id=f.id,
            file_name=f.file_name,
            url=storage.public_url(f.storage_key),
            mime_type=f.mime_type,
            size_bytes=f.size_bytes,
            is_pinned=f.is_pinned,
            uploader=UserBrief.model_validate(f.uploader) if f.uploader else None,
            created_at=f.created_at,
        )
        for f in result.scalars().unique().all()
    ]


@router.post("/{identifier}/files", response_model=FileOut, status_code=201)
async def upload_team_file(
    identifier: str, file: UploadFile, current_user: CurrentUser, db: DBSession
):
    from app.models.problem import File as FileModel
    from app.services.storage_service import StorageService, sanitize_display_name

    service = TeamService(db)
    team = await service.resolve(identifier)
    await service._require_member(team.id, current_user.id)

    storage = StorageService()
    key, url, mime_type, size = await storage.upload_file(file, prefix=f"teams/{team.id}")

    record = FileModel(
        team_id=team.id,
        uploaded_by=current_user.id,
        file_name=sanitize_display_name(file.filename),
        storage_key=key,
        mime_type=mime_type,
        size_bytes=size,
    )
    db.add(record)
    await db.flush()

    return FileOut(
        id=record.id,
        file_name=record.file_name,
        url=url,
        mime_type=record.mime_type,
        size_bytes=record.size_bytes,
        is_pinned=False,
        uploader=UserBrief.model_validate(current_user),
        created_at=record.created_at,
    )


# -- PEER REVIEWS (Feature 8) -----------------------------------
@router.post("/{identifier}/reviews", response_model=ReviewOut, status_code=201, tags=["Reputation"])
async def review_teammate(
    identifier: str, body: CreateReviewRequest, current_user: CurrentUser, db: DBSession
):
    """Leave a peer review for a teammate. One review per teammate per team."""
    from app.services.reputation_service import ReputationService

    team = await TeamService(db).resolve(identifier)
    review = await ReputationService(db).create_review(
        team_id=team.id,
        reviewer_id=current_user.id,
        reviewee_id=body.reviewee_id,
        rating=body.rating,
        comment=body.comment,
    )
    return ReviewOut(
        id=review.id,
        rating=review.rating,
        comment=review.comment,
        reviewer=UserBrief.model_validate(current_user),
        created_at=review.created_at,
    )
