"""
CRUX AI Matching Service (Feature 9)
--------------------------------------------------------------------
Profiles and problems are embedded into a shared vector space, stored in
pgvector, and queried by cosine similarity to produce ranked matches.

    1. Build a text representation of each user / problem.
    2. Encode it into a 384-dim unit vector.
    3. Persist to user_embeddings / problem_embeddings.
    4. Query top-K neighbours through the HNSW cosine index.
    5. Re-rank with attribute overlap (shared interests, complementary skills)
       and explain the score.
    6. Cache the result in ai_match_cache, refreshed nightly.

Two encoders are available:

* `sentence-transformers/all-MiniLM-L6-v2` — real semantics, needs torch.
  Enabled with ENABLE_SEMANTIC_EMBEDDINGS=true and `pip install -e ".[ai]"`.
* A deterministic hashing encoder — no dependencies, no download. Semantically
  weaker, but it keeps the whole matching pipeline exercisable (and deployable
  on small instances) without a 2 GB install.

Whichever encoder is active, the ranking blends vector similarity with explicit
attribute overlap, so matches stay sensible either way.
"""
from __future__ import annotations

import hashlib
import logging
import math
import re
from typing import Dict, List, Optional, Sequence, Set, Tuple
from uuid import UUID

from sqlalchemy import delete, func, inspect as sa_inspect, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.models.embedding import AIMatchCache, ProblemEmbedding, UserEmbedding
from app.models.problem import Problem, ProblemSkill, TeamMember
from app.models.user import User, UserInterest, UserSkill
from app.schemas.problem import MatchOut, MatchReasons, ProblemBrief
from app.schemas.user import UserBrief

logger = logging.getLogger(__name__)

# How much of the final score comes from the vector vs. explicit overlap.
VECTOR_WEIGHT = 0.7
OVERLAP_WEIGHT = 0.3

_model = None
_model_load_failed = False
_TOKEN_RE = re.compile(r"[a-z0-9]+")


# -- ENCODERS ---------------------------------------------------
def _get_model():
    """Load sentence-transformers once, or return None to use the fallback."""
    global _model, _model_load_failed
    if _model is not None or _model_load_failed:
        return _model
    if not settings.ENABLE_SEMANTIC_EMBEDDINGS:
        _model_load_failed = True
        logger.info("Semantic embeddings disabled - using the hashing encoder.")
        return None
    try:
        from sentence_transformers import SentenceTransformer

        logger.info("Loading sentence-transformer model: %s", settings.EMBEDDING_MODEL)
        _model = SentenceTransformer(settings.EMBEDDING_MODEL)
        return _model
    except Exception as exc:
        _model_load_failed = True
        logger.warning(
            "sentence-transformers unavailable (%s). Falling back to the hashing "
            'encoder. Install with: pip install -e ".[ai]"',
            exc,
        )
        return None


def semantic_encoder_active() -> bool:
    return _get_model() is not None


def _hash_encode(text_value: str, dim: int) -> List[float]:
    """
    Deterministic bag-of-features encoder.

    Each token (plus each bigram) is hashed into the vector with a signed
    weight, then the vector is L2-normalised. Documents sharing vocabulary land
    close together, which is enough for the pipeline to produce useful rankings
    without a neural model.
    """
    vector = [0.0] * dim
    tokens = _TOKEN_RE.findall(text_value.lower())
    if not tokens:
        vector[0] = 1.0
        return vector

    features = list(tokens) + [
        f"{a}_{b}" for a, b in zip(tokens, tokens[1:])
    ]

    for feature in features:
        digest = hashlib.blake2b(feature.encode(), digest_size=8).digest()
        index = int.from_bytes(digest[:4], "big") % dim
        sign = 1.0 if digest[4] & 1 else -1.0
        # Sub-linear weighting keeps very common tokens from dominating.
        vector[index] += sign / math.sqrt(len(features))

    norm = math.sqrt(sum(v * v for v in vector))
    if norm == 0:
        vector[0] = 1.0
        return vector
    return [v / norm for v in vector]


