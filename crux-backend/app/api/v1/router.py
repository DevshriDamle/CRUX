"""CRUX API v1 — master router aggregating every endpoint module."""
from fastapi import APIRouter

from app.api.v1.endpoints import (
    admin, auth, lookups, matches, notifications, problems, showcase, teams, users,
)

api_router = APIRouter()

# Auth first so its rate-limited paths are unambiguous.
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(problems.router)
api_router.include_router(problems.discussions_router)
api_router.include_router(problems.comments_router)
api_router.include_router(teams.router)
api_router.include_router(showcase.router)
api_router.include_router(matches.router)
api_router.include_router(notifications.router)
api_router.include_router(admin.reports_router)
api_router.include_router(admin.router)
# Lookups last: it registers bare paths like /skills and /search.
api_router.include_router(lookups.router)
