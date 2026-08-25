"""Import all models so SQLAlchemy metadata is populated."""
from app.models.user import (  # noqa: F401
    User, Skill, UserSkill, Interest, UserInterest,
    UserLookingFor, Connection, Badge, UserBadge,
    ReputationEvent, Notification, AuthToken, Review,
)
from app.models.problem import (  # noqa: F401
    Domain, Problem, ProblemSkill, SavedProblem,
    Team, TeamMember, JoinRequest, TeamInvite,
    Milestone, Task, TaskAssignee,
    Note, File, ChatChannel, ChatMessage, MessageReaction,
    Discussion, Comment, CommentVote, Showcase, ShowcaseImage,
)
from app.models.moderation import Report, AuditLog  # noqa: F401
from app.models.embedding import UserEmbedding, ProblemEmbedding, AIMatchCache  # noqa: F401

__all__ = [
    "User", "Skill", "UserSkill", "Interest", "UserInterest", "UserLookingFor",
    "Connection", "Badge", "UserBadge", "ReputationEvent", "Notification",
    "AuthToken", "Review",
    "Domain", "Problem", "ProblemSkill", "SavedProblem", "Team", "TeamMember",
    "JoinRequest", "TeamInvite", "Milestone", "Task", "TaskAssignee", "Note",
    "File", "ChatChannel", "ChatMessage", "MessageReaction", "Discussion",
    "Comment", "CommentVote", "Showcase", "ShowcaseImage",
    "Report", "AuditLog",
    "UserEmbedding", "ProblemEmbedding", "AIMatchCache",
]
