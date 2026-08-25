"""
CRUX — Reputation & Badges (Feature 8).

Reputation is an append-only ledger (`reputation_events`); `users.reputation_score`
is a denormalised running total kept in step with it. Levels are derived from the
score, and badges are re-evaluated whenever the ledger changes.
"""
from __future__ import annotations

import logging
from typing import Dict, List, Optional, Tuple
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.problem import Showcase, Team, TeamMember, TeamMemberRole
from app.models.user import (
    Badge, Connection, ReputationEvent, ReputationLevel, Review, User, UserBadge,
)

logger = logging.getLogger(__name__)

# -- POINT VALUES ----------------------------------------------
POINTS = {
    "problem_posted":     20,
    "team_created":       10,
    "team_joined":         5,
    "task_completed":      5,
    "milestone_completed": 15,
    "discussion_started":  4,
    "comment_posted":      1,
    "comment_upvoted":     2,
    "showcase_published": 75,
    "mentor_role":        30,
    "review_received":     5,
    "project_completed":  50,
    "connection_made":     2,
}

# -- LEVEL THRESHOLDS ------------------------------------------
LEVEL_THRESHOLDS: List[Tuple[ReputationLevel, int]] = [
    (ReputationLevel.explorer, 0),
    (ReputationLevel.collaborator, 250),
    (ReputationLevel.builder, 750),
    (ReputationLevel.innovator, 2000),
    (ReputationLevel.impact_leader, 5000),
]


def level_for_score(score: int) -> ReputationLevel:
    level = ReputationLevel.explorer
    for candidate, threshold in LEVEL_THRESHOLDS:
        if score >= threshold:
            level = candidate
        else:
            break
    return level


def next_level_for_score(score: int) -> Tuple[Optional[ReputationLevel], Optional[int]]:
    """Return `(next_level, points_remaining)`, or `(None, None)` at the top."""
    for candidate, threshold in LEVEL_THRESHOLDS:
        if score < threshold:
            return candidate, threshold - score
    return None, None


def progress_pct_for_score(score: int) -> int:
    current = level_for_score(score)
    current_min = dict(LEVEL_THRESHOLDS)[current]
    nxt, _ = next_level_for_score(score)
    if nxt is None:
        return 100
    next_min = dict(LEVEL_THRESHOLDS)[nxt]
    span = next_min - current_min
    if span <= 0:
        return 100
    return max(0, min(100, round((score - current_min) / span * 100)))


