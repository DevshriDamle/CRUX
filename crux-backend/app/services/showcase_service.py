"""
CRUX — Showcase Service (Feature 7).

A showcase is a team's published outcome: the artefact that closes the
Problem -> People -> Team -> Solution loop. One per team.
"""
from __future__ import annotations

import logging
from typing import List, Optional
from uuid import UUID

from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.models.problem import (
    Problem, ProblemSkill, ProblemStatus, Showcase, ShowcaseImage, Team, TeamMember,
)
from app.models.user import User
from app.schemas.problem import CreateShowcaseRequest, UpdateShowcaseRequest

logger = logging.getLogger(__name__)


def showcase_options():
    return (
        selectinload(Showcase.images),
        selectinload(Showcase.team).selectinload(Team.members).selectinload(TeamMember.user),
        selectinload(Showcase.problem).selectinload(Problem.domain),
        selectinload(Showcase.problem)
        .selectinload(Problem.problem_skills)
        .selectinload(ProblemSkill.skill),
        selectinload(Showcase.problem).selectinload(Problem.author),
    )


class ShowcaseService:
    def __init__(self, db: AsyncSession):
        self.db = db

    # -- READ ---------------------------------------------------
    async def list_published(
        self,
        pagination,
        q: Optional[str] = None,
        domain_slug: Optional[str] = None,
        sort: str = "recent",
    ) -> tuple[List[Showcase], int]:
        query = select(Showcase).where(Showcase.is_published.is_(True))

        if q:
            pattern = f"%{q.strip()}%"
            query = query.where(
                or_(Showcase.title.ilike(pattern), Showcase.description.ilike(pattern))
            )
        if domain_slug:
            from app.models.problem import Domain

            query = query.where(
                Showcase.problem_id.in_(
                    select(Problem.id)
                    .join(Domain, Domain.id == Problem.domain_id)
                    .where(Domain.slug == domain_slug)
                )
            )

        total = (
            await self.db.execute(
                select(func.count()).select_from(query.order_by(None).subquery())
            )
        ).scalar_one()

        order = (
            Showcase.view_count.desc() if sort == "popular" else Showcase.created_at.desc()
        )
        result = await self.db.execute(
            query.options(*showcase_options())
            .order_by(order, Showcase.id)
            .offset(pagination.offset)
            .limit(pagination.page_size)
        )
        showcases = list(result.scalars().unique().all())
        self._attach_member_counts(showcases)
        return showcases, int(total)

    async def get(self, showcase_id: UUID) -> Optional[Showcase]:
        result = await self.db.execute(
            select(Showcase).where(Showcase.id == showcase_id).options(*showcase_options())
        )
        showcase = result.scalar_one_or_none()
        if showcase is not None:
            self._attach_member_counts([showcase])
        return showcase

    async def get_for_team(self, team_id: UUID) -> Optional[Showcase]:
        result = await self.db.execute(
            select(Showcase).where(Showcase.team_id == team_id).options(*showcase_options())
        )
        showcase = result.scalar_one_or_none()
        if showcase is not None:
            self._attach_member_counts([showcase])
        return showcase

    async def list_for_user(self, user_id: UUID) -> List[Showcase]:
        """Every showcase from a team this user belongs to."""
        result = await self.db.execute(
            select(Showcase)
            .join(Team, Team.id == Showcase.team_id)
            .join(TeamMember, TeamMember.team_id == Team.id)
            .where(TeamMember.user_id == user_id)
            .options(*showcase_options())
            .order_by(Showcase.created_at.desc())
        )
        showcases = list(result.scalars().unique().all())
        self._attach_member_counts(showcases)
        return showcases

    @staticmethod
    def _attach_member_counts(showcases: List[Showcase]) -> None:
        for showcase in showcases:
            if showcase.team is not None:
                showcase.team.member_count = len(showcase.team.members or [])

    async def increment_views(self, showcase_id: UUID) -> None:
        await self.db.execute(
            update(Showcase)
            .where(Showcase.id == showcase_id)
            .values(view_count=Showcase.view_count + 1)
            .execution_options(synchronize_session=False)
        )

    # -- WRITE --------------------------------------------------
    async def create(
        self, team_id: UUID, data: CreateShowcaseRequest, actor: User
    ) -> Showcase:
        team = await self._require_leader(team_id, actor)

        existing = await self.get_for_team(team_id)
        if existing is not None:
            raise ConflictError("This team already has a showcase - edit it instead")

        showcase = Showcase(
            team_id=team_id,
            problem_id=team.problem_id,
            title=data.title,
            description=data.description,
            demo_url=data.demo_url,
            github_url=data.github_url,
            thumbnail_url=data.thumbnail_url,
            impact_metrics=data.impact_metrics,
            is_published=data.is_published,
        )
        self.db.add(showcase)
        await self.db.flush()

        if data.is_published:
            await self._on_publish(showcase, team, actor)

        return await self.get(showcase.id)

    async def update(
        self, showcase_id: UUID, data: UpdateShowcaseRequest, actor: User
    ) -> Showcase:
        showcase = await self.get(showcase_id)
        if showcase is None:
            raise NotFoundError("Showcase")
        team = await self._require_leader(showcase.team_id, actor)

        was_published = showcase.is_published
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(showcase, field, value)
        await self.db.flush()

        if showcase.is_published and not was_published:
            await self._on_publish(showcase, team, actor)

        return await self.get(showcase_id)

    async def delete(self, showcase_id: UUID, actor: User) -> None:
        showcase = await self.get(showcase_id)
        if showcase is None:
            raise NotFoundError("Showcase")
        if actor.role.value != "admin":
            await self._require_leader(showcase.team_id, actor)
        await self.db.delete(showcase)
        await self.db.flush()

    async def add_image(
        self, showcase_id: UUID, url: str, storage_key: Optional[str],
        caption: Optional[str], actor: User,
    ) -> ShowcaseImage:
        showcase = await self.get(showcase_id)
        if showcase is None:
            raise NotFoundError("Showcase")
        await self._require_member(showcase.team_id, actor)

        next_order = (
            await self.db.execute(
                select(func.coalesce(func.max(ShowcaseImage.sort_order), 0)).where(
                    ShowcaseImage.showcase_id == showcase_id
                )
            )
        ).scalar_one()

        image = ShowcaseImage(
            showcase_id=showcase_id,
            url=url,
            storage_key=storage_key,
            caption=caption,
            sort_order=int(next_order) + 1,
        )
        self.db.add(image)
        await self.db.flush()
        return image

    async def delete_image(self, image_id: UUID, actor: User) -> None:
        image = (
            await self.db.execute(select(ShowcaseImage).where(ShowcaseImage.id == image_id))
        ).scalar_one_or_none()
        if image is None:
            raise NotFoundError("Image")
        showcase = await self.get(image.showcase_id)
        if showcase is None:
            raise NotFoundError("Showcase")
        await self._require_member(showcase.team_id, actor)

        if image.storage_key:
            from app.services.storage_service import StorageService

            await StorageService().delete_file(image.storage_key)
        await self.db.delete(image)
        await self.db.flush()

    # -- PUBLISH SIDE EFFECTS -----------------------------------
    async def _on_publish(self, showcase: Showcase, team: Team, actor: User) -> None:
        """Publishing closes the loop: problem completed, reputation for everyone."""
        problem = (
            await self.db.execute(select(Problem).where(Problem.id == showcase.problem_id))
        ).scalar_one_or_none()
        if problem is not None and problem.status != ProblemStatus.completed:
            problem.status = ProblemStatus.completed

        member_ids = (
            await self.db.execute(
                select(TeamMember.user_id).where(TeamMember.team_id == team.id)
            )
        ).scalars().all()

        from app.services.notification_service import NotificationService, SHOWCASE_PUBLISHED
        from app.services.reputation_service import ReputationService

        reputation = ReputationService(self.db)
        notifier = NotificationService(self.db)

        for user_id in member_ids:
            await reputation.award(
                user_id, "showcase_published",
                description=f"Published: {showcase.title}",
                context_id=showcase.id, context_type="showcase", once_per_context=True,
            )
            if user_id != actor.id:
                await notifier.send(
                    user_id=user_id,
                    notif_type=SHOWCASE_PUBLISHED,
                    title=f"{team.name} published {showcase.title}",
                    action_url=f"/dashboard/showcase/{showcase.id}",
                )
        await self.db.flush()

    # -- ACCESS -------------------------------------------------
    async def _require_member(self, team_id: UUID, actor: User) -> Team:
        team = (
            await self.db.execute(select(Team).where(Team.id == team_id))
        ).scalar_one_or_none()
        if team is None:
            raise NotFoundError("Team")
        member = (
            await self.db.execute(
                select(TeamMember.id).where(
                    TeamMember.team_id == team_id, TeamMember.user_id == actor.id
                )
            )
        ).scalar_one_or_none()
        if member is None:
            raise ForbiddenError("You are not a member of this team")
        return team

    async def _require_leader(self, team_id: UUID, actor: User) -> Team:
        from app.models.problem import TeamMemberRole

        team = (
            await self.db.execute(select(Team).where(Team.id == team_id))
        ).scalar_one_or_none()
        if team is None:
            raise NotFoundError("Team")
        member = (
            await self.db.execute(
                select(TeamMember).where(
                    TeamMember.team_id == team_id,
                    TeamMember.user_id == actor.id,
                    TeamMember.role == TeamMemberRole.leader,
                )
            )
        ).scalar_one_or_none()
        if member is None:
            raise ForbiddenError("Only the team leader can manage the showcase")
        return team
