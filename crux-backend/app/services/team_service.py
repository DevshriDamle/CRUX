"""
CRUX — Team Service (Features 4 & 5).

Team formation (join requests, invites, roles) plus the workspace: task board,
milestones, notes, files and chat.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import List, Optional, Sequence
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.models.problem import (
    ChatChannel, ChatMessage, InviteStatus, JoinRequest, JoinRequestStatus,
    Milestone, Note, Problem, Task, TaskAssignee, TaskStatus, Team, TeamInvite,
    TeamMember, TeamMemberRole,
)
from app.models.user import User
from app.schemas.problem import (
    CreateChannelRequest, CreateInviteRequest, CreateMilestoneRequest, CreateNoteRequest,
    CreateTaskRequest, CreateTeamRequest, ReviewJoinRequest, SendMessageRequest,
    UpdateNoteRequest, UpdateTaskRequest, UpdateTeamRequest,
)
from app.utils.slugify import slugify

logger = logging.getLogger(__name__)

DEFAULT_CHANNELS = (
    ("general", "Team announcements and general discussion", True),
    ("resources", "Papers, datasets, and references", False),
)


def team_options():
    """
    Eager-loads everything TeamOut touches, including the nested ProblemBrief.
    Anything left lazy here would try to load during response serialization,
    which under asyncio raises MissingGreenlet.
    """
    from app.models.problem import ProblemSkill

    return (
        selectinload(Team.members).selectinload(TeamMember.user),
        selectinload(Team.problem).selectinload(Problem.domain),
        selectinload(Team.problem).selectinload(Problem.author),
        selectinload(Team.problem)
        .selectinload(Problem.problem_skills)
        .selectinload(ProblemSkill.skill),
    )


class TeamService:
    def __init__(self, db: AsyncSession):
        self.db = db

    # -- LOOKUP -------------------------------------------------
    async def get_team(self, team_id: UUID) -> Optional[Team]:
        result = await self.db.execute(
            select(Team).where(Team.id == team_id).options(*team_options())
        )
        return result.scalar_one_or_none()

    async def get_by_slug(self, slug: str) -> Optional[Team]:
        result = await self.db.execute(
            select(Team).where(Team.slug == slug).options(*team_options())
        )
        return result.scalar_one_or_none()

    async def resolve(self, identifier: str) -> Team:
        """Accept a UUID or a slug - the frontend routes on slugs."""
        team: Optional[Team]
        try:
            team = await self.get_team(UUID(str(identifier)))
        except (ValueError, AttributeError):
            team = await self.get_by_slug(str(identifier))
        if team is None:
            raise NotFoundError("Team")
        return team

    # -- STATS --------------------------------------------------
    async def attach_stats(self, teams: Sequence[Team], viewer_id: Optional[UUID] = None) -> None:
        """Attach task/progress counters and the viewer's role, in bulk."""
        teams = list(teams)
        if not teams:
            return
        ids = [t.id for t in teams]

        task_rows = (
            await self.db.execute(
                select(
                    Task.team_id,
                    func.count(Task.id),
                    func.count(Task.id).filter(Task.status == TaskStatus.done),
                )
                .where(Task.team_id.in_(ids))
                .group_by(Task.team_id)
            )
        ).all()
        task_counts = {tid: (int(total), int(done)) for tid, total, done in task_rows}

        request_rows = (
            await self.db.execute(
                select(JoinRequest.team_id, func.count(JoinRequest.id))
                .where(
                    JoinRequest.team_id.in_(ids),
                    JoinRequest.status == JoinRequestStatus.pending,
                )
                .group_by(JoinRequest.team_id)
            )
        ).all()
        request_counts = {tid: int(count) for tid, count in request_rows}

        my_roles: dict = {}
        if viewer_id is not None:
            rows = (
                await self.db.execute(
                    select(TeamMember.team_id, TeamMember.role).where(
                        TeamMember.team_id.in_(ids), TeamMember.user_id == viewer_id
                    )
                )
            ).all()
            my_roles = dict(rows)

        for team in teams:
            total, done = task_counts.get(team.id, (0, 0))
            team.total_tasks = total
            team.done_tasks = done
            team.progress_pct = round(done / total * 100) if total else 0
            team.open_requests = request_counts.get(team.id, 0)
            team.member_count = len(team.members or [])
            team.my_role = my_roles.get(team.id)

    # -- TEAM CRUD ----------------------------------------------
    async def create_team(self, data: CreateTeamRequest, creator: User) -> Team:
        problem = (
            await self.db.execute(select(Problem).where(Problem.id == data.problem_id))
        ).scalar_one_or_none()
        if problem is None or not problem.is_published:
            raise NotFoundError("Problem")

        already_leading = (
            await self.db.execute(
                select(Team.id)
                .join(TeamMember, TeamMember.team_id == Team.id)
                .where(
                    Team.problem_id == data.problem_id,
                    TeamMember.user_id == creator.id,
                    TeamMember.role == TeamMemberRole.leader,
                    Team.is_active.is_(True),
                )
            )
        ).scalar_one_or_none()
        if already_leading is not None:
            raise ConflictError("You already lead a team on this problem")

        team = Team(
            problem_id=data.problem_id,
            name=data.name,
            slug=await self._unique_slug(slugify(data.name)),
            mission=data.mission,
            max_size=data.max_size,
        )
        self.db.add(team)
        await self.db.flush()

        self.db.add(
            TeamMember(team_id=team.id, user_id=creator.id, role=TeamMemberRole.leader)
        )
        for name, description, is_default in DEFAULT_CHANNELS:
            self.db.add(
                ChatChannel(
                    team_id=team.id, name=name, description=description,
                    is_default=is_default, created_by=creator.id,
                )
            )

        # A team forming moves the problem out of "open".
        if problem.status.value == "open":
            problem.status = "forming"

        from app.services.reputation_service import ReputationService

        await ReputationService(self.db).award(
            creator.id, "team_created",
            description=f"Created team: {team.name}",
            context_id=team.id, context_type="team",
        )
        await self.db.flush()

        created = await self.get_team(team.id)
        await self.attach_stats([created], viewer_id=creator.id)
        return created

    async def update_team(self, team_id: UUID, data: UpdateTeamRequest, actor: User) -> Team:
        team = await self._require_team(team_id)
        await self._require_leader(team_id, actor.id)

        payload = data.model_dump(exclude_unset=True)
        if "max_size" in payload:
            current = await self._member_count(team_id)
            if payload["max_size"] < current:
                raise BadRequestError(
                    f"Max size cannot be below the current member count ({current})"
                )

        for field, value in payload.items():
            setattr(team, field, value)
        await self.db.flush()

        refreshed = await self.get_team(team_id)
        await self.attach_stats([refreshed], viewer_id=actor.id)
        return refreshed

    async def get_user_teams(self, user_id: UUID) -> List[Team]:
        result = await self.db.execute(
            select(Team)
            .join(TeamMember, TeamMember.team_id == Team.id)
            .where(TeamMember.user_id == user_id, Team.is_active.is_(True))
            .options(*team_options())
            .order_by(Team.updated_at.desc())
        )
        teams = list(result.scalars().unique().all())
        await self.attach_stats(teams, viewer_id=user_id)
        return teams

    async def archive_team(self, team_id: UUID, actor: User) -> None:
        await self._require_leader(team_id, actor.id)
        team = await self._require_team(team_id)
        team.is_active = False
        await self.db.flush()

    # -- JOIN REQUESTS ------------------------------------------
    async def request_to_join(
        self, team_id: UUID, user: User, message: Optional[str]
    ) -> JoinRequest:
        team = await self._require_team(team_id)

        if not team.is_recruiting:
            raise BadRequestError("This team is not currently recruiting")

        is_member = (
            await self.db.execute(
                select(TeamMember.id).where(
                    TeamMember.team_id == team_id, TeamMember.user_id == user.id
                )
            )
        ).scalar_one_or_none()
        if is_member is not None:
            raise ConflictError("You are already a member of this team")

        existing = (
            await self.db.execute(
                select(JoinRequest).where(
                    JoinRequest.team_id == team_id, JoinRequest.user_id == user.id
                )
            )
        ).scalar_one_or_none()

        if existing is not None:
            if existing.status == JoinRequestStatus.pending:
                raise ConflictError("You already have a pending request for this team")
            # Re-open a withdrawn/rejected request instead of violating the unique key.
            existing.status = JoinRequestStatus.pending
            existing.message = message
            existing.reviewed_by = None
            existing.reviewed_at = None
            request = existing
        else:
            request = JoinRequest(team_id=team_id, user_id=user.id, message=message)
            self.db.add(request)

        if await self._member_count(team_id) >= team.max_size:
            raise BadRequestError("This team is already full")

        await self.db.flush()

        from app.services.notification_service import JOIN_REQUEST, NotificationService

        notifier = NotificationService(self.db)
        for leader in await self._get_leaders(team_id):
            await notifier.send(
                user_id=leader.id,
                notif_type=JOIN_REQUEST,
                title=f"{user.full_name} wants to join {team.name}",
                body=message or "",
                action_url=f"/dashboard/teams/{team.slug}",
            )
        return request

    async def withdraw_join_request(self, request_id: UUID, actor: User) -> None:
        request = (
            await self.db.execute(select(JoinRequest).where(JoinRequest.id == request_id))
        ).scalar_one_or_none()
        if request is None:
            raise NotFoundError("Join request")
        if request.user_id != actor.id:
            raise ForbiddenError("You can only withdraw your own requests")
        request.status = JoinRequestStatus.withdrawn
        await self.db.flush()

    async def review_join_request(
        self, request_id: UUID, data: ReviewJoinRequest, actor: User
    ) -> JoinRequest:
        request = (
            await self.db.execute(
                select(JoinRequest)
                .where(JoinRequest.id == request_id)
                .options(selectinload(JoinRequest.user))
            )
        ).scalar_one_or_none()
        if request is None:
            raise NotFoundError("Join request")
        if request.status != JoinRequestStatus.pending:
            raise ConflictError(f"This request was already {request.status.value}")

        await self._require_leader(request.team_id, actor.id)
        team = await self._require_team(request.team_id)

        request.status = data.status
        request.reviewed_by = actor.id
        request.reviewed_at = datetime.now(timezone.utc)

        from app.services.notification_service import (
            JOIN_ACCEPTED, JOIN_REJECTED, NotificationService,
        )

        notifier = NotificationService(self.db)

        if data.status == JoinRequestStatus.accepted:
            if await self._member_count(request.team_id) >= team.max_size:
                raise BadRequestError("This team is full - remove a member or raise the cap first")

            self.db.add(TeamMember(team_id=request.team_id, user_id=request.user_id))
            await self.db.flush()

            from app.services.reputation_service import ReputationService

            await ReputationService(self.db).award(
                request.user_id, "team_joined",
                description=f"Joined team: {team.name}",
                context_id=team.id, context_type="team", once_per_context=True,
            )
            await notifier.send(
                user_id=request.user_id,
                notif_type=JOIN_ACCEPTED,
                title=f"You've been accepted into {team.name}",
                action_url=f"/dashboard/teams/{team.slug}",
            )
        else:
            await notifier.send(
                user_id=request.user_id,
                notif_type=JOIN_REJECTED,
                title=f"Your request to join {team.name} was not accepted",
                action_url="/dashboard/problems",
            )

        await self.db.flush()
        return request

    async def list_join_requests(self, team_id: UUID, actor: User) -> List[JoinRequest]:
        await self._require_leader(team_id, actor.id)
        result = await self.db.execute(
            select(JoinRequest)
            .where(
                JoinRequest.team_id == team_id,
                JoinRequest.status == JoinRequestStatus.pending,
            )
            .options(selectinload(JoinRequest.user))
            .order_by(JoinRequest.created_at.asc())
        )
        return list(result.scalars().all())

    async def my_join_requests(self, user_id: UUID) -> List[JoinRequest]:
        result = await self.db.execute(
            select(JoinRequest)
            .where(JoinRequest.user_id == user_id)
            .options(selectinload(JoinRequest.team).selectinload(Team.members))
            .order_by(JoinRequest.created_at.desc())
        )
        return list(result.scalars().unique().all())

    # -- INVITES ------------------------------------------------
    async def invite_member(
        self, team_id: UUID, data: CreateInviteRequest, actor: User
    ) -> TeamInvite:
        team = await self._require_team(team_id)
        await self._require_leader(team_id, actor.id)

        if data.user_id is not None:
            invitee = (
                await self.db.execute(select(User).where(User.id == data.user_id))
            ).scalar_one_or_none()
        else:
            invitee = (
                await self.db.execute(
                    select(User).where(func.lower(User.username) == data.username.lower())
                )
            ).scalar_one_or_none()

        if invitee is None or not invitee.is_active:
            raise NotFoundError("User")
        if invitee.id == actor.id:
            raise BadRequestError("You are already on this team")

        is_member = (
            await self.db.execute(
                select(TeamMember.id).where(
                    TeamMember.team_id == team_id, TeamMember.user_id == invitee.id
                )
            )
        ).scalar_one_or_none()
        if is_member is not None:
            raise ConflictError(f"{invitee.full_name} is already on this team")

        if await self._member_count(team_id) >= team.max_size:
            raise BadRequestError("This team is full")

        existing = (
            await self.db.execute(
                select(TeamInvite).where(
                    TeamInvite.team_id == team_id, TeamInvite.invitee_id == invitee.id
                )
            )
        ).scalar_one_or_none()

        if existing is not None:
            if existing.status == InviteStatus.pending:
                raise ConflictError("This person already has a pending invite")
            existing.status = InviteStatus.pending
            existing.role = data.role
            existing.message = data.message
            existing.invited_by = actor.id
            existing.responded_at = None
            invite = existing
        else:
            invite = TeamInvite(
                team_id=team_id,
                invitee_id=invitee.id,
                invited_by=actor.id,
                role=data.role,
                message=data.message,
            )
            self.db.add(invite)

        await self.db.flush()

        from app.services.notification_service import NotificationService, TEAM_INVITE

        await NotificationService(self.db).send(
            user_id=invitee.id,
            notif_type=TEAM_INVITE,
            title=f"{actor.full_name} invited you to join {team.name}",
            body=data.message or "",
            action_url="/dashboard/teams",
        )
        return invite

    async def respond_to_invite(self, invite_id: UUID, action: str, actor: User) -> TeamInvite:
        invite = (
            await self.db.execute(
                select(TeamInvite)
                .where(TeamInvite.id == invite_id)
                .options(selectinload(TeamInvite.team))
            )
        ).scalar_one_or_none()
        if invite is None:
            raise NotFoundError("Invite")
        if invite.invitee_id != actor.id:
            raise ForbiddenError("This invite is not addressed to you")
        if invite.status != InviteStatus.pending:
            raise ConflictError(f"This invite was already {invite.status.value}")

        invite.responded_at = datetime.now(timezone.utc)

        from app.services.notification_service import (
            INVITE_ACCEPTED, INVITE_DECLINED, NotificationService,
        )

        notifier = NotificationService(self.db)

        if action == "accept":
            team = await self._require_team(invite.team_id)
            if await self._member_count(team.id) >= team.max_size:
                raise BadRequestError("That team filled up before you accepted")

            invite.status = InviteStatus.accepted
            self.db.add(
                TeamMember(team_id=team.id, user_id=actor.id, role=invite.role)
            )
            await self.db.flush()

            from app.services.reputation_service import ReputationService

            reputation = ReputationService(self.db)
            await reputation.award(
                actor.id, "team_joined",
                description=f"Joined team: {team.name}",
                context_id=team.id, context_type="team", once_per_context=True,
            )
            if invite.role == TeamMemberRole.mentor:
                await reputation.award(
                    actor.id, "mentor_role",
                    description=f"Became a mentor for {team.name}",
                    context_id=team.id, context_type="team", once_per_context=True,
                )

            if invite.invited_by:
                await notifier.send(
                    user_id=invite.invited_by,
                    notif_type=INVITE_ACCEPTED,
                    title=f"{actor.full_name} joined {team.name}",
                    action_url=f"/dashboard/teams/{team.slug}",
                )
        else:
            invite.status = InviteStatus.declined
            if invite.invited_by:
                await notifier.send(
                    user_id=invite.invited_by,
                    notif_type=INVITE_DECLINED,
                    title=f"{actor.full_name} declined your team invite",
                )

        await self.db.flush()
        return invite

    async def my_invites(self, user_id: UUID) -> List[TeamInvite]:
        result = await self.db.execute(
            select(TeamInvite)
            .where(TeamInvite.invitee_id == user_id, TeamInvite.status == InviteStatus.pending)
            .options(
                selectinload(TeamInvite.team).selectinload(Team.members),
                selectinload(TeamInvite.inviter),
            )
            .order_by(TeamInvite.created_at.desc())
        )
        return list(result.scalars().unique().all())

    # -- MEMBERS ------------------------------------------------
    async def remove_member(self, team_id: UUID, target_user_id: UUID, actor: User) -> None:
        member = (
            await self.db.execute(
                select(TeamMember).where(
                    TeamMember.team_id == team_id, TeamMember.user_id == target_user_id
                )
            )
        ).scalar_one_or_none()
        if member is None:
            raise NotFoundError("Team member")

        leaving_voluntarily = target_user_id == actor.id
        if not leaving_voluntarily:
            await self._require_leader(team_id, actor.id)

        if member.role == TeamMemberRole.leader:
            other_leaders = (
                await self.db.execute(
                    select(func.count(TeamMember.id)).where(
                        TeamMember.team_id == team_id,
                        TeamMember.role == TeamMemberRole.leader,
                        TeamMember.user_id != target_user_id,
                    )
                )
            ).scalar_one()
            if other_leaders == 0:
                raise BadRequestError(
                    "Promote another member to leader before leaving - a team needs one."
                )

        await self.db.delete(member)
        await self.db.execute(
            delete(TaskAssignee).where(
                TaskAssignee.user_id == target_user_id,
                TaskAssignee.task_id.in_(select(Task.id).where(Task.team_id == team_id)),
            )
            .execution_options(synchronize_session=False)
        )
        await self.db.flush()

        if not leaving_voluntarily:
            team = await self._require_team(team_id)
            from app.services.notification_service import MEMBER_REMOVED, NotificationService

            await NotificationService(self.db).send(
                user_id=target_user_id,
                notif_type=MEMBER_REMOVED,
                title=f"You were removed from {team.name}",
            )

    async def update_member_role(
        self, team_id: UUID, target_user_id: UUID, role: TeamMemberRole, actor: User
    ) -> TeamMember:
        await self._require_leader(team_id, actor.id)
        member = (
            await self.db.execute(
                select(TeamMember)
                .where(TeamMember.team_id == team_id, TeamMember.user_id == target_user_id)
                .options(selectinload(TeamMember.user))
            )
        ).scalar_one_or_none()
        if member is None:
            raise NotFoundError("Team member")

        if member.role == TeamMemberRole.leader and role != TeamMemberRole.leader:
            other_leaders = (
                await self.db.execute(
                    select(func.count(TeamMember.id)).where(
                        TeamMember.team_id == team_id,
                        TeamMember.role == TeamMemberRole.leader,
                        TeamMember.user_id != target_user_id,
                    )
                )
            ).scalar_one()
            if other_leaders == 0:
                raise BadRequestError("A team must always have at least one leader")

        member.role = role
        await self.db.flush()

        if role == TeamMemberRole.mentor:
            from app.services.reputation_service import ReputationService

            await ReputationService(self.db).award(
                target_user_id, "mentor_role",
                description="Accepted a mentor role",
                context_id=team_id, context_type="team", once_per_context=True,
            )
        return member

    # -- TASK BOARD ---------------------------------------------
    async def create_task(self, team_id: UUID, data: CreateTaskRequest, creator: User) -> Task:
        await self._require_member(team_id, creator.id)
        await self._validate_assignees(team_id, data.assignee_ids)

        if data.milestone_id is not None:
            await self._require_milestone_in_team(data.milestone_id, team_id)

        next_order = (
            await self.db.execute(
                select(func.coalesce(func.max(Task.sort_order), 0)).where(
                    Task.team_id == team_id, Task.status == data.status
                )
            )
        ).scalar_one()

        task = Task(
            team_id=team_id,
            created_by=creator.id,
            title=data.title,
            description=data.description,
            status=data.status,
            priority=data.priority,
            due_date=data.due_date,
            milestone_id=data.milestone_id,
            sort_order=int(next_order) + 1,
        )
        self.db.add(task)
        await self.db.flush()

        for user_id in dict.fromkeys(data.assignee_ids):
            self.db.add(TaskAssignee(task_id=task.id, user_id=user_id))
        await self.db.flush()

        from app.services.notification_service import NotificationService, TASK_ASSIGNED

        notifier = NotificationService(self.db)
        team = await self._require_team(team_id)
        for user_id in dict.fromkeys(data.assignee_ids):
            if user_id != creator.id:
                await notifier.send(
                    user_id=user_id,
                    notif_type=TASK_ASSIGNED,
                    title=f"You were assigned: {task.title}",
                    body=f"In {team.name}",
                    action_url=f"/dashboard/teams/{team.slug}/board",
                )

        return await self._load_task(task.id)

    async def update_task(self, task_id: UUID, data: UpdateTaskRequest, actor: User) -> Task:
        task = (
            await self.db.execute(
                select(Task).where(Task.id == task_id).options(selectinload(Task.assignees))
            )
        ).scalar_one_or_none()
        if task is None:
            raise NotFoundError("Task")
        await self._require_member(task.team_id, actor.id)

        payload = data.model_dump(exclude_unset=True, exclude={"assignee_ids"})
        if "milestone_id" in payload and payload["milestone_id"] is not None:
            await self._require_milestone_in_team(payload["milestone_id"], task.team_id)

        previous_status = task.status
        for field, value in payload.items():
            setattr(task, field, value)

        if data.assignee_ids is not None:
            await self._validate_assignees(task.team_id, data.assignee_ids)
            previous = {a.user_id for a in (task.assignees or [])}
            await self.db.execute(delete(TaskAssignee).where(TaskAssignee.task_id == task_id)
            .execution_options(synchronize_session=False))
            for user_id in dict.fromkeys(data.assignee_ids):
                self.db.add(TaskAssignee(task_id=task_id, user_id=user_id))

            newly_assigned = set(data.assignee_ids) - previous - {actor.id}
            if newly_assigned:
                from app.services.notification_service import NotificationService, TASK_ASSIGNED

                notifier = NotificationService(self.db)
                team = await self._require_team(task.team_id)
                for user_id in newly_assigned:
                    await notifier.send(
                        user_id=user_id,
                        notif_type=TASK_ASSIGNED,
                        title=f"You were assigned: {task.title}",
                        body=f"In {team.name}",
                        action_url=f"/dashboard/teams/{team.slug}/board",
                    )

        if task.status == TaskStatus.done and previous_status != TaskStatus.done:
            task.completed_at = datetime.now(timezone.utc)
            task.progress_pct = 100
            from app.services.reputation_service import ReputationService

            await ReputationService(self.db).award(
                actor.id, "task_completed",
                description=f"Completed task: {task.title}",
                context_id=task.id, context_type="task", once_per_context=True,
            )
        elif task.status != TaskStatus.done and previous_status == TaskStatus.done:
            task.completed_at = None

        await self.db.flush()
        return await self._load_task(task_id)

    async def get_board(self, team_id: UUID, actor: User) -> dict:
        await self._require_member(team_id, actor.id)
        result = await self.db.execute(
            select(Task)
            .where(Task.team_id == team_id)
            .options(
                selectinload(Task.assignees).selectinload(TaskAssignee.user),
                selectinload(Task.creator),
            )
            .order_by(Task.sort_order, Task.created_at)
        )
        board: dict = {status.value: [] for status in TaskStatus}
        for task in result.scalars().unique().all():
            board[task.status.value].append(task)
        return board

    async def delete_task(self, task_id: UUID, actor: User) -> None:
        task = (
            await self.db.execute(select(Task).where(Task.id == task_id))
        ).scalar_one_or_none()
        if task is None:
            raise NotFoundError("Task")
        await self._require_member(task.team_id, actor.id)
        await self.db.delete(task)
        await self.db.flush()

    async def _load_task(self, task_id: UUID) -> Task:
        result = await self.db.execute(
            select(Task)
            .where(Task.id == task_id)
            .options(
                selectinload(Task.assignees).selectinload(TaskAssignee.user),
                selectinload(Task.creator),
            )
        )
        return result.scalar_one()

    async def _validate_assignees(self, team_id: UUID, assignee_ids: Sequence[UUID]) -> None:
        if not assignee_ids:
            return
        members = set(
            (
                await self.db.execute(
                    select(TeamMember.user_id).where(TeamMember.team_id == team_id)
                )
            ).scalars().all()
        )
        outsiders = set(assignee_ids) - members
        if outsiders:
            raise BadRequestError("Tasks can only be assigned to members of this team")

    # -- MILESTONES ---------------------------------------------
    async def create_milestone(
        self, team_id: UUID, data: CreateMilestoneRequest, actor: User
    ) -> Milestone:
        await self._require_member(team_id, actor.id)
        next_order = (
            await self.db.execute(
                select(func.coalesce(func.max(Milestone.sort_order), 0)).where(
                    Milestone.team_id == team_id
                )
            )
        ).scalar_one()

        milestone = Milestone(
            team_id=team_id,
            created_by=actor.id,
            sort_order=int(next_order) + 1,
            **data.model_dump(),
        )
        self.db.add(milestone)
        await self.db.flush()
        return milestone

    async def list_milestones(self, team_id: UUID, actor: User) -> List[Milestone]:
        await self._require_member(team_id, actor.id)
        result = await self.db.execute(
            select(Milestone)
            .where(Milestone.team_id == team_id)
            .order_by(Milestone.sort_order, Milestone.created_at)
        )
        return list(result.scalars().all())

    async def toggle_milestone(self, milestone_id: UUID, actor: User) -> Milestone:
        milestone = (
            await self.db.execute(select(Milestone).where(Milestone.id == milestone_id))
        ).scalar_one_or_none()
        if milestone is None:
            raise NotFoundError("Milestone")
        await self._require_member(milestone.team_id, actor.id)

        milestone.is_complete = not milestone.is_complete
        milestone.completed_at = datetime.now(timezone.utc) if milestone.is_complete else None

        if milestone.is_complete:
            from app.services.reputation_service import ReputationService

            await ReputationService(self.db).award(
                actor.id, "milestone_completed",
                description=f"Completed milestone: {milestone.title}",
                context_id=milestone.id, context_type="milestone", once_per_context=True,
            )
        await self.db.flush()
        return milestone

    async def delete_milestone(self, milestone_id: UUID, actor: User) -> None:
        milestone = (
            await self.db.execute(select(Milestone).where(Milestone.id == milestone_id))
        ).scalar_one_or_none()
        if milestone is None:
            raise NotFoundError("Milestone")
        await self._require_leader(milestone.team_id, actor.id)
        await self.db.delete(milestone)
        await self.db.flush()

    async def _require_milestone_in_team(self, milestone_id: UUID, team_id: UUID) -> None:
        found = (
            await self.db.execute(
                select(Milestone.id).where(
                    Milestone.id == milestone_id, Milestone.team_id == team_id
                )
            )
        ).scalar_one_or_none()
        if found is None:
            raise BadRequestError("That milestone belongs to a different team")

    # -- NOTES --------------------------------------------------
    async def create_note(self, team_id: UUID, data: CreateNoteRequest, actor: User) -> Note:
        await self._require_member(team_id, actor.id)
        note = Note(team_id=team_id, created_by=actor.id, **data.model_dump())
        self.db.add(note)
        await self.db.flush()
        return await self._load_note(note.id)

    async def list_notes(self, team_id: UUID, actor: User) -> List[Note]:
        await self._require_member(team_id, actor.id)
        result = await self.db.execute(
            select(Note)
            .where(Note.team_id == team_id)
            .options(selectinload(Note.author))
            .order_by(Note.is_pinned.desc(), Note.updated_at.desc())
        )
        return list(result.scalars().all())

    async def update_note(self, note_id: UUID, data: UpdateNoteRequest, actor: User) -> Note:
        note = (
            await self.db.execute(select(Note).where(Note.id == note_id))
        ).scalar_one_or_none()
        if note is None:
            raise NotFoundError("Note")
        await self._require_member(note.team_id, actor.id)

        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(note, field, value)
        await self.db.flush()
        return await self._load_note(note_id)

    async def delete_note(self, note_id: UUID, actor: User) -> None:
        note = (
            await self.db.execute(select(Note).where(Note.id == note_id))
        ).scalar_one_or_none()
        if note is None:
            raise NotFoundError("Note")
        await self._require_member(note.team_id, actor.id)
        await self.db.delete(note)
        await self.db.flush()

    async def _load_note(self, note_id: UUID) -> Note:
        result = await self.db.execute(
            select(Note).where(Note.id == note_id).options(selectinload(Note.author))
        )
        return result.scalar_one()

    # -- CHAT ---------------------------------------------------
    async def list_channels(self, team_id: UUID, actor: User) -> List[ChatChannel]:
        await self._require_member(team_id, actor.id)
        result = await self.db.execute(
            select(ChatChannel)
            .where(ChatChannel.team_id == team_id)
            .order_by(ChatChannel.is_default.desc(), ChatChannel.created_at)
        )
        return list(result.scalars().all())

    async def create_channel(
        self, team_id: UUID, data: CreateChannelRequest, actor: User
    ) -> ChatChannel:
        await self._require_member(team_id, actor.id)
        existing = (
            await self.db.execute(
                select(ChatChannel.id).where(
                    ChatChannel.team_id == team_id, ChatChannel.name == data.name
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            raise ConflictError(f"#{data.name} already exists")

        channel = ChatChannel(
            team_id=team_id,
            name=data.name,
            description=data.description,
            created_by=actor.id,
        )
        self.db.add(channel)
        await self.db.flush()
        return channel

    async def send_message(
        self, channel_id: UUID, data: SendMessageRequest, actor: User
    ) -> ChatMessage:
        channel = await self._require_channel(channel_id, actor)

        if data.reply_to_id is not None:
            parent = (
                await self.db.execute(
                    select(ChatMessage.id).where(
                        ChatMessage.id == data.reply_to_id,
                        ChatMessage.channel_id == channel_id,
                    )
                )
            ).scalar_one_or_none()
            if parent is None:
                raise BadRequestError("You can only reply to a message in this channel")

        message = ChatMessage(
            channel_id=channel_id,
            sender_id=actor.id,
            content=data.content.strip(),
            reply_to_id=data.reply_to_id,
        )
        self.db.add(message)
        await self.db.flush()

        await self._notify_mentions(channel, message, actor)

        result = await self.db.execute(
            select(ChatMessage)
            .where(ChatMessage.id == message.id)
            .options(selectinload(ChatMessage.sender))
        )
        return result.scalar_one()

    async def get_messages(self, channel_id: UUID, actor: User, pagination) -> List[ChatMessage]:
        await self._require_channel(channel_id, actor)
        result = await self.db.execute(
            select(ChatMessage)
            .where(ChatMessage.channel_id == channel_id, ChatMessage.is_deleted.is_(False))
            .options(selectinload(ChatMessage.sender))
            .order_by(ChatMessage.created_at.desc())
            .offset(pagination.offset)
            .limit(pagination.page_size)
        )
        # Newest-first for pagination, oldest-first for rendering.
        return list(reversed(result.scalars().all()))

    async def delete_message(self, message_id: UUID, actor: User) -> None:
        message = (
            await self.db.execute(
                select(ChatMessage)
                .where(ChatMessage.id == message_id)
                .options(selectinload(ChatMessage.channel))
            )
        ).scalar_one_or_none()
        if message is None:
            raise NotFoundError("Message")

        is_author = message.sender_id == actor.id
        if not is_author:
            await self._require_leader(message.channel.team_id, actor.id)

        message.is_deleted = True
        message.content = "[deleted]"
        await self.db.flush()

    async def _require_channel(self, channel_id: UUID, actor: User) -> ChatChannel:
        channel = (
            await self.db.execute(select(ChatChannel).where(ChatChannel.id == channel_id))
        ).scalar_one_or_none()
        if channel is None:
            raise NotFoundError("Channel")
        await self._require_member(channel.team_id, actor.id)
        return channel

    async def _notify_mentions(
        self, channel: ChatChannel, message: ChatMessage, actor: User
    ) -> None:
        """Notify any @username in the message who is on this team."""
        import re

        usernames = {m.lower() for m in re.findall(r"@([a-z0-9_]{3,30})", message.content.lower())}
        if not usernames:
            return

        rows = (
            await self.db.execute(
                select(User.id, User.username)
                .join(TeamMember, TeamMember.user_id == User.id)
                .where(
                    TeamMember.team_id == channel.team_id,
                    func.lower(User.username).in_(usernames),
                    User.id != actor.id,
                )
            )
        ).all()
        if not rows:
            return

        team = await self._require_team(channel.team_id)
        from app.services.notification_service import COMMENT_MENTION, NotificationService

        notifier = NotificationService(self.db)
        preview = message.content[:140]
        for user_id, _ in rows:
            await notifier.send(
                user_id=user_id,
                notif_type=COMMENT_MENTION,
                title=f"{actor.full_name} mentioned you in #{channel.name}",
                body=preview,
                action_url=f"/dashboard/teams/{team.slug}/chat",
            )

    # -- ACCESS HELPERS -----------------------------------------
    async def _require_team(self, team_id: UUID) -> Team:
        team = (
            await self.db.execute(
                select(Team).where(Team.id == team_id, Team.is_active.is_(True))
            )
        ).scalar_one_or_none()
        if team is None:
            raise NotFoundError("Team")
        return team

    async def _require_member(self, team_id: UUID, user_id: UUID) -> TeamMember:
        member = (
            await self.db.execute(
                select(TeamMember).where(
                    TeamMember.team_id == team_id, TeamMember.user_id == user_id
                )
            )
        ).scalar_one_or_none()
        if member is None:
            raise ForbiddenError("You are not a member of this team")
        return member

    async def _require_leader(self, team_id: UUID, user_id: UUID) -> TeamMember:
        member = (
            await self.db.execute(
                select(TeamMember).where(
                    TeamMember.team_id == team_id,
                    TeamMember.user_id == user_id,
                    TeamMember.role == TeamMemberRole.leader,
                )
            )
        ).scalar_one_or_none()
        if member is None:
            raise ForbiddenError("Only the team leader can perform this action")
        return member

    async def is_member(self, team_id: UUID, user_id: UUID) -> bool:
        result = await self.db.execute(
            select(TeamMember.id).where(
                TeamMember.team_id == team_id, TeamMember.user_id == user_id
            )
        )
        return result.scalar_one_or_none() is not None

    async def _get_leaders(self, team_id: UUID) -> List[User]:
        result = await self.db.execute(
            select(User)
            .join(TeamMember, TeamMember.user_id == User.id)
            .where(TeamMember.team_id == team_id, TeamMember.role == TeamMemberRole.leader)
        )
        return list(result.scalars().all())

    async def _member_count(self, team_id: UUID) -> int:
        result = await self.db.execute(
            select(func.count(TeamMember.id)).where(TeamMember.team_id == team_id)
        )
        return int(result.scalar_one())

    async def _unique_slug(self, base: str) -> str:
        base = (base or "team")[:60].strip("-") or "team"
        slug, counter = base, 1
        while True:
            exists = await self.db.execute(select(Team.id).where(Team.slug == slug))
            if exists.scalar_one_or_none() is None:
                return slug
            slug = f"{base}-{counter}"
            counter += 1
