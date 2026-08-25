"""
CRUX — Rate limiting.

A fixed-window counter keyed by client + route bucket. Redis is used when
REDIS_URL is configured (so limits hold across replicas); otherwise an
in-process store keeps single-instance deployments protected.
"""
from __future__ import annotations

import logging
import time
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Dict, Optional, Tuple

from app.core.config import settings

logger = logging.getLogger(__name__)


@dataclass
class _Window:
    count: int = 0
    reset_at: float = 0.0


@dataclass
class InMemoryLimiter:
    """Fixed-window counters held in this process."""
    windows: Dict[str, _Window] = field(default_factory=lambda: defaultdict(_Window))
    _last_sweep: float = 0.0

    def hit(self, key: str, limit: int, window_seconds: int) -> Tuple[bool, int, int]:
        now = time.monotonic()
        self._maybe_sweep(now)

        w = self.windows[key]
        if now >= w.reset_at:
            w.count = 0
            w.reset_at = now + window_seconds

        w.count += 1
        remaining = max(0, limit - w.count)
        retry_after = max(1, int(w.reset_at - now))
        return w.count <= limit, remaining, retry_after

    def _maybe_sweep(self, now: float) -> None:
        """Drop expired windows occasionally so the dict cannot grow unbounded."""
        if now - self._last_sweep < 60:
            return
        self._last_sweep = now
        expired = [k for k, w in self.windows.items() if now >= w.reset_at]
        for k in expired:
            del self.windows[k]


class RedisLimiter:
    """Fixed-window counters in Redis, shared by every API replica."""

    def __init__(self, url: str):
        import redis.asyncio as redis  # imported lazily - optional dependency

        self._redis = redis.from_url(url, encoding="utf-8", decode_responses=True)

    async def hit(self, key: str, limit: int, window_seconds: int) -> Tuple[bool, int, int]:
        pipe = self._redis.pipeline()
        pipe.incr(key)
        pipe.ttl(key)
        count, ttl = await pipe.execute()
        if ttl < 0:
            await self._redis.expire(key, window_seconds)
            ttl = window_seconds
        remaining = max(0, limit - int(count))
        return int(count) <= limit, remaining, max(1, int(ttl))

    async def close(self) -> None:
        await self._redis.aclose()


_memory_limiter = InMemoryLimiter()
_redis_limiter: Optional[RedisLimiter] = None


def init_limiter() -> None:
    """Wire up Redis if it is configured and importable; fall back silently."""
    global _redis_limiter
    if not settings.REDIS_URL:
        return
    try:
        _redis_limiter = RedisLimiter(settings.REDIS_URL)
        logger.info("Rate limiter using Redis at %s", settings.REDIS_URL.split("@")[-1])
    except Exception as exc:  # pragma: no cover - depends on optional package
        logger.warning("Redis unavailable for rate limiting (%s); using in-process limiter", exc)
        _redis_limiter = None


async def close_limiter() -> None:
    global _redis_limiter
    if _redis_limiter is not None:
        try:
            await _redis_limiter.close()
        except Exception:  # pragma: no cover
            pass
        _redis_limiter = None


async def check_rate_limit(
    key: str, limit: int, window_seconds: int = 60
) -> Tuple[bool, int, int]:
    """Return `(allowed, remaining, retry_after_seconds)` for one request."""
    if not settings.RATE_LIMIT_ENABLED or limit <= 0:
        return True, limit, 0

    if _redis_limiter is not None:
        try:
            return await _redis_limiter.hit(f"crux:rl:{key}", limit, window_seconds)
        except Exception as exc:  # pragma: no cover - network hiccup
            logger.warning("Redis rate-limit check failed (%s); falling back to memory", exc)

    return _memory_limiter.hit(key, limit, window_seconds)