class ReputationService:
    def __init__(self, db: AsyncSession):
        self.db = db

    # -- LEDGER -------------------------------------------------
    async def award(
        self,
        user_id: UUID,
        event_type: str,
        points: Optional[int] = None,
        description: str = "",
        context_id: Optional[UUID] = None,
        context_type: Optional[str] = None,
        once_per_context: bool = False,
    ) -> Optional[ReputationEvent]:
        """
        Append a reputation event and re-derive the user's score and level.

        `once_per_context=True` makes the award idempotent for a given
        (user, event_type, context_id) - used for things like "joined a team"
        that must not pay out twice if the action is repeated.
        """
        awarded = POINTS.get(event_type, 0) if points is None else points
        if awarded == 0:
            return None

        if once_per_context and context_id is not None:
            existing = await self.db.execute(
                select(ReputationEvent.id).where(
                    ReputationEvent.user_id == user_id,
                    ReputationEvent.event_type == event_type,
                    ReputationEvent.context_id == context_id,
                )
            )
            if existing.scalar_one_or_none() is not None:
                return None

        event = ReputationEvent(
            user_id=user_id,
            event_type=event_type,
            points=awarded,
            description=description or event_type.replace("_", " ").capitalize(),
            context_id=context_id,
            context_type=context_type,
        )
        self.db.add(event)
        await self.db.flush()

        await self.recalculate(user_id)
        await self.evaluate_badges(user_id)
        return event

    async def recalculate(self, user_id: UUID) -> int:
        """Recompute the denormalised score from the ledger. Returns the total."""
        total = (
            await self.db.execute(
                select(func.coalesce(func.sum(ReputationEvent.points), 0)).where(
                    ReputationEvent.user_id == user_id
                )
            )
        ).scalar_one()
        total = max(0, int(total))

        user = (
            await self.db.execute(select(User).where(User.id == user_id))
        ).scalar_one_or_none()
        if user is not None:
            user.reputation_score = total
            user.reputation_level = level_for_score(total)
        return total

    # -- BADGES -------------------------------------------------
    async def evaluate_badges(self, user_id: UUID) -> List[str]:
        """Award any badges whose criteria are now met. Returns new badge slugs."""
        earned = set(
            (
                await self.db.execute(
                    select(Badge.slug)
                    .join(UserBadge, UserBadge.badge_id == Badge.id)
                    .where(UserBadge.user_id == user_id)
                )
            ).scalars().all()
        )

        stats = await self._badge_stats(user_id)
        criteria: Dict[str, bool] = {
            "problem-poster":     stats["problems_posted"] >= 1,
            "first-problem":      stats["teams_joined"] >= 1,
            "team-player":        stats["teams_joined"] >= 2,
            "fast-starter":       stats["tasks_completed"] >= 3,
            "builder":            stats["showcases_published"] >= 1,
            "mentor":             stats["mentor_roles"] >= 1,
            "connector":          stats["connections"] >= 10,
            "innovator":          stats["score"] >= 2000,
            "discussion-starter": stats["discussions_started"] >= 5,
            "showcase-star":      stats["showcase_views"] >= 50,
            "impact-maker":       stats["showcase_views"] >= 100,
            "well-reviewed":      stats["review_count"] >= 3 and stats["avg_rating"] >= 4.5,
        }

        newly_earned = [slug for slug, met in criteria.items() if met and slug not in earned]
        if not newly_earned:
            return []

        badges = (
            await self.db.execute(select(Badge).where(Badge.slug.in_(newly_earned)))
        ).scalars().all()

        awarded_slugs: List[str] = []
        for badge in badges:
            self.db.add(UserBadge(user_id=user_id, badge_id=badge.id))
            awarded_slugs.append(badge.slug)

        if awarded_slugs:
            await self.db.flush()
            from app.services.notification_service import BADGE_AWARDED, NotificationService

            notifier = NotificationService(self.db)
            for badge in badges:
                await notifier.send(
                    user_id=user_id,
                    notif_type=BADGE_AWARDED,
                    title=f"{badge.icon} Badge unlocked: {badge.name}",
                    body=badge.description,
                    action_url="/dashboard/profile/reputation",
                )
        return awarded_slugs

    async def _badge_stats(self, user_id: UUID) -> Dict[str, float]:
        """Gather every counter the badge rules need, in one pass per metric."""
        async def scalar(stmt) -> float:
            return float((await self.db.execute(stmt)).scalar_one() or 0)

        from app.models.problem import Discussion, Problem, Task, TaskAssignee, TaskStatus

        problems_posted = await scalar(
            select(func.count(Problem.id)).where(Problem.created_by == user_id)
        )
        teams_joined = await scalar(
            select(func.count(TeamMember.id)).where(TeamMember.user_id == user_id)
        )
        mentor_roles = await scalar(
            select(func.count(TeamMember.id)).where(
                TeamMember.user_id == user_id, TeamMember.role == TeamMemberRole.mentor
            )
        )
        tasks_completed = await scalar(
            select(func.count(Task.id))
            .join(TaskAssignee, TaskAssignee.task_id == Task.id)
            .where(TaskAssignee.user_id == user_id, Task.status == TaskStatus.done)
        )
        discussions_started = await scalar(
            select(func.count(Discussion.id)).where(Discussion.created_by == user_id)
        )
        showcases_published = await scalar(
            select(func.count(Showcase.id))
            .join(Team, Team.id == Showcase.team_id)
            .join(TeamMember, TeamMember.team_id == Team.id)
            .where(TeamMember.user_id == user_id, Showcase.is_published.is_(True))
        )
        showcase_views = await scalar(
            select(func.coalesce(func.max(Showcase.view_count), 0))
            .join(Team, Team.id == Showcase.team_id)
            .join(TeamMember, TeamMember.team_id == Team.id)
            .where(TeamMember.user_id == user_id, Showcase.is_published.is_(True))
        )
        connections = await scalar(
            select(func.count(Connection.id)).where(
                ((Connection.requester_id == user_id) | (Connection.addressee_id == user_id)),
                Connection.status == "accepted",
            )
        )
        review_row = (
            await self.db.execute(
                select(func.count(Review.id), func.coalesce(func.avg(Review.rating), 0)).where(
                    Review.reviewee_id == user_id
                )
            )
        ).first()
        score = await scalar(
            select(func.coalesce(func.sum(ReputationEvent.points), 0)).where(
                ReputationEvent.user_id == user_id
            )
        )

        return {
            "problems_posted": problems_posted,
            "teams_joined": teams_joined,
            "mentor_roles": mentor_roles,
            "tasks_completed": tasks_completed,
            "discussions_started": discussions_started,
            "showcases_published": showcases_published,
            "showcase_views": showcase_views,
            "connections": connections,
            "review_count": float(review_row[0] or 0),
            "avg_rating": float(review_row[1] or 0),
            "score": score,
        }

    # -- READ MODELS --------------------------------------------
    async def summary(self, user_id: UUID) -> dict:
        score = (
            await self.db.execute(
                select(func.coalesce(func.sum(ReputationEvent.points), 0)).where(
                    ReputationEvent.user_id == user_id
                )
            )
        ).scalar_one()
        score = max(0, int(score))

        next_level, remaining = next_level_for_score(score)

        recent = (
            await self.db.execute(
                select(ReputationEvent)
                .where(ReputationEvent.user_id == user_id)
                .order_by(ReputationEvent.created_at.desc())
                .limit(25)
            )
        ).scalars().all()

        badges = (
            await self.db.execute(
                select(UserBadge)
                .where(UserBadge.user_id == user_id)
                .options(selectinload(UserBadge.badge))
                .order_by(UserBadge.awarded_at.desc())
            )
        ).scalars().all()

        breakdown_rows = (
            await self.db.execute(
                select(ReputationEvent.event_type, func.sum(ReputationEvent.points))
                .where(ReputationEvent.user_id == user_id)
                .group_by(ReputationEvent.event_type)
                .order_by(func.sum(ReputationEvent.points).desc())
            )
        ).all()

        return {
            "score": score,
            "level": level_for_score(score),
            "next_level": next_level,
            "points_to_next_level": remaining,
            "progress_pct": progress_pct_for_score(score),
            "badges": list(badges),
            "recent_events": list(recent),
            "breakdown": {event_type: int(points) for event_type, points in breakdown_rows},
        }

    # -- PEER REVIEWS -------------------------------------------
    async def create_review(
        self,
        team_id: UUID,
        reviewer_id: UUID,
        reviewee_id: UUID,
        rating: int,
        comment: Optional[str],
    ) -> Review:
        from app.core.exceptions import BadRequestError, ConflictError, ForbiddenError

        if reviewer_id == reviewee_id:
            raise BadRequestError("You cannot review yourself")

        members = set(
            (
                await self.db.execute(
                    select(TeamMember.user_id).where(TeamMember.team_id == team_id)
                )
            ).scalars().all()
        )
        if reviewer_id not in members:
            raise ForbiddenError("You are not a member of this team")
        if reviewee_id not in members:
            raise BadRequestError("That person is not on this team")

        existing = (
            await self.db.execute(
                select(Review).where(
                    Review.team_id == team_id,
                    Review.reviewer_id == reviewer_id,
                    Review.reviewee_id == reviewee_id,
                )
            )
        ).scalar_one_or_none()
        if existing:
            raise ConflictError("You have already reviewed this teammate on this team")

        review = Review(
            team_id=team_id,
            reviewer_id=reviewer_id,
            reviewee_id=reviewee_id,
            rating=rating,
            comment=comment,
        )
        self.db.add(review)
        await self.db.flush()

        # Positive reviews carry reputation; a 1-2 star review carries none.
        if rating >= 3:
            await self.award(
                reviewee_id,
                "review_received",
                points=POINTS["review_received"] * (rating - 2),
                description=f"Received a {rating}-star peer review",
                context_id=review.id,
                context_type="review",
            )

        from app.services.notification_service import NotificationService, REVIEW_RECEIVED

        await NotificationService(self.db).send(
            user_id=reviewee_id,
            notif_type=REVIEW_RECEIVED,
            title=f"You received a {rating}-star peer review",
            body=comment or "",
            action_url="/dashboard/profile/reputation",
        )
        return review

    async def reviews_for_user(self, user_id: UUID, limit: int = 20) -> List[Review]:
        result = await self.db.execute(
            select(Review)
            .where(Review.reviewee_id == user_id)
            .options(selectinload(Review.reviewer))
            .order_by(Review.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())
