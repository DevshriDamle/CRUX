"""
CRUX — User Service: profile CRUD, skills, interests and connections.

Reputation lives in `reputation_service`; this module only forwards to it so
existing callers keep working.
"""
from __future__ import annotations

import logging
from typing import List, Optional, Sequence
from uuid import UUID

from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.models.user import (
    Connection, Interest, Skill, User, UserInterest, UserLookingFor, UserSkill,
)
from app.schemas.user import SkillAssignment, UpdateProfileRequest

logger = logging.getLogger(__name__)


def profile_options():
    """Eager-loads everything the profile serializer touches."""
    return (
        selectinload(User.user_skills).selectinload(UserSkill.skill),
        selectinload(User.user_interests).selectinload(UserInterest.interest),
        selectinload(User.looking_for),
        selectinload(User.user_badges),
    )


class UserService:
    def __init__(self, db: AsyncSession):
        self.db = db

    # -- GETTERS ------------------------------------------------
    async def get_by_id(self, user_id: UUID, refresh: bool = False) -> Optional[User]:
        """
        Load a user with the profile relationships eager-loaded.

        Pass `refresh=True` after mutating one of those collections: SQLAlchemy
        will not overwrite an already-loaded collection on a repeat query, so
        without it the response would echo back the pre-edit skills/interests.
        """
        query = select(User).where(User.id == user_id).options(*profile_options())
        if refresh:
            query = query.execution_options(populate_existing=True)
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    async def get_by_email(self, email: str) -> Optional[User]:
        result = await self.db.execute(
            select(User).where(func.lower(User.email) == email.strip().lower())
        )
        return result.scalar_one_or_none()

    async def get_by_username(self, username: str) -> Optional[User]:
        result = await self.db.execute(
            select(User)
            .where(func.lower(User.username) == username.strip().lower())
            .options(*profile_options())
        )
        return result.scalar_one_or_none()

    async def list_people(
        self,
        pagination,
        q: Optional[str] = None,
        skill_slugs: Optional[Sequence[str]] = None,
        interest_slugs: Optional[Sequence[str]] = None,
        looking_for: Optional[str] = None,
        availability: Optional[str] = None,
    ) -> tuple[List[User], int]:
        """Directory search over public profiles."""
        query = select(User).where(
            User.is_active.is_(True),
            User.is_suspended.is_(False),
            User.profile_visibility != "private",
        )

        if q:
            pattern = f"%{q.strip()}%"
            query = query.where(
                or_(
                    User.full_name.ilike(pattern),
                    User.username.ilike(pattern),
                    User.bio.ilike(pattern),
                    User.mission_statement.ilike(pattern),
                )
            )
        if skill_slugs:
            query = query.where(
                User.id.in_(
                    select(UserSkill.user_id)
                    .join(Skill, Skill.id == UserSkill.skill_id)
                    .where(Skill.slug.in_(list(skill_slugs)))
                )
            )
        if interest_slugs:
            query = query.where(
                User.id.in_(
                    select(UserInterest.user_id)
                    .join(Interest, Interest.id == UserInterest.interest_id)
                    .where(Interest.slug.in_(list(interest_slugs)))
                )
            )
        if looking_for:
            query = query.where(
                User.id.in_(
                    select(UserLookingFor.user_id).where(
                        UserLookingFor.looking_for == looking_for
                    )
                )
            )
        if availability:
            query = query.where(User.availability == availability)

        total = (
            await self.db.execute(
                select(func.count()).select_from(query.order_by(None).subquery())
            )
        ).scalar_one()

        result = await self.db.execute(
            query.options(*profile_options())
            .order_by(User.reputation_score.desc(), User.created_at.desc())
            .offset(pagination.offset)
            .limit(pagination.page_size)
        )
        return list(result.scalars().unique().all()), int(total)

    # -- VISIBILITY ---------------------------------------------
    async def can_view_profile(self, target: User, viewer: Optional[User]) -> bool:
        if viewer is not None and (viewer.id == target.id or viewer.role.value in ("admin", "moderator")):
            return True
        if target.profile_visibility.value == "public":
            return True
        if target.profile_visibility.value == "private":
            return False
        # connections-only
        if viewer is None:
            return False
        return await self.are_connected(viewer.id, target.id)

    async def are_connected(self, a: UUID, b: UUID) -> bool:
        result = await self.db.execute(
            select(Connection.id).where(
                Connection.status == "accepted",
                or_(
                    (Connection.requester_id == a) & (Connection.addressee_id == b),
                    (Connection.requester_id == b) & (Connection.addressee_id == a),
                ),
            )
        )
        return result.scalar_one_or_none() is not None

    # -- UPDATE PROFILE -----------------------------------------
    async def update_profile(self, user_id: UUID, data: UpdateProfileRequest) -> User:
        user = await self.get_by_id(user_id)
        if user is None:
            raise NotFoundError("User")

        payload = data.model_dump(exclude_unset=True)

        new_username = payload.get("username")
        if new_username and new_username != user.username:
            existing = await self.get_by_username(new_username)
            if existing is not None and existing.id != user_id:
                raise ConflictError("Username already taken")

        for field, value in payload.items():
            setattr(user, field, value)

        await self.db.flush()
        return user

    # -- SKILLS -------------------------------------------------
    async def update_skills(self, user_id: UUID, skills: Sequence[SkillAssignment]) -> None:
        """Replace the user's skill set. Unknown skill ids are rejected."""
        skill_ids = [s.skill_id for s in skills]
        if len(set(skill_ids)) != len(skill_ids):
            raise BadRequestError("Duplicate skills are not allowed")

        if skill_ids:
            known = set(
                (
                    await self.db.execute(select(Skill.id).where(Skill.id.in_(skill_ids)))
                ).scalars().all()
            )
            unknown = set(skill_ids) - known
            if unknown:
                raise BadRequestError(f"Unknown skill ids: {sorted(unknown)}")

        await self.db.execute(delete(UserSkill).where(UserSkill.user_id == user_id)
        .execution_options(synchronize_session=False))
        for assignment in skills:
            self.db.add(
                UserSkill(
                    user_id=user_id,
                    skill_id=assignment.skill_id,
                    level=assignment.level,
                )
            )
        await self.db.flush()

    async def get_all_skills(self) -> List[Skill]:
        result = await self.db.execute(select(Skill).order_by(Skill.category, Skill.name))
        return list(result.scalars().all())

    # -- INTERESTS ----------------------------------------------
    async def update_interests(self, user_id: UUID, interest_ids: Sequence[int]) -> None:
        unique_ids = list(dict.fromkeys(interest_ids))
        if unique_ids:
            known = set(
                (
                    await self.db.execute(
                        select(Interest.id).where(Interest.id.in_(unique_ids))
                    )
                ).scalars().all()
            )
            unknown = set(unique_ids) - known
            if unknown:
                raise BadRequestError(f"Unknown interest ids: {sorted(unknown)}")

        await self.db.execute(delete(UserInterest).where(UserInterest.user_id == user_id)
        .execution_options(synchronize_session=False))
        for interest_id in unique_ids:
            self.db.add(UserInterest(user_id=user_id, interest_id=interest_id))
        await self.db.flush()

    async def get_all_interests(self) -> List[Interest]:
        result = await self.db.execute(select(Interest).order_by(Interest.name))
        return list(result.scalars().all())

    # -- LOOKING FOR --------------------------------------------
    async def update_looking_for(self, user_id: UUID, looking_for: Sequence) -> None:
        await self.db.execute(delete(UserLookingFor).where(UserLookingFor.user_id == user_id)
        .execution_options(synchronize_session=False))
        for value in dict.fromkeys(looking_for):
            self.db.add(UserLookingFor(user_id=user_id, looking_for=value))
        await self.db.flush()

    # -- CONNECTIONS --------------------------------------------
    async def send_connection_request(self, requester_id: UUID, addressee_id: UUID) -> dict:
        if requester_id == addressee_id:
            raise BadRequestError("You cannot connect with yourself")

        target = (
            await self.db.execute(select(User).where(User.id == addressee_id))
        ).scalar_one_or_none()
        if target is None or not target.is_active:
            raise NotFoundError("User")

        existing = (
            await self.db.execute(
                select(Connection).where(
                    or_(
                        (Connection.requester_id == requester_id)
                        & (Connection.addressee_id == addressee_id),
                        (Connection.requester_id == addressee_id)
                        & (Connection.addressee_id == requester_id),
                    )
                )
            )
        ).scalar_one_or_none()

        if existing is not None:
            if existing.status == "accepted":
                raise ConflictError("You are already connected")
            if existing.status == "blocked":
                raise ForbiddenError("This connection is not available")
            if existing.requester_id == addressee_id:
                # They already asked us - treat this as accepting.
                existing.status = "accepted"
                await self._award_connection_reputation(requester_id, addressee_id)
                return {"message": "Connection accepted", "status": "accepted",
                        "connection_id": str(existing.id)}
            raise ConflictError("Connection request already sent")

        connection = Connection(
            requester_id=requester_id, addressee_id=addressee_id, status="pending"
        )
        self.db.add(connection)
        await self.db.flush()

        requester = await self.get_by_id(requester_id)
        from app.services.notification_service import NotificationService

        await NotificationService(self.db).send(
            user_id=addressee_id,
            notif_type="connection_request",
            title=f"{requester.full_name if requester else 'Someone'} wants to connect",
            action_url="/dashboard/people",
        )
        return {
            "message": "Connection request sent",
            "status": "pending",
            "connection_id": str(connection.id),
        }

    async def respond_connection(
        self, connection_id: UUID, user_id: UUID, action: str
    ) -> dict:
        connection = (
            await self.db.execute(select(Connection).where(Connection.id == connection_id))
        ).scalar_one_or_none()
        if connection is None:
            raise NotFoundError("Connection")
        if connection.addressee_id != user_id:
            raise ForbiddenError("Only the recipient can respond to this request")
        if connection.status != "pending":
            raise ConflictError(f"This request was already {connection.status}")

        if action == "accept":
            connection.status = "accepted"
            await self._award_connection_reputation(
                connection.requester_id, connection.addressee_id
            )
        elif action == "decline":
            await self.db.delete(connection)
            return {"message": "Connection declined", "status": "declined"}
        elif action == "block":
            connection.status = "blocked"
        else:
            raise BadRequestError("Invalid action - use accept, decline or block")

        return {"message": f"Connection {connection.status}", "status": connection.status}

    async def _award_connection_reputation(self, a: UUID, b: UUID) -> None:
        from app.services.reputation_service import ReputationService

        reputation = ReputationService(self.db)
        for user_id in (a, b):
            await reputation.award(
                user_id, "connection_made",
                description="Made a new connection",
                context_id=b if user_id == a else a,
                context_type="user",
                once_per_context=True,
            )

    async def get_connections(self, user_id: UUID, pagination, status: str = "accepted") -> dict:
        """Return connections with the *other* person resolved for display."""
        query = select(Connection).where(
            or_(Connection.requester_id == user_id, Connection.addressee_id == user_id),
            Connection.status == status,
        )
        if status == "pending":
            # Pending means "waiting on me", i.e. requests I have received.
            query = select(Connection).where(
                Connection.addressee_id == user_id, Connection.status == "pending"
            )

        total = (
            await self.db.execute(
                select(func.count()).select_from(query.order_by(None).subquery())
            )
        ).scalar_one()

        connections = (
            await self.db.execute(
                query.order_by(Connection.created_at.desc())
                .offset(pagination.offset)
                .limit(pagination.page_size)
            )
        ).scalars().all()

        other_ids = [
            c.addressee_id if c.requester_id == user_id else c.requester_id for c in connections
        ]
        people = {}
        if other_ids:
            rows = (
                await self.db.execute(select(User).where(User.id.in_(other_ids)))
            ).scalars().all()
            people = {u.id: u for u in rows}

        items = []
        for connection in connections:
            outgoing = connection.requester_id == user_id
            other_id = connection.addressee_id if outgoing else connection.requester_id
            person = people.get(other_id)
            if person is None:
                continue
            items.append(
                {
                    "id": connection.id,
                    "status": connection.status,
                    "direction": "outgoing" if outgoing else "incoming",
                    "user": person,
                    "created_at": connection.created_at,
                }
            )

        return {
            "items": items,
            "total": int(total),
            "page": pagination.page,
            "page_size": pagination.page_size,
        }

    async def connection_status(self, viewer_id: UUID, target_id: UUID) -> Optional[str]:
        result = await self.db.execute(
            select(Connection).where(
                or_(
                    (Connection.requester_id == viewer_id) & (Connection.addressee_id == target_id),
                    (Connection.requester_id == target_id) & (Connection.addressee_id == viewer_id),
                )
            )
        )
        connection = result.scalar_one_or_none()
        return connection.status if connection else None

    # -- REPUTATION (delegated) ---------------------------------
    async def add_reputation(
        self,
        user_id: UUID,
        event_type: str,
        points: Optional[int] = None,
        description: str = "",
        context_id: Optional[UUID] = None,
        context_type: Optional[str] = None,
    ) -> None:
        from app.services.reputation_service import ReputationService

        await ReputationService(self.db).award(
            user_id, event_type, points=points, description=description,
            context_id=context_id, context_type=context_type,
        )

    # -- ACCOUNT ------------------------------------------------
    async def deactivate(self, user: User) -> None:
        """Soft-delete: the account stops working but contributions stay attributed."""
        user.is_active = False
        user.allow_ai_matching = False
        await self.db.execute(
            delete(UserSkill).where(UserSkill.user_id == user.id)
            .execution_options(synchronize_session=False)
        )
        from app.models.embedding import AIMatchCache, UserEmbedding

        await self.db.execute(delete(UserEmbedding).where(UserEmbedding.user_id == user.id)
        .execution_options(synchronize_session=False))
        await self.db.execute(delete(AIMatchCache).where(AIMatchCache.user_id == user.id)
        .execution_options(synchronize_session=False))
        await self.db.flush()
