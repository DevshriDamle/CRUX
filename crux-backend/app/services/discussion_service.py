"""
CRUX — Discussion Service (Feature 6).

Discussions hang off a Problem, never off a user feed. Each thread carries a
category (idea / feedback / resource / question / general) so a problem page
stays organised as it grows.
"""
from __future__ import annotations

import logging
import re
from typing import List, Optional
from uuid import UUID

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.models.problem import Comment, CommentVote, Discussion, Problem
from app.models.user import User
from app.schemas.problem import (
    CreateCommentRequest, CreateDiscussionRequest, UpdateCommentRequest,
    UpdateDiscussionRequest,
)

logger = logging.getLogger(__name__)

MENTION_RE = re.compile(r"@([a-z0-9_]{3,30})", re.IGNORECASE)
MAX_COMMENT_DEPTH = 3


class DiscussionService:
    def __init__(self, db: AsyncSession):
        self.db = db

    # -- DISCUSSIONS --------------------------------------------
    async def list_for_problem(
        self,
        problem_id: UUID,
        pagination,
        category: Optional[str] = None,
    ) -> tuple[List[Discussion], int]:
        query = select(Discussion).where(Discussion.problem_id == problem_id)
        if category:
            query = query.where(Discussion.category == category)

        total = (
            await self.db.execute(
                select(func.count()).select_from(query.order_by(None).subquery())
            )
        ).scalar_one()

        result = await self.db.execute(
            query.options(selectinload(Discussion.author))
            .order_by(Discussion.is_pinned.desc(), Discussion.updated_at.desc())
            .offset(pagination.offset)
            .limit(pagination.page_size)
        )
        discussions = list(result.scalars().unique().all())
        await self.attach_comment_counts(discussions)
        return discussions, int(total)

    async def attach_comment_counts(self, discussions: List[Discussion]) -> None:
        if not discussions:
            return
        ids = [d.id for d in discussions]
        rows = (
            await self.db.execute(
                select(
                    Comment.discussion_id,
                    func.count(Comment.id),
                    func.max(Comment.created_at),
                )
                .where(Comment.discussion_id.in_(ids), Comment.is_deleted.is_(False))
                .group_by(Comment.discussion_id)
            )
        ).all()
        counts = {did: (int(count), last) for did, count, last in rows}
        for discussion in discussions:
            count, last = counts.get(discussion.id, (0, None))
            discussion.comment_count = count
            discussion.last_activity_at = last or discussion.created_at

    async def get(self, discussion_id: UUID) -> Optional[Discussion]:
        result = await self.db.execute(
            select(Discussion)
            .where(Discussion.id == discussion_id)
            .options(selectinload(Discussion.author))
        )
        return result.scalar_one_or_none()

    async def create(
        self, problem_id: UUID, data: CreateDiscussionRequest, author: User
    ) -> Discussion:
        problem = (
            await self.db.execute(
                select(Problem).where(Problem.id == problem_id, Problem.is_published.is_(True))
            )
        ).scalar_one_or_none()
        if problem is None:
            raise NotFoundError("Problem")

        discussion = Discussion(
            problem_id=problem_id,
            created_by=author.id,
            title=data.title.strip(),
            category=data.category,
        )
        self.db.add(discussion)
        await self.db.flush()

        # An opening post is just the first comment on the thread.
        if data.body and data.body.strip():
            self.db.add(
                Comment(
                    discussion_id=discussion.id,
                    author_id=author.id,
                    body=data.body.strip(),
                )
            )

        from app.services.reputation_service import ReputationService

        await ReputationService(self.db).award(
            author.id, "discussion_started",
            description=f"Started discussion: {discussion.title}",
            context_id=discussion.id, context_type="discussion",
        )

        # Tell the problem author someone is engaging with their problem.
        if problem.created_by and problem.created_by != author.id:
            from app.services.notification_service import DISCUSSION_REPLY, NotificationService

            await NotificationService(self.db).send(
                user_id=problem.created_by,
                notif_type=DISCUSSION_REPLY,
                title=f"{author.full_name} started a discussion on {problem.title}",
                body=discussion.title,
                action_url=f"/dashboard/problems/{problem.slug}/discussions/{discussion.id}",
            )

        await self.db.flush()
        return await self.get(discussion.id)

    async def update(
        self, discussion_id: UUID, data: UpdateDiscussionRequest, actor: User
    ) -> Discussion:
        discussion = await self.get(discussion_id)
        if discussion is None:
            raise NotFoundError("Discussion")

        payload = data.model_dump(exclude_unset=True)
        is_staff = actor.role.value in ("admin", "moderator")

        # Pinning and locking are moderation actions, not author privileges.
        if ("is_pinned" in payload or "is_locked" in payload) and not is_staff:
            problem_author = (
                await self.db.execute(
                    select(Problem.created_by).where(Problem.id == discussion.problem_id)
                )
            ).scalar_one_or_none()
            if problem_author != actor.id:
                raise ForbiddenError("Only the problem author or a moderator can do that")

        editable_fields = {"title", "category"}
        if discussion.created_by != actor.id and not is_staff:
            if editable_fields & payload.keys():
                raise ForbiddenError("Only the author can edit this discussion")

        for field, value in payload.items():
            setattr(discussion, field, value)
        await self.db.flush()
        return discussion

    async def delete(self, discussion_id: UUID, actor: User) -> None:
        discussion = await self.get(discussion_id)
        if discussion is None:
            raise NotFoundError("Discussion")
        if discussion.created_by != actor.id and actor.role.value not in ("admin", "moderator"):
            raise ForbiddenError("Only the author or a moderator can delete this discussion")
        await self.db.delete(discussion)
        await self.db.flush()

    async def increment_views(self, discussion_id: UUID) -> None:
        await self.db.execute(
            update(Discussion)
            .where(Discussion.id == discussion_id)
            .values(view_count=Discussion.view_count + 1)
            .execution_options(synchronize_session=False)
        )

    # -- COMMENTS -----------------------------------------------
    async def list_comments(
        self, discussion_id: UUID, viewer: Optional[User] = None
    ) -> List[Comment]:
        """Return the thread as a nested tree, oldest first."""
        result = await self.db.execute(
            select(Comment)
            .where(Comment.discussion_id == discussion_id)
            .options(selectinload(Comment.author))
            .order_by(Comment.created_at.asc())
        )
        comments = list(result.scalars().unique().all())

        voted: set = set()
        if viewer is not None and comments:
            voted = set(
                (
                    await self.db.execute(
                        select(CommentVote.comment_id).where(
                            CommentVote.user_id == viewer.id,
                            CommentVote.comment_id.in_([c.id for c in comments]),
                        )
                    )
                ).scalars().all()
            )

        by_id: dict = {}
        roots: List[Comment] = []
        for comment in comments:
            comment.has_upvoted = comment.id in voted
            comment.replies_list = []
            by_id[comment.id] = comment

        for comment in comments:
            parent = by_id.get(comment.parent_id) if comment.parent_id else None
            if parent is not None:
                parent.replies_list.append(comment)
            else:
                roots.append(comment)
        return roots

    async def add_comment(
        self, discussion_id: UUID, data: CreateCommentRequest, author: User
    ) -> Comment:
        discussion = await self.get(discussion_id)
        if discussion is None:
            raise NotFoundError("Discussion")
        if discussion.is_locked:
            raise ForbiddenError("This discussion is locked")

        parent: Optional[Comment] = None
        if data.parent_id is not None:
            parent = (
                await self.db.execute(
                    select(Comment).where(
                        Comment.id == data.parent_id,
                        Comment.discussion_id == discussion_id,
                    )
                )
            ).scalar_one_or_none()
            if parent is None:
                raise BadRequestError("You can only reply to a comment in this discussion")
            if await self._depth_of(parent) >= MAX_COMMENT_DEPTH:
                raise BadRequestError("Replies are limited to three levels deep")

        comment = Comment(
            discussion_id=discussion_id,
            parent_id=data.parent_id,
            author_id=author.id,
            body=data.body.strip(),
        )
        self.db.add(comment)
        # Bump the thread so it sorts to the top of the problem's discussion list.
        discussion.updated_at = func.now()
        await self.db.flush()

        from app.services.reputation_service import ReputationService

        await ReputationService(self.db).award(
            author.id, "comment_posted",
            description="Posted a comment",
            context_id=comment.id, context_type="comment",
        )

        await self._notify_participants(discussion, comment, parent, author)

        result = await self.db.execute(
            select(Comment).where(Comment.id == comment.id).options(selectinload(Comment.author))
        )
        created = result.scalar_one()
        created.has_upvoted = False
        created.replies_list = []
        return created

    async def _depth_of(self, comment: Comment) -> int:
        depth = 1
        current = comment
        while current.parent_id is not None and depth < MAX_COMMENT_DEPTH + 1:
            current = (
                await self.db.execute(select(Comment).where(Comment.id == current.parent_id))
            ).scalar_one_or_none()
            if current is None:
                break
            depth += 1
        return depth

    async def update_comment(
        self, comment_id: UUID, data: UpdateCommentRequest, actor: User
    ) -> Comment:
        comment = (
            await self.db.execute(
                select(Comment).where(Comment.id == comment_id).options(selectinload(Comment.author))
            )
        ).scalar_one_or_none()
        if comment is None or comment.is_deleted:
            raise NotFoundError("Comment")
        if comment.author_id != actor.id:
            raise ForbiddenError("You can only edit your own comments")

        comment.body = data.body.strip()
        await self.db.flush()
        comment.has_upvoted = False
        comment.replies_list = []
        return comment

    async def delete_comment(self, comment_id: UUID, actor: User) -> None:
        """Soft-delete so replies keep their place in the thread."""
        comment = (
            await self.db.execute(select(Comment).where(Comment.id == comment_id))
        ).scalar_one_or_none()
        if comment is None:
            raise NotFoundError("Comment")
        if comment.author_id != actor.id and actor.role.value not in ("admin", "moderator"):
            raise ForbiddenError("You can only delete your own comments")

        comment.is_deleted = True
        comment.body = "[deleted]"
        await self.db.flush()

    async def toggle_upvote(self, comment_id: UUID, actor: User) -> dict:
        comment = (
            await self.db.execute(select(Comment).where(Comment.id == comment_id))
        ).scalar_one_or_none()
        if comment is None or comment.is_deleted:
            raise NotFoundError("Comment")
        if comment.author_id == actor.id:
            raise BadRequestError("You cannot upvote your own comment")

        existing = (
            await self.db.execute(
                select(CommentVote).where(
                    CommentVote.comment_id == comment_id, CommentVote.user_id == actor.id
                )
            )
        ).scalar_one_or_none()

        if existing is not None:
            await self.db.delete(existing)
            comment.upvotes = max(0, comment.upvotes - 1)
            await self.db.flush()
            return {"upvoted": False, "upvotes": comment.upvotes}

        self.db.add(CommentVote(comment_id=comment_id, user_id=actor.id))
        comment.upvotes += 1
        await self.db.flush()

        if comment.author_id:
            from app.services.reputation_service import ReputationService

            await ReputationService(self.db).award(
                comment.author_id, "comment_upvoted",
                description="A comment of yours was upvoted",
                context_id=comment.id, context_type="comment",
            )
        return {"upvoted": True, "upvotes": comment.upvotes}

    # -- NOTIFICATIONS ------------------------------------------
    async def _notify_participants(
        self,
        discussion: Discussion,
        comment: Comment,
        parent: Optional[Comment],
        author: User,
    ) -> None:
        from app.services.notification_service import (
            COMMENT_MENTION, COMMENT_REPLY, DISCUSSION_REPLY, NotificationService,
        )

        notifier = NotificationService(self.db)
        problem_slug = (
            await self.db.execute(
                select(Problem.slug).where(Problem.id == discussion.problem_id)
            )
        ).scalar_one_or_none()
        url = f"/dashboard/problems/{problem_slug}/discussions/{discussion.id}"
        preview = comment.body[:160]
        already_notified = {author.id}

        # 1. @mentions win - they are the most direct signal.
        usernames = {m.lower() for m in MENTION_RE.findall(comment.body)}
        if usernames:
            rows = (
                await self.db.execute(
                    select(User.id).where(
                        func.lower(User.username).in_(usernames), User.id != author.id
                    )
                )
            ).scalars().all()
            for user_id in rows:
                await notifier.send(
                    user_id=user_id,
                    notif_type=COMMENT_MENTION,
                    title=f"{author.full_name} mentioned you in {discussion.title}",
                    body=preview,
                    action_url=url,
                )
                already_notified.add(user_id)

        # 2. The person being replied to.
        if parent is not None and parent.author_id and parent.author_id not in already_notified:
            await notifier.send(
                user_id=parent.author_id,
                notif_type=COMMENT_REPLY,
                title=f"{author.full_name} replied to your comment",
                body=preview,
                action_url=url,
            )
            already_notified.add(parent.author_id)

        # 3. The thread starter.
        if discussion.created_by and discussion.created_by not in already_notified:
            await notifier.send(
                user_id=discussion.created_by,
                notif_type=DISCUSSION_REPLY,
                title=f"New comment on {discussion.title}",
                body=preview,
                action_url=url,
            )
