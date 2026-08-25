"""
CRUX — Problem Service: the marketplace at the heart of the platform.

Handles CRUD, filtering, saved problems and the aggregate counters the cards
display (teams, members, discussions).
"""
from __future__ import annotations

import logging
from typing import Iterable, List, Optional, Sequence
from uuid import UUID

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import BadRequestError, ForbiddenError, NotFoundError
from app.models.problem import (
    Discussion, Domain, ImpactCategory, Problem, ProblemDuration, ProblemSkill,
    ProblemStatus, SavedProblem, Team, TeamMember,
)
from app.models.user import Skill, User
from app.schemas.problem import CreateProblemRequest, UpdateProblemRequest
from app.utils.slugify import slugify

logger = logging.getLogger(__name__)

SORT_OPTIONS = {
    "recent": (Problem.created_at, "desc"),
    "popular": (Problem.view_count, "desc"),
    "saved": (Problem.save_count, "desc"),
    "oldest": (Problem.created_at, "asc"),
}


def problem_options():
    return (
        selectinload(Problem.domain),
        selectinload(Problem.author),
        selectinload(Problem.problem_skills).selectinload(ProblemSkill.skill),
    )


class ProblemService:
    def __init__(self, db: AsyncSession):
        self.db = db

    # -- GET ----------------------------------------------------
    async def get_by_id(self, problem_id: UUID) -> Optional[Problem]:
        result = await self.db.execute(
            select(Problem).where(Problem.id == problem_id).options(*problem_options())
        )
        return result.scalar_one_or_none()

    async def get_by_slug(self, slug: str) -> Optional[Problem]:
        result = await self.db.execute(
            select(Problem).where(Problem.slug == slug).options(*problem_options())
        )
        return result.scalar_one_or_none()

    async def get_by_slug_or_id(self, identifier: str) -> Optional[Problem]:
        """Routes accept either form so links keep working after a rename."""
        try:
            return await self.get_by_id(UUID(identifier))
        except (ValueError, AttributeError):
            return await self.get_by_slug(identifier)

    # -- LIST with FILTERS --------------------------------------
    async def list_problems(
        self,
        pagination,
        q: Optional[str] = None,
        domain_slug: Optional[str] = None,
        status: Optional[ProblemStatus] = None,
        impact_category: Optional[ImpactCategory] = None,
        duration: Optional[ProblemDuration] = None,
        skill_slugs: Optional[Sequence[str]] = None,
        is_remote: Optional[bool] = None,
        created_by: Optional[UUID] = None,
        saved_by: Optional[UUID] = None,
        sort: str = "recent",
        viewer: Optional[User] = None,
    ) -> tuple[List[Problem], int]:
        query = select(Problem).where(
            Problem.is_published.is_(True), Problem.is_flagged.is_(False)
        )

        if q:
            pattern = f"%{q.strip()}%"
            query = query.where(
                or_(Problem.title.ilike(pattern), Problem.description.ilike(pattern))
            )
        if domain_slug:
            query = query.where(
                Problem.domain_id.in_(select(Domain.id).where(Domain.slug == domain_slug))
            )
        if status:
            query = query.where(Problem.status == status)
        if impact_category:
            query = query.where(Problem.impact_category == impact_category)
        if duration:
            query = query.where(Problem.duration == duration)
        if is_remote is not None:
            query = query.where(Problem.is_remote == is_remote)
        if created_by:
            query = query.where(Problem.created_by == created_by)
        if skill_slugs:
            # Subquery (not a join) so a problem matching two skills is not duplicated.
            query = query.where(
                Problem.id.in_(
                    select(ProblemSkill.problem_id)
                    .join(Skill, Skill.id == ProblemSkill.skill_id)
                    .where(Skill.slug.in_(list(skill_slugs)))
                )
            )
        if saved_by:
            query = query.where(
                Problem.id.in_(
                    select(SavedProblem.problem_id).where(SavedProblem.user_id == saved_by)
                )
            )

        total = (
            await self.db.execute(
                select(func.count()).select_from(query.order_by(None).subquery())
            )
        ).scalar_one()

        column, direction = SORT_OPTIONS.get(sort, SORT_OPTIONS["recent"])
        order_by = column.desc() if direction == "desc" else column.asc()

        result = await self.db.execute(
            query.options(*problem_options())
            .order_by(order_by, Problem.id)
            .offset(pagination.offset)
            .limit(pagination.page_size)
        )
        problems = list(result.scalars().unique().all())

        await self.attach_counts(problems, viewer=viewer)
        return problems, int(total)

    # -- AGGREGATE COUNTERS -------------------------------------
    async def attach_counts(
        self, problems: Iterable[Problem], viewer: Optional[User] = None
    ) -> None:
        """
        Attach team/member/discussion counts (and `is_saved`) in three queries
        rather than three per problem.
        """
        problems = list(problems)
        if not problems:
            return
        ids = [p.id for p in problems]

        team_rows = (
            await self.db.execute(
                select(
                    Team.problem_id,
                    func.count(func.distinct(Team.id)),
                    func.count(func.distinct(TeamMember.user_id)),
                )
                .outerjoin(TeamMember, TeamMember.team_id == Team.id)
                .where(Team.problem_id.in_(ids), Team.is_active.is_(True))
                .group_by(Team.problem_id)
            )
        ).all()
        team_counts = {pid: (int(t), int(m)) for pid, t, m in team_rows}

        discussion_rows = (
            await self.db.execute(
                select(Discussion.problem_id, func.count(Discussion.id))
                .where(Discussion.problem_id.in_(ids))
                .group_by(Discussion.problem_id)
            )
        ).all()
        discussion_counts = {pid: int(c) for pid, c in discussion_rows}

        saved_ids: set = set()
        if viewer is not None:
            saved_ids = set(
                (
                    await self.db.execute(
                        select(SavedProblem.problem_id).where(
                            SavedProblem.user_id == viewer.id,
                            SavedProblem.problem_id.in_(ids),
                        )
                    )
                ).scalars().all()
            )

        for problem in problems:
            teams, members = team_counts.get(problem.id, (0, 0))
            problem.team_count = teams
            problem.member_count = members
            problem.discussion_count = discussion_counts.get(problem.id, 0)
            problem.is_saved = problem.id in saved_ids

    # -- CREATE -------------------------------------------------
    async def create_problem(self, data: CreateProblemRequest, author: User) -> Problem:
        if data.domain_id is not None:
            exists = await self.db.execute(select(Domain.id).where(Domain.id == data.domain_id))
            if exists.scalar_one_or_none() is None:
                raise BadRequestError("Unknown domain")

        skill_ids = await self._validate_skill_ids(data.skill_ids)

        problem = Problem(
            created_by=author.id,
            title=data.title,
            slug=await self._unique_slug(slugify(data.title)),
            description=data.description,
            domain_id=data.domain_id,
            impact_category=data.impact_category,
            duration=data.duration,
            expected_team_size=data.expected_team_size,
            is_remote=data.is_remote,
            location=None if data.is_remote else data.location,
        )
        self.db.add(problem)
        await self.db.flush()

        for skill_id in skill_ids:
            self.db.add(
                ProblemSkill(problem_id=problem.id, skill_id=skill_id, is_required=True)
            )
        await self.db.flush()

        from app.services.matching_service import upsert_problem_embedding
        from app.services.reputation_service import ReputationService

        # Reload with relationships so the embedding text is complete.
        problem = await self.get_by_id(problem.id)
        await upsert_problem_embedding(problem, self.db)

        await ReputationService(self.db).award(
            author.id, "problem_posted",
            description=f"Posted problem: {problem.title}",
            context_id=problem.id, context_type="problem",
        )

        await self.attach_counts([problem], viewer=author)
        return problem

    # -- UPDATE -------------------------------------------------
    async def update_problem(
        self, problem_id: UUID, data: UpdateProblemRequest, actor: User
    ) -> Problem:
        problem = await self.get_by_id(problem_id)
        if problem is None:
            raise NotFoundError("Problem")
        self._require_can_edit(problem, actor)

        payload = data.model_dump(exclude_unset=True, exclude={"skill_ids"})
        if "domain_id" in payload and payload["domain_id"] is not None:
            exists = await self.db.execute(
                select(Domain.id).where(Domain.id == payload["domain_id"])
            )
            if exists.scalar_one_or_none() is None:
                raise BadRequestError("Unknown domain")

        for field, value in payload.items():
            setattr(problem, field, value)

        if data.skill_ids is not None:
            skill_ids = await self._validate_skill_ids(data.skill_ids)
            await self.db.execute(
                delete(ProblemSkill).where(ProblemSkill.problem_id == problem_id)
                .execution_options(synchronize_session=False)
            )
            for skill_id in skill_ids:
                self.db.add(
                    ProblemSkill(problem_id=problem_id, skill_id=skill_id, is_required=True)
                )

        await self.db.flush()

        refreshed = await self.get_by_id(problem_id)
        from app.services.matching_service import upsert_problem_embedding

        await upsert_problem_embedding(refreshed, self.db)
        await self.attach_counts([refreshed], viewer=actor)
        return refreshed

    async def delete_problem(self, problem_id: UUID, actor: User) -> None:
        """Unpublish rather than hard-delete so teams and history survive."""
        problem = await self.get_by_id(problem_id)
        if problem is None:
            raise NotFoundError("Problem")
        self._require_can_edit(problem, actor, admin_only=True)

        problem.is_published = False
        problem.status = ProblemStatus.archived
        await self.db.flush()

    @staticmethod
    def _require_can_edit(problem: Problem, actor: User, admin_only: bool = False) -> None:
        is_admin = actor.role.value == "admin"
        is_staff = actor.role.value in ("admin", "moderator")
        if admin_only:
            if problem.created_by != actor.id and not is_admin:
                raise ForbiddenError("Only the author or an administrator can do that")
            return
        if problem.created_by != actor.id and not is_staff:
            raise ForbiddenError("Only the problem author can edit it")

    # -- SAVE / VIEWS -------------------------------------------
    async def toggle_save(self, problem_id: UUID, user_id: UUID) -> dict:
        problem = (
            await self.db.execute(select(Problem).where(Problem.id == problem_id))
        ).scalar_one_or_none()
        if problem is None:
            raise NotFoundError("Problem")

        existing = (
            await self.db.execute(
                select(SavedProblem).where(
                    SavedProblem.problem_id == problem_id, SavedProblem.user_id == user_id
                )
            )
        ).scalar_one_or_none()

        if existing is not None:
            await self.db.delete(existing)
            # Clamp at zero - the counter is denormalised and must never go negative.
            await self.db.execute(
                update(Problem)
                .where(Problem.id == problem_id)
                .values(save_count=func.greatest(Problem.save_count - 1, 0))
                .execution_options(synchronize_session=False)
            )
            return {"saved": False}

        self.db.add(SavedProblem(problem_id=problem_id, user_id=user_id))
        await self.db.execute(
            update(Problem)
            .where(Problem.id == problem_id)
            .values(save_count=Problem.save_count + 1)
            .execution_options(synchronize_session=False)
        )
        return {"saved": True}

    async def increment_views(self, problem_id: UUID) -> None:
        await self.db.execute(
            update(Problem)
            .where(Problem.id == problem_id)
            .values(view_count=Problem.view_count + 1)
            .execution_options(synchronize_session=False)
        )

    async def get_teams_for_problem(self, problem_id: UUID, pagination) -> tuple[List[Team], int]:
        base = select(Team).where(Team.problem_id == problem_id, Team.is_active.is_(True))
        total = (
            await self.db.execute(select(func.count()).select_from(base.subquery()))
        ).scalar_one()

        result = await self.db.execute(
            base.options(selectinload(Team.members).selectinload(TeamMember.user))
            .order_by(Team.created_at.asc())
            .offset(pagination.offset)
            .limit(pagination.page_size)
        )
        teams = list(result.scalars().unique().all())
        for team in teams:
            team.member_count = len(team.members)
        return teams, int(total)

    async def list_domains(self) -> List[dict]:
        """Domains with a live problem count, for the landing page and filters."""
        rows = (
            await self.db.execute(
                select(Domain, func.count(Problem.id))
                .outerjoin(
                    Problem,
                    (Problem.domain_id == Domain.id) & (Problem.is_published.is_(True)),
                )
                .group_by(Domain.id)
                .order_by(func.count(Problem.id).desc(), Domain.name)
            )
        ).all()
        return [
            {
                "id": domain.id,
                "name": domain.name,
                "slug": domain.slug,
                "icon": domain.icon,
                "description": domain.description,
                "problem_count": int(count),
            }
            for domain, count in rows
        ]

    # -- HELPERS ------------------------------------------------
    async def _validate_skill_ids(self, skill_ids: Sequence[int]) -> List[int]:
        unique_ids = list(dict.fromkeys(skill_ids))
        if not unique_ids:
            return []
        known = set(
            (
                await self.db.execute(select(Skill.id).where(Skill.id.in_(unique_ids)))
            ).scalars().all()
        )
        unknown = set(unique_ids) - known
        if unknown:
            raise BadRequestError(f"Unknown skill ids: {sorted(unknown)}")
        return unique_ids

    async def _unique_slug(self, base: str) -> str:
        base = (base or "problem")[:80].strip("-") or "problem"
        slug, counter = base, 1
        while True:
            exists = await self.db.execute(select(Problem.id).where(Problem.slug == slug))
            if exists.scalar_one_or_none() is None:
                return slug
            slug = f"{base}-{counter}"
            counter += 1