def encode(texts: Sequence[str]) -> List[List[float]]:
    """Encode a batch of texts into unit-length vectors."""
    dim = settings.EMBEDDING_DIM
    model = _get_model()
    if model is None:
        return [_hash_encode(t, dim) for t in texts]
    vectors = model.encode(
        list(texts), normalize_embeddings=True, show_progress_bar=False
    )
    return [list(map(float, v)) for v in vectors]


def _cosine(a: Sequence[float], b: Sequence[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


# -- TEXT BUILDERS ----------------------------------------------
def _user_text(user: User) -> str:
    parts = [user.full_name or ""]
    if user.mission_statement:
        parts.append(user.mission_statement)
    if user.bio:
        parts.append(user.bio)
    if user.location:
        parts.append(f"Location: {user.location}")
    skills = [
        f"{us.skill.name} {us.level.value}"
        for us in (user.user_skills or [])
        if us.skill
    ]
    if skills:
        parts.append("Skills: " + ", ".join(skills))
    interests = [ui.interest.name for ui in (user.user_interests or []) if ui.interest]
    if interests:
        parts.append("Interests: " + ", ".join(interests))
    looking = [lf.looking_for.value.replace("_", " ") for lf in (user.looking_for or [])]
    if looking:
        parts.append("Looking for: " + ", ".join(looking))
    return " | ".join(p for p in parts if p)


def _problem_text(problem: Problem) -> str:
    parts = [problem.title or "", problem.description or ""]
    if problem.domain:
        parts.append("Domain: " + problem.domain.name)
    skills = [ps.skill.name for ps in (problem.problem_skills or []) if ps.skill]
    if skills:
        parts.append("Skills needed: " + ", ".join(skills))
    if problem.impact_category:
        parts.append("Impact: " + problem.impact_category.value)
    return " | ".join(p for p in parts if p)


# -- EMBEDDING UPSERTS ------------------------------------------
async def _load_user_for_embedding(db: AsyncSession, user_id: UUID) -> Optional[User]:
    result = await db.execute(
        select(User)
        .where(User.id == user_id)
        .options(
            selectinload(User.user_skills).selectinload(UserSkill.skill),
            selectinload(User.user_interests).selectinload(UserInterest.interest),
            selectinload(User.looking_for),
        )
    )
    return result.scalar_one_or_none()


async def upsert_user_embedding(user: User, db: AsyncSession) -> Optional[UserEmbedding]:
    """(Re)compute and store a user's profile vector. Returns None on failure."""
    try:
        # The caller may pass a partially-loaded User; reload the relationships.
        # Ask the instance state whether they are loaded rather than reading the
        # attribute: touching an unloaded lazy relationship under asyncio raises
        # MissingGreenlet, and hasattr() only swallows AttributeError, so the
        # probe itself fails the very case it exists to detect.
        if "user_skills" in sa_inspect(user).unloaded or user.user_skills is None:
            reloaded = await _load_user_for_embedding(db, user.id)
            if reloaded is not None:
                user = reloaded

        vector = encode([_user_text(user)])[0]
        existing = (
            await db.execute(select(UserEmbedding).where(UserEmbedding.user_id == user.id))
        ).scalar_one_or_none()

        if existing:
            existing.embedding = vector
            existing.model_ver = _model_version()
            return existing

        embedding = UserEmbedding(
            user_id=user.id, embedding=vector, model_ver=_model_version()
        )
        db.add(embedding)
        await db.flush()
        return embedding
    except Exception as exc:
        logger.warning("Could not upsert embedding for user %s: %s", user.id, exc)
        return None


async def upsert_problem_embedding(
    problem: Problem, db: AsyncSession
) -> Optional[ProblemEmbedding]:
    try:
        vector = encode([_problem_text(problem)])[0]
        existing = (
            await db.execute(
                select(ProblemEmbedding).where(ProblemEmbedding.problem_id == problem.id)
            )
        ).scalar_one_or_none()

        if existing:
            existing.embedding = vector
            existing.model_ver = _model_version()
            return existing

        embedding = ProblemEmbedding(
            problem_id=problem.id, embedding=vector, model_ver=_model_version()
        )
        db.add(embedding)
        await db.flush()
        return embedding
    except Exception as exc:
        logger.warning("Could not upsert embedding for problem %s: %s", problem.id, exc)
        return None


def _model_version() -> str:
    return settings.EMBEDDING_MODEL if semantic_encoder_active() else "hash-v1"


# -- SCORING HELPERS --------------------------------------------
def _jaccard(a: Set[str], b: Set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _blend(vector_score: float, overlap_score: float) -> float:
    blended = VECTOR_WEIGHT * vector_score + OVERLAP_WEIGHT * overlap_score
    return round(max(0.0, min(1.0, blended)), 4)


class MatchingService:
    def __init__(self, db: AsyncSession):
        self.db = db

    # -- PUBLIC API ---------------------------------------------
    async def get_problem_matches_for_user(
        self, user: User, top_k: int = 10
    ) -> List[MatchOut]:
        """Top-K problems ranked against the user's profile vector."""
        vector = await self._user_vector(user)
        if vector is None:
            return await self._fallback_problem_matches(user, top_k)

        candidates = await self._nearest_problems(vector, top_k * 3, exclude_user=user.id)
        if not candidates:
            return await self._fallback_problem_matches(user, top_k)

        problems = await self._load_problems([pid for pid, _ in candidates])
        scores = dict(candidates)

        user_interests = self._interest_names(user)
        user_skills = self._skill_names(user)

        matches: List[MatchOut] = []
        for problem in problems:
            problem_skills = {ps.skill.name for ps in (problem.problem_skills or []) if ps.skill}
            domain = {problem.domain.name} if problem.domain else set()
            overlap = max(
                _jaccard(user_skills, problem_skills),
                _jaccard(user_interests, domain | problem_skills),
            )
            reasons = MatchReasons(
                shared_interests=sorted(user_interests & (domain | problem_skills)),
                skills_you_have=sorted(user_skills & problem_skills),
                skills_you_could_learn=sorted(problem_skills - user_skills)[:4],
                summary=self._explain_problem(user_skills, problem_skills, domain, user_interests),
            )
            matches.append(
                MatchOut(
                    match_score=_blend(scores.get(problem.id, 0.0), overlap),
                    match_reasons=reasons,
                    problem=ProblemBrief.model_validate(problem),
                )
            )

        matches.sort(key=lambda m: m.match_score, reverse=True)
        return matches[:top_k]

    async def get_user_matches_for_user(self, user: User, top_k: int = 10) -> List[MatchOut]:
        """Top-K collaborator matches for the given user."""
        vector = await self._user_vector(user)
        if vector is None:
            return await self._fallback_user_matches(user, top_k)

        candidates = await self._nearest_users(vector, top_k * 3, exclude=user.id)
        if not candidates:
            return await self._fallback_user_matches(user, top_k)

        people = await self._load_users([uid for uid, _ in candidates])
        scores = dict(candidates)

        user_interests = self._interest_names(user)
        user_skills = self._skill_names(user)

        matches: List[MatchOut] = []
        for other in people:
            other_interests = self._interest_names(other)
            other_skills = self._skill_names(other)
            overlap = max(
                _jaccard(user_interests, other_interests),
                _jaccard(user_skills, other_skills) * 0.5,
            )
            reasons = MatchReasons(
                shared_interests=sorted(user_interests & other_interests),
                complementary_skills=sorted(other_skills - user_skills)[:5],
                your_skills_they_need=sorted(user_skills - other_skills)[:5],
                summary=self._explain_person(
                    user_interests & other_interests, other_skills - user_skills
                ),
            )
            matches.append(
                MatchOut(
                    match_score=_blend(scores.get(other.id, 0.0), overlap),
                    match_reasons=reasons,
                    user=UserBrief.model_validate(other),
                )
            )

        matches.sort(key=lambda m: m.match_score, reverse=True)
        return matches[:top_k]

    async def get_team_recommendations(self, user: User, top_k: int = 10) -> List[dict]:
        """
        Teams worth joining: recruiting teams on the problems that match this
        user, ranked by the problem's match score and how much room is left.

        Returned as dicts rather than MatchOut because the useful unit here is
        the team, with the problem match carried alongside as the reason.
        """
        from app.models.problem import Team, TeamMember

        problem_matches = await self.get_problem_matches_for_user(user, top_k=top_k * 2)
        if not problem_matches:
            return []

        scores = {m.problem.id: m for m in problem_matches if m.problem}
        if not scores:
            return []

        # Teams the user already belongs to are not recommendations.
        my_team_ids = set(
            (
                await self.db.execute(
                    select(TeamMember.team_id).where(TeamMember.user_id == user.id)
                )
            ).scalars().all()
        )

        teams = (
            await self.db.execute(
                select(Team)
                .where(
                    Team.problem_id.in_(list(scores)),
                    Team.is_active.is_(True),
                    Team.is_recruiting.is_(True),
                )
                .options(selectinload(Team.members).selectinload(TeamMember.user))
            )
        ).scalars().unique().all()

        recommendations = []
        for team in teams:
            if team.id in my_team_ids:
                continue
            member_count = len(team.members or [])
            if member_count >= team.max_size:
                continue

            match = scores[team.problem_id]
            team.member_count = member_count
            # A team with room to spare is a slightly better recommendation
            # than one with a single seat left.
            headroom = (team.max_size - member_count) / team.max_size
            recommendations.append(
                {
                    "team": team,
                    "problem": match.problem,
                    "match_score": round(
                        min(1.0, match.match_score * (0.85 + 0.15 * headroom)), 4
                    ),
                    "match_reasons": match.match_reasons,
                    "open_seats": team.max_size - member_count,
                }
            )

        recommendations.sort(key=lambda entry: entry["match_score"], reverse=True)
        return recommendations[:top_k]

    async def get_user_matches_for_problem(
        self, problem: Problem, top_k: int = 10
    ) -> List[MatchOut]:
        """Problem -> People: who should be invited to work on this problem."""
        embedding = (
            await self.db.execute(
                select(ProblemEmbedding).where(ProblemEmbedding.problem_id == problem.id)
            )
        ).scalar_one_or_none()
        if embedding is None:
            embedding = await upsert_problem_embedding(problem, self.db)
        if embedding is None:
            return []

        vector = list(embedding.embedding)
        candidates = await self._nearest_users(vector, top_k * 3, exclude=problem.created_by)
        if not candidates:
            return []

        people = await self._load_users([uid for uid, _ in candidates])
        scores = dict(candidates)
        problem_skills = {ps.skill.name for ps in (problem.problem_skills or []) if ps.skill}
        domain = {problem.domain.name} if problem.domain else set()

        matches: List[MatchOut] = []
        for person in people:
            person_skills = self._skill_names(person)
            person_interests = self._interest_names(person)
            overlap = max(
                _jaccard(person_skills, problem_skills),
                _jaccard(person_interests, domain),
            )
            reasons = MatchReasons(
                shared_interests=sorted(person_interests & domain),
                skills_you_have=sorted(person_skills & problem_skills),
                summary=self._explain_person(person_interests & domain, person_skills & problem_skills),
            )
            matches.append(
                MatchOut(
                    match_score=_blend(scores.get(person.id, 0.0), overlap),
                    match_reasons=reasons,
                    user=UserBrief.model_validate(person),
                )
            )

        matches.sort(key=lambda m: m.match_score, reverse=True)
        return matches[:top_k]

    # -- CACHE --------------------------------------------------
    async def refresh_cache_for_user(self, user: User) -> None:
        """Recompute and store this user's cached matches."""
        try:
            problem_matches = await self.get_problem_matches_for_user(
                user, top_k=settings.TOP_K_MATCHES
            )
            user_matches = await self.get_user_matches_for_user(
                user, top_k=settings.TOP_K_MATCHES
            )
        except Exception as exc:
            logger.warning("Match refresh failed for user %s: %s", user.id, exc)
            return

        await self.db.execute(delete(AIMatchCache).where(AIMatchCache.user_id == user.id)
        .execution_options(synchronize_session=False))

        for match in problem_matches:
            if match.problem is None:
                continue
            self.db.add(
                AIMatchCache(
                    user_id=user.id,
                    matched_problem_id=match.problem.id,
                    match_score=match.match_score,
                    match_reasons=match.match_reasons.model_dump() if match.match_reasons else None,
                )
            )
        for match in user_matches:
            if match.user is None:
                continue
            self.db.add(
                AIMatchCache(
                    user_id=user.id,
                    matched_user_id=match.user.id,
                    match_score=match.match_score,
                    match_reasons=match.match_reasons.model_dump() if match.match_reasons else None,
                )
            )
        await self.db.flush()

    async def get_cached_matches(self, user_id: UUID) -> List[MatchOut]:
        """Read pre-computed matches, hydrating the referenced rows."""
        rows = (
            await self.db.execute(
                select(AIMatchCache)
                .where(AIMatchCache.user_id == user_id)
                .order_by(AIMatchCache.match_score.desc())
                .limit(settings.TOP_K_MATCHES)
            )
        ).scalars().all()
        if not rows:
            return []

        problem_ids = [r.matched_problem_id for r in rows if r.matched_problem_id]
        user_ids = [r.matched_user_id for r in rows if r.matched_user_id]

        problems = {p.id: p for p in await self._load_problems(problem_ids)}
        people = {u.id: u for u in await self._load_users(user_ids)}

        matches: List[MatchOut] = []
        for row in rows:
            reasons = MatchReasons(**row.match_reasons) if row.match_reasons else None
            if row.matched_problem_id and row.matched_problem_id in problems:
                matches.append(
                    MatchOut(
                        match_score=row.match_score,
                        match_reasons=reasons,
                        problem=ProblemBrief.model_validate(problems[row.matched_problem_id]),
                    )
                )
            elif row.matched_user_id and row.matched_user_id in people:
                matches.append(
                    MatchOut(
                        match_score=row.match_score,
                        match_reasons=reasons,
                        user=UserBrief.model_validate(people[row.matched_user_id]),
                    )
                )
        return matches

    # -- INTERNALS ----------------------------------------------
    async def _user_vector(self, user: User) -> Optional[List[float]]:
        existing = (
            await self.db.execute(select(UserEmbedding).where(UserEmbedding.user_id == user.id))
        ).scalar_one_or_none()
        if existing is None:
            existing = await upsert_user_embedding(user, self.db)
        return list(existing.embedding) if existing is not None else None

    # Kept as module-level SQL so the pgvector operators stay readable.
    _PROBLEM_KNN_SQL = text(
        """
        SELECT pe.problem_id,
               1 - (pe.embedding <=> CAST(:vec AS vector)) AS score
        FROM   problem_embeddings pe
        JOIN   problems p ON p.id = pe.problem_id
        WHERE  p.is_published = TRUE
          AND  p.is_flagged = FALSE
          AND  p.status IN ('open', 'forming')
          AND  (CAST(:uid AS uuid) IS NULL
                OR p.created_by IS DISTINCT FROM CAST(:uid AS uuid))
        ORDER  BY pe.embedding <=> CAST(:vec AS vector)
        LIMIT  :k
        """
    )

    _USER_KNN_SQL = text(
        """
        SELECT ue.user_id,
               1 - (ue.embedding <=> CAST(:vec AS vector)) AS score
        FROM   user_embeddings ue
        JOIN   users u ON u.id = ue.user_id
        WHERE  u.is_active = TRUE
          AND  u.is_suspended = FALSE
          AND  u.allow_ai_matching = TRUE
          AND  u.profile_visibility <> 'private'
          AND  (CAST(:uid AS uuid) IS NULL
                OR ue.user_id <> CAST(:uid AS uuid))
        ORDER  BY ue.embedding <=> CAST(:vec AS vector)
        LIMIT  :k
        """
    )

    async def _knn(self, statement, params: dict) -> Optional[List[Tuple[UUID, float]]]:
        """
        Run a pgvector KNN query inside a SAVEPOINT.

        Without the savepoint a failure (extension missing, bad cast) would abort
        the whole transaction, and every later statement in the request would
        fail with "current transaction is aborted". Returns None if the query
        could not run, so the caller can fall back to Python scoring.
        """
        try:
            async with self.db.begin_nested():
                rows = await self.db.execute(statement, params)
                return [(row[0], float(row[1])) for row in rows.fetchall()]
        except Exception as exc:
            logger.warning("pgvector search unavailable (%s); scoring in Python", exc)
            return None

    async def _nearest_problems(
        self, vector: List[float], limit: int, exclude_user: Optional[UUID] = None
    ) -> List[Tuple[UUID, float]]:
        """Cosine-nearest published, recruiting problems."""
        result = await self._knn(
            self._PROBLEM_KNN_SQL,
            {
                "vec": _vector_literal(vector),
                "uid": str(exclude_user) if exclude_user else None,
                "k": limit,
            },
        )
        if result is None:
            return await self._python_nearest_problems(vector, limit, exclude_user)
        return result

    async def _nearest_users(
        self, vector: List[float], limit: int, exclude: Optional[UUID] = None
    ) -> List[Tuple[UUID, float]]:
        result = await self._knn(
            self._USER_KNN_SQL,
            {
                "vec": _vector_literal(vector),
                "uid": str(exclude) if exclude else None,
                "k": limit,
            },
        )
        if result is None:
            return await self._python_nearest_users(vector, limit, exclude)
        return result

    async def _python_nearest_problems(
        self, vector: List[float], limit: int, exclude_user: Optional[UUID]
    ) -> List[Tuple[UUID, float]]:
        """Cosine scoring in Python — used when pgvector is unavailable."""
        rows = (
            await self.db.execute(
                select(ProblemEmbedding.problem_id, ProblemEmbedding.embedding)
                .join(Problem, Problem.id == ProblemEmbedding.problem_id)
                .where(
                    Problem.is_published.is_(True),
                    Problem.status.in_(["open", "forming"]),
                )
                .limit(2000)
            )
        ).all()
        scored = [
            (pid, _cosine(vector, list(emb)))
            for pid, emb in rows
            if exclude_user is None or pid != exclude_user
        ]
        scored.sort(key=lambda pair: pair[1], reverse=True)
        return scored[:limit]

    async def _python_nearest_users(
        self, vector: List[float], limit: int, exclude: Optional[UUID]
    ) -> List[Tuple[UUID, float]]:
        rows = (
            await self.db.execute(
                select(UserEmbedding.user_id, UserEmbedding.embedding)
                .join(User, User.id == UserEmbedding.user_id)
                .where(
                    User.is_active.is_(True),
                    User.is_suspended.is_(False),
                    User.allow_ai_matching.is_(True),
                )
                .limit(2000)
            )
        ).all()
        scored = [
            (uid, _cosine(vector, list(emb)))
            for uid, emb in rows
            if exclude is None or uid != exclude
        ]
        scored.sort(key=lambda pair: pair[1], reverse=True)
        return scored[:limit]

    async def _fallback_problem_matches(self, user: User, top_k: int) -> List[MatchOut]:
        """
        No embeddings at all (e.g. pgvector missing): rank by attribute overlap
        so the feature still returns something useful.
        """
        skill_ids = {us.skill_id for us in (user.user_skills or [])}
        query = (
            select(Problem)
            .where(
                Problem.is_published.is_(True),
                Problem.is_flagged.is_(False),
                Problem.status.in_(["open", "forming"]),
            )
            .options(
                selectinload(Problem.domain),
                selectinload(Problem.author),
                selectinload(Problem.problem_skills).selectinload(ProblemSkill.skill),
            )
            .order_by(Problem.created_at.desc())
            .limit(200)
        )
        problems = (await self.db.execute(query)).scalars().unique().all()

        user_skills = self._skill_names(user)
        user_interests = self._interest_names(user)

        matches: List[MatchOut] = []
        for problem in problems:
            if problem.created_by == user.id:
                continue
            problem_skills = {ps.skill.name for ps in (problem.problem_skills or []) if ps.skill}
            domain = {problem.domain.name} if problem.domain else set()
            overlap = max(
                _jaccard(user_skills, problem_skills),
                _jaccard(user_interests, domain | problem_skills),
            )
            if overlap <= 0 and skill_ids:
                continue
            matches.append(
                MatchOut(
                    match_score=round(min(1.0, overlap), 4),
                    match_reasons=MatchReasons(
                        shared_interests=sorted(user_interests & (domain | problem_skills)),
                        skills_you_have=sorted(user_skills & problem_skills),
                        skills_you_could_learn=sorted(problem_skills - user_skills)[:4],
                        summary="Ranked by skill and interest overlap.",
                    ),
                    problem=ProblemBrief.model_validate(problem),
                )
            )
        matches.sort(key=lambda m: m.match_score, reverse=True)
        return matches[:top_k]

    async def _fallback_user_matches(self, user: User, top_k: int) -> List[MatchOut]:
        people = (
            await self.db.execute(
                select(User)
                .where(
                    User.id != user.id,
                    User.is_active.is_(True),
                    User.is_suspended.is_(False),
                    User.allow_ai_matching.is_(True),
                    User.profile_visibility != "private",
                )
                .options(
                    selectinload(User.user_skills).selectinload(UserSkill.skill),
                    selectinload(User.user_interests).selectinload(UserInterest.interest),
                )
                .limit(200)
            )
        ).scalars().unique().all()

        user_skills = self._skill_names(user)
        user_interests = self._interest_names(user)

        matches: List[MatchOut] = []
        for other in people:
            other_skills = self._skill_names(other)
            other_interests = self._interest_names(other)
            overlap = max(
                _jaccard(user_interests, other_interests),
                _jaccard(user_skills, other_skills) * 0.5,
            )
            matches.append(
                MatchOut(
                    match_score=round(min(1.0, overlap), 4),
                    match_reasons=MatchReasons(
                        shared_interests=sorted(user_interests & other_interests),
                        complementary_skills=sorted(other_skills - user_skills)[:5],
                        summary="Ranked by skill and interest overlap.",
                    ),
                    user=UserBrief.model_validate(other),
                )
            )
        matches.sort(key=lambda m: m.match_score, reverse=True)
        return matches[:top_k]

    async def _load_problems(self, ids: Sequence[UUID]) -> List[Problem]:
        if not ids:
            return []
        result = await self.db.execute(
            select(Problem)
            .where(Problem.id.in_(list(ids)))
            .options(
                selectinload(Problem.domain),
                selectinload(Problem.author),
                selectinload(Problem.problem_skills).selectinload(ProblemSkill.skill),
            )
        )
        problems = list(result.scalars().unique().all())
        await self._attach_problem_counts(problems)
        return problems

    async def _attach_problem_counts(self, problems: List[Problem]) -> None:
        if not problems:
            return
        from app.models.problem import Team

        ids = [p.id for p in problems]
        rows = (
            await self.db.execute(
                select(Team.problem_id, func.count(func.distinct(Team.id)), func.count(TeamMember.id))
                .outerjoin(TeamMember, TeamMember.team_id == Team.id)
                .where(Team.problem_id.in_(ids), Team.is_active.is_(True))
                .group_by(Team.problem_id)
            )
        ).all()
        counts = {pid: (int(teams), int(members)) for pid, teams, members in rows}
        for problem in problems:
            teams, members = counts.get(problem.id, (0, 0))
            problem.team_count = teams
            problem.member_count = members

    async def _load_users(self, ids: Sequence[UUID]) -> List[User]:
        if not ids:
            return []
        result = await self.db.execute(
            select(User)
            .where(User.id.in_(list(ids)))
            .options(
                selectinload(User.user_skills).selectinload(UserSkill.skill),
                selectinload(User.user_interests).selectinload(UserInterest.interest),
            )
        )
        return list(result.scalars().unique().all())

    @staticmethod
    def _skill_names(user: User) -> Set[str]:
        return {us.skill.name for us in (user.user_skills or []) if us.skill}

    @staticmethod
    def _interest_names(user: User) -> Set[str]:
        return {ui.interest.name for ui in (user.user_interests or []) if ui.interest}

    @staticmethod
    def _explain_problem(
        user_skills: Set[str], problem_skills: Set[str], domain: Set[str], interests: Set[str]
    ) -> str:
        shared_skills = user_skills & problem_skills
        shared_domain = interests & domain
        if shared_skills and shared_domain:
            return (
                f"You bring {', '.join(sorted(shared_skills)[:2])} to a "
                f"{', '.join(sorted(shared_domain))} problem you care about."
            )
        if shared_skills:
            return f"Your {', '.join(sorted(shared_skills)[:2])} experience is exactly what this needs."
        if shared_domain:
            return f"This sits in {', '.join(sorted(shared_domain))}, one of your stated interests."
        return "Semantically close to your mission statement and profile."

    @staticmethod
    def _explain_person(shared_interests: Set[str], complementary: Set[str]) -> str:
        if shared_interests and complementary:
            return (
                f"You both care about {', '.join(sorted(shared_interests)[:2])}, and they add "
                f"{', '.join(sorted(complementary)[:2])} to your toolkit."
            )
        if shared_interests:
            return f"Shared interest in {', '.join(sorted(shared_interests)[:2])}."
        if complementary:
            return f"Complementary skills: {', '.join(sorted(complementary)[:3])}."
        return "Similar profile direction."


def _vector_literal(vector: Sequence[float]) -> str:
    """pgvector accepts a bracketed, comma-separated literal."""
    return "[" + ",".join(f"{v:.6f}" for v in vector) + "]"


# -- NIGHTLY BATCH REFRESH --------------------------------------
async def refresh_all_embeddings(db: AsyncSession) -> Dict[str, int]:
    """Re-embed active users and published problems, then rebuild match caches."""
    logger.info("Starting nightly embedding refresh...")

    users = (
        await db.execute(
            select(User)
            .where(User.is_active.is_(True), User.allow_ai_matching.is_(True))
            .options(
                selectinload(User.user_skills).selectinload(UserSkill.skill),
                selectinload(User.user_interests).selectinload(UserInterest.interest),
                selectinload(User.looking_for),
            )
        )
    ).scalars().unique().all()

    for user in users:
        await upsert_user_embedding(user, db)

    problems = (
        await db.execute(
            select(Problem)
            .where(Problem.is_published.is_(True))
            .options(
                selectinload(Problem.domain),
                selectinload(Problem.problem_skills).selectinload(ProblemSkill.skill),
            )
        )
    ).scalars().unique().all()

    for problem in problems:
        await upsert_problem_embedding(problem, db)

    await db.commit()

    service = MatchingService(db)
    for user in users:
        try:
            await service.refresh_cache_for_user(user)
        except Exception as exc:
            logger.warning("Failed to refresh cache for user %s: %s", user.id, exc)
    await db.commit()

    logger.info(
        "Nightly embedding refresh complete: %d users, %d problems.", len(users), len(problems)
    )
    return {"users": len(users), "problems": len(problems)}
