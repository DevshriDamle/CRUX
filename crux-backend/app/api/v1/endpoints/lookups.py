"""CRUX API — Public lookup data for dropdowns and filters, plus global search."""
from typing import List

from fastapi import APIRouter, Query

from app.core.dependencies import DBSession, OptionalUser
from app.schemas.problem import (
    DomainOut, ProblemBrief, SearchResults, TeamBrief,
)
from app.schemas.user import InterestOut, SkillOut, UserBrief

router = APIRouter(tags=["Lookups"])


@router.get("/skills", response_model=List[SkillOut])
async def list_skills(db: DBSession):
    from app.services.user_service import UserService

    return await UserService(db).get_all_skills()


@router.get("/interests", response_model=List[InterestOut])
async def list_interests(db: DBSession):
    from app.services.user_service import UserService

    return await UserService(db).get_all_interests()


@router.get("/domains", response_model=List[DomainOut])
async def list_domains(db: DBSession):
    from sqlalchemy import select

    from app.models.problem import Domain

    result = await db.execute(select(Domain).order_by(Domain.name))
    return list(result.scalars().all())


@router.get("/enums")
async def list_enums():
    """Every enum the frontend renders as a dropdown, in one call."""
    from app.models.problem import (
        ImpactCategory, ProblemDuration, ProblemStatus, TeamMemberRole,
        TaskPriority, TaskStatus,
    )
    from app.models.user import Availability, LookingForType, ProfileVisibility, SkillLevel

    def values(enum_class) -> List[str]:
        return [member.value for member in enum_class]

    return {
        "problem_status": values(ProblemStatus),
        "impact_category": values(ImpactCategory),
        "problem_duration": values(ProblemDuration),
        "task_status": values(TaskStatus),
        "task_priority": values(TaskPriority),
        "team_member_role": values(TeamMemberRole),
        "availability": values(Availability),
        "looking_for": values(LookingForType),
        "profile_visibility": values(ProfileVisibility),
        "skill_level": values(SkillLevel),
    }


@router.get("/search", response_model=SearchResults, tags=["Search"])
async def global_search(
    db: DBSession,
    q: str = Query(min_length=2, max_length=100),
    limit: int = Query(5, ge=1, le=20),
    viewer: OptionalUser = None,
):
    """The dashboard top-bar search: problems, people and teams in one call."""
    from app.services.search_service import SearchService

    results = await SearchService(db).search(q, viewer=viewer, limit=limit)
    return SearchResults(
        problems=[ProblemBrief.model_validate(p) for p in results["problems"]],
        people=[UserBrief.model_validate(u) for u in results["people"]],
        teams=[TeamBrief.model_validate(t) for t in results["teams"]],
    )


@router.get("/stats/public")
async def public_stats(db: DBSession):
    """Headline counters for the landing page."""
    from sqlalchemy import func, select

    from app.models.problem import Problem, Showcase, Team
    from app.models.user import User

    async def count(stmt) -> int:
        return int((await db.execute(stmt)).scalar_one() or 0)

    return {
        "open_problems": await count(
            select(func.count(Problem.id)).where(
                Problem.is_published.is_(True), Problem.status.in_(["open", "forming"])
            )
        ),
        "collaborators": await count(
            select(func.count(User.id)).where(
                User.is_active.is_(True), User.is_suspended.is_(False)
            )
        ),
        "teams_formed": await count(
            select(func.count(Team.id)).where(Team.is_active.is_(True))
        ),
        "projects_shipped": await count(
            select(func.count(Showcase.id)).where(Showcase.is_published.is_(True))
        ),
    }
