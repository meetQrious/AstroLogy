import json
import logging
import uuid
from typing import Any, Dict, Optional, Tuple

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_SOCKET_TIMEOUT_SECONDS = 1.5


class SharedCacheBackend:
    """Optional async Redis backend for multi-instance caching, rate limits, and locks.

    Gracefully degrades to a no-op / memory fallback whenever REDIS_URL is unset
    or Redis is temporarily unreachable, so the app never crashes.
    """

    def __init__(self) -> None:
        self._client: Any = None
        self._connected: bool = False
        self._enabled: bool = False

    def _get_url(self) -> Optional[str]:
        url = get_settings().redis_url
        return url.strip() if url and url.strip() else None

    async def connect(self) -> bool:
        """Attempt to connect to Redis if REDIS_URL is configured (non-fatal on failure)."""
        url = self._get_url()
        if not url:
            self._enabled = False
            self._connected = False
            return False

        self._enabled = True
        try:
            import redis.asyncio as aioredis

            client = aioredis.from_url(
                url,
                encoding="utf-8",
                decode_responses=True,
                socket_connect_timeout=_SOCKET_TIMEOUT_SECONDS,
                socket_timeout=_SOCKET_TIMEOUT_SECONDS,
                health_check_interval=30,
            )
            await client.ping()
            self._client = client
            self._connected = True
            logger.info("Connected to shared Redis cache.")
            return True
        except Exception as exc:
            self._client = None
            self._connected = False
            logger.warning("Redis unavailable (%s); using local in-memory fallback.", exc)
            return False

    async def close(self) -> None:
        if self._client is not None:
            try:
                await self._client.aclose()
            except Exception:
                pass
        self._client = None
        self._connected = False

    def status(self) -> Dict[str, Any]:
        enabled = bool(self._get_url())
        return {
            "enabled": enabled,
            "connected": self._connected and self._client is not None,
            "backend": "redis" if (self._connected and self._client is not None) else "memory",
        }

    async def get_json(self, key: str) -> Optional[Dict[str, Any]]:
        if self._client is None:
            return None
        try:
            raw = await self._client.get(key)
            if not raw:
                return None
            return json.loads(raw)
        except Exception as exc:
            self._connected = False
            logger.warning("Redis get failed (%s); falling back to DB/memory.", exc)
            return None

    async def set_json(self, key: str, value: Dict[str, Any], ttl_seconds: int) -> bool:
        if self._client is None:
            return False
        try:
            await self._client.set(key, json.dumps(value), ex=max(1, ttl_seconds))
            self._connected = True
            return True
        except Exception as exc:
            self._connected = False
            logger.warning("Redis set failed (%s); continuing without Redis.", exc)
            return False

    async def check_rate_limit(
        self,
        key: str,
        limit: int,
        window_seconds: int = 60,
    ) -> Optional[Tuple[bool, int]]:
        """Atomically increment per-window counter in Redis.

        Returns (allowed, retry_after_seconds), or None if Redis is unavailable
        so the caller falls back to the local in-memory limiter.
        """
        if self._client is None:
            return None
        try:
            pipe = self._client.pipeline(transaction=True)
            pipe.incr(key)
            pipe.ttl(key)
            count, ttl = await pipe.execute()
            if ttl is None or ttl < 0:
                await self._client.expire(key, window_seconds)
                ttl = window_seconds
            self._connected = True
            if count > limit:
                return False, max(1, int(ttl))
            return True, 0
        except Exception as exc:
            self._connected = False
            logger.warning("Redis rate limit failed (%s); falling back to local limiter.", exc)
            return None

    async def acquire_lock(self, key: str, ttl_seconds: int = 300) -> Optional[str]:
        """Acquire a distributed lock token in Redis.

        Returns token string if acquired, '' if held by another replica,
        or None if Redis is unavailable (caller decides local locking).
        """
        if self._client is None:
            return None
        token = uuid.uuid4().hex
        try:
            ok = await self._client.set(key, token, nx=True, ex=max(5, ttl_seconds))
            self._connected = True
            return token if ok else ""
        except Exception as exc:
            self._connected = False
            logger.warning("Redis lock acquire failed (%s); falling back to local lock.", exc)
            return None

    async def release_lock(self, key: str, token: str) -> None:
        if self._client is None or not token:
            return
        try:
            script = (
                "if redis.call('get', KEYS[1]) == ARGV[1] "
                "then return redis.call('del', KEYS[1]) else return 0 end"
            )
            await self._client.eval(script, 1, key, token)
        except Exception as exc:
            logger.warning("Redis lock release failed (%s).", exc)


shared_cache = SharedCacheBackend()

