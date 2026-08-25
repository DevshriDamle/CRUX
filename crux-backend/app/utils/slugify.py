"""CRUX — slug and username helpers."""
from __future__ import annotations

import re
import secrets
import unicodedata

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

_NON_WORD = re.compile(r"[^\w\s-]")
_SEPARATORS = re.compile(r"[-\s_]+")


def slugify(text: str, max_length: int = 80) -> str:
    """Convert a string to a URL-safe slug."""
    text = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode("ascii")
    text = _NON_WORD.sub("", text).strip().lower()
    slug = _SEPARATORS.sub("-", text).strip("-")
    return slug[:max_length].strip("-")


async def make_username(full_name: str, db: AsyncSession) -> str:
    """Generate a unique, URL-safe username from a display name."""
    from app.models.user import User
    from app.schemas.user import RESERVED_USERNAMES

    base = re.sub(r"[^a-z0-9_]", "", slugify(full_name).replace("-", ""))[:20]
    if len(base) < 3 or base in RESERVED_USERNAMES:
        base = f"crux{secrets.token_hex(3)}"

    candidate = base
    for attempt in range(50):
        exists = await db.execute(
            select(User.id).where(func.lower(User.username) == candidate)
        )
        if exists.scalar_one_or_none() is None:
            return candidate
        candidate = f"{base}{attempt + 1}"

    # Practically unreachable, but never return a colliding username.
    return f"{base}{secrets.token_hex(4)}"
