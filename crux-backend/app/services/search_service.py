"""
CRUX — Global search behind the dashboard's top-bar search box.

Searches problems, people and teams in one round trip. Everything stays
problem-centric: problems rank first.
"""
from __future__ import annotations

from typing import Optional

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.problem import Problem, ProblemSkill, Team, TeamMember
from app.models.user import User


class SearchService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def search(
        self, q: str, viewer: Optional[User] = None, limit: int = 5
    ) -> dict:
        term = (q or "").strip()
        if len(term) < 2:
            return {"problems": [], "people": [], "teams": []}
        pattern = f"%{term}%"

        problems = (
            await self.db.execute(
                select(Problem)
                .where(
                    Problem.is_published.is_(True),
                    Problem.is_flagged.is_(False),
                    or_(Problem.title.ilike(pattern), Problem.description.ilike(pattern)),
                )
                .options(
                    selectinload(Problem.domain),
                    selectinload(Problem.author),
                    selectinload(Problem.problem_skills).selectinload(ProblemSkill.skill),
                )
                .order_by(Problem.view_count.desc(), Problem.created_at.desc())
                .limit(limit)
            )
        ).scalars().unique().all()

        people = (
            await self.db.execute(
                select(User)
                .where(
                    User.is_active.is_(True),
                    User.is_suspended.is_(False),
                    User.profile_visibility != "private",
                    or_(
                        User.full_name.ilike(pattern),
                        User.username.ilike(pattern),
                        User.mission_statement.ilike(pattern),
                    ),
                )
                .order_by(User.reputation_score.desc())
                .limit(limit)
            )
        ).scalars().unique().all()

        teams = (
            await self.db.execute(
                select(Team)
                .where(
                    Team.is_active.is_(True),
                    or_(Team.name.ilike(pattern), Team.mission.ilike(pattern)),
                )
                .options(selectinload(Team.members).selectinload(TeamMember.user))
                .order_by(Team.created_at.desc())
                .limit(limit)
            )
        ).scalars().unique().all()

        problems = list(problems)
        if problems:
            from app.services.problem_service import ProblemService

            await ProblemService(self.db).attach_counts(problems, viewer=viewer)

        teams = list(teams)
        for team in teams:
            team.member_count = len(team.members or [])

        return {"problems": problems, "people": list(people), "teams": teams}
