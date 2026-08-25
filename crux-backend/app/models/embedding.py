"""
CRUX ORM Models — pgvector embeddings + AI match cache.
"""
import uuid

from pgvector.sqlalchemy import Vector
from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship

from app.db.base import Base


class UserEmbedding(Base):
    __tablename__ = "user_embeddings"

    id         = Column(Integer, primary_key=True, autoincrement=True)
    user_id    = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True)
    embedding  = Column(Vector(384), nullable=False)
    model_ver  = Column(String, nullable=False, default="all-MiniLM-L6-v2")
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    user = relationship("User", back_populates="embedding")


class ProblemEmbedding(Base):
    __tablename__ = "problem_embeddings"

    id         = Column(Integer, primary_key=True, autoincrement=True)
    problem_id = Column(UUID(as_uuid=True), ForeignKey("problems.id", ondelete="CASCADE"), nullable=False, unique=True)
    embedding  = Column(Vector(384), nullable=False)
    model_ver  = Column(String, nullable=False, default="all-MiniLM-L6-v2")
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    problem = relationship("Problem", back_populates="embedding")


class AIMatchCache(Base):
    """Pre-computed match scores (refreshed nightly by background job)."""
    __tablename__ = "ai_match_cache"

    id                 = Column(Integer, primary_key=True, autoincrement=True)
    user_id            = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    matched_user_id    = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"))
    matched_problem_id = Column(UUID(as_uuid=True), ForeignKey("problems.id", ondelete="CASCADE"))
    match_score        = Column(Float, nullable=False)
    match_reasons      = Column(JSONB)   # {"shared_interests": [...], "complementary_skills": [...]}
    computed_at        = Column(DateTime(timezone=True), server_default=func.now())
