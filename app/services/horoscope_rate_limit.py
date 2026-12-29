import asyncio
import time
from collections import deque
from typing import Deque, Dict

from fastapi import HTTPException, status

from app.core.config import get_settings
from app.services.horoscope_cache_backend import shared_cache

_WINDOW_SECONDS = 60.0
_MAX_TRACKED_KEYS = 4096


class SlidingWindowRateLimiter:
    """Bounded per-key in-memory sliding-window rate limiter for Horoscope routes."""

    def __init__(self) -> None:
        self._buckets: Dict[str, Deque[float]] = {}
        self._lock = asyncio.Lock()

    async def check(self, key: str, limit: int | None = None) -> int:
        """Record a hit for key; raise HTTP 429 if limit/min is exceeded. Returns retry_after."""
        max_hits = limit if limit is not None else get_settings().horoscope_rate_limit_per_minute
        if max_hits <= 0:
            return 0

        # Shared distributed counter across multiple backend workers when Redis is connected
        redis_result = await shared_cache.check_rate_limit(
            f"ratelimit:horoscope:{key}",
            limit=max_hits,
            window_seconds=int(_WINDOW_SECONDS),
        )
        if redis_result is not None:
            allowed, retry_after = redis_result
            if not allowed:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many horoscope requests. Please wait a moment and try again.",
                    headers={"Retry-After": str(retry_after)},
                )
            return 0

        now = time.monotonic()
        cutoff = now - _WINDOW_SECONDS

        async with self._lock:
            if len(self._buckets) > _MAX_TRACKED_KEYS:
                self._prune(cutoff)

            bucket = self._buckets.get(key)
            if bucket is None:
                bucket = deque()
                self._buckets[key] = bucket

            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= max_hits:
                retry_after = max(1, int(_WINDOW_SECONDS - (now - bucket[0])) + 1)
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many horoscope requests. Please wait a moment and try again.",
                    headers={"Retry-After": str(retry_after)},
                )

            bucket.append(now)
            return 0

    def _prune(self, cutoff: float) -> None:
        stale = [k for k, dq in self._buckets.items() if not dq or dq[-1] <= cutoff]
        for k in stale:
            self._buckets.pop(k, None)

    def reset(self) -> None:
        self._buckets.clear()


horoscope_rate_limiter = SlidingWindowRateLimiter()
