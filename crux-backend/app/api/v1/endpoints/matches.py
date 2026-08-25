"""CRUX API — AI Matching (Feature 9)."""
from typing import List

from fastapi import APIRouter, Query

from app.core.dependencies import CurrentUser, DBSession
from app.schemas.common import Message
from app.schemas.problem import MatchOut, TeamRecommendation
from app.services.matching_service import (
    MatchingService, semantic_encoder_active, upsert_user_embedding,
)

router = APIRouter(prefix="/matches", tags=["AI Matches"])


@router.get("/problems", response_model=List[MatchOut])
async def get_problem_matches(
    current_user: CurrentUser, db: DBSession, top_k: int = Query(10, ge=1, le=50)
):
    """User -> Problem: top-K problems ranked against your profile vector."""
    return await MatchingService(db).get_problem_matches_for_user(current_user, top_k)


@router.get("/users", response_model=List[MatchOut])
async def get_user_matches(
    current_user: CurrentUser, db: DBSession, top_k: int = Query(10, ge=1, le=50)
):
    """User -> User: top-K collaborator matches."""
    return await MatchingService(db).get_user_matches_for_user(current_user, top_k)


@router.get("/teams", response_model=List[TeamRecommendation])
async def get_team_recommendations(
    current_user: CurrentUser, db: DBSession, top_k: int = Query(10, ge=1, le=50)
):
    """Recruiting teams working on problems that match your profile."""
    return await MatchingService(db).get_team_recommendations(current_user, top_k)


@router.get("/cached", response_model=List[MatchOut])
async def get_cached_matches(current_user: CurrentUser, db: DBSession):
    """Pre-computed matches (fast path, refreshed nightly)."""
    return await MatchingService(db).get_cached_matches(current_user.id)


@router.post("/refresh", response_model=Message)
async def refresh_matches(current_user: CurrentUser, db: DBSession):
    """Re-embed your profile and rebuild your match cache."""
    await upsert_user_embedding(current_user, db)
    await MatchingService(db).refresh_cache_for_user(current_user)
    return Message(message="Match cache refreshed")


@router.get("/engine")
async def engine_info():
    """What the matching engine is currently running - surfaced in the UI."""
    from app.core.config import settings

    semantic = semantic_encoder_active()
    return {
        "encoder": settings.EMBEDDING_MODEL if semantic else "deterministic-hash-v1",
        "semantic": semantic,
        "dimensions": settings.EMBEDDING_DIM,
        "similarity": "cosine",
        "index": "pgvector HNSW",
        "vector_weight": 0.7,
        "overlap_weight": 0.3,
    }
