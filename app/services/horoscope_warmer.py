import asyncio
import logging
from datetime import datetime, timedelta, timezone
from typing import List, Optional, Tuple

from app.core.config import get_settings
from app.db.session import AsyncSessionLocal
from app.schemas.horoscope import HoroscopePeriod, PrewarmStatus
from app.services import horoscope_service
from app.services.horoscope_cache_backend import shared_cache

logger = logging.getLogger(__name__)

_STARTUP_DELAY_SECONDS = 8.0
_PAUSE_BETWEEN_SIGNS_SECONDS = 4.5
_DISTRIBUTED_LOCK_KEY = "horoscope:prewarm:lock"
_DISTRIBUTED_LOCK_TTL = 600


class HoroscopePrewarmer:
    """Gentle background pre-warmer so users hit warm horoscope caches even at midnight."""

    def __init__(self) -> None:
        self._task: Optional[asyncio.Task[None]] = None
        self._run_lock = asyncio.Lock()
        self._running = False
        self._last_run_at: Optional[datetime] = None
        self._last_warmed = 0
        self._last_skipped = 0
        self._last_failed = 0
        self._next_run_utc: Optional[datetime] = None

    def status(self) -> PrewarmStatus:
        settings = get_settings()
        return PrewarmStatus(
            enabled=settings.horoscope_prewarm_enabled,
            running=self._running,
            last_run_at=self._last_run_at,
            last_warmed_count=self._last_warmed,
            last_skipped_count=self._last_skipped,
            last_failed_count=self._last_failed,
            next_run_utc=self._next_run_utc,
        )

    def _compute_next_run(self) -> datetime:
        settings = get_settings()
        hour = max(0, min(23, settings.horoscope_prewarm_hour_utc))
        now = datetime.now(timezone.utc)
        target = now.replace(hour=hour, minute=5, second=0, microsecond=0)
        if target <= now:
            target += timedelta(days=1)
        return target

    def _targets(self) -> List[Tuple[HoroscopePeriod, int]]:
        settings = get_settings()
        targets: List[Tuple[HoroscopePeriod, int]] = [("daily", 0)]
        if settings.horoscope_prewarm_include_tomorrow:
            targets.append(("daily", 1))
        targets.extend([("weekly", 0), ("monthly", 0), ("yearly", 0)])
        return targets

    async def warm_once(self) -> None:
        """Warm all uncached signs gently and sequentially (never blasts Gemini)."""
        if self._run_lock.locked():
            return
        async with self._run_lock:
            # Ensure only ONE backend replica runs pre-warming in multi-instance deployments
            dist_token = await shared_cache.acquire_lock(
                _DISTRIBUTED_LOCK_KEY, ttl_seconds=_DISTRIBUTED_LOCK_TTL
            )
            if dist_token == "":
                logger.info("Skipping prewarm — another replica holds the distributed lock.")
                return

            self._running = True
            warmed = 0
            skipped = 0
            failed = 0
            try:
                async with AsyncSessionLocal() as db:
                    for period_type, date_offset in self._targets():
                        for sign in range(12):
                            try:
                                resp = await horoscope_service.get_horoscope(
                                    db=db,
                                    rashi_index=sign,
                                    period_type=period_type,
                                    date_offset=date_offset,
                                )
                                if resp.cached:
                                    skipped += 1
                                else:
                                    warmed += 1
                                    fb = resp.prediction.fallback_reason or ""
                                    if "429" in fb or "quota" in fb.lower():
                                        logger.warning(
                                            "Stopping horoscope prewarm early: Gemini quota "
                                            "limit reached (429). Remaining signs will use "
                                            "instant built-in forecasts until next cycle."
                                        )
                                        self._last_run_at = datetime.now(timezone.utc)
                                        self._last_warmed = warmed
                                        self._last_skipped = skipped
                                        self._last_failed = failed
                                        return
                                    await asyncio.sleep(_PAUSE_BETWEEN_SIGNS_SECONDS)
                            except asyncio.CancelledError:
                                raise
                            except Exception as exc:
                                failed += 1
                                logger.warning(
                                    "Prewarm failed for %s offset=%s sign=%s: %s",
                                    period_type,
                                    date_offset,
                                    sign,
                                    exc,
                                )
                self._last_run_at = datetime.now(timezone.utc)
                self._last_warmed = warmed
                self._last_skipped = skipped
                self._last_failed = failed
                logger.info(
                    "Horoscope prewarm complete: warmed=%d skipped=%d failed=%d",
                    warmed,
                    skipped,
                    failed,
                )
            finally:
                self._running = False
                if dist_token:
                    await shared_cache.release_lock(_DISTRIBUTED_LOCK_KEY, dist_token)

    def trigger_background_run(self) -> str:
        """Kick off a non-blocking prewarm run if enabled and not already running."""
        settings = get_settings()
        if not settings.horoscope_prewarm_enabled:
            return "disabled"
        if self._running or self._run_lock.locked():
            return "already_running"
        asyncio.create_task(self.warm_once())
        return "started"

    async def _loop(self) -> None:
        try:
            await asyncio.sleep(_STARTUP_DELAY_SECONDS)
            while True:
                await self.warm_once()
                next_run = self._compute_next_run()
                self._next_run_utc = next_run
                wait_seconds = max(
                    60.0,
                    (next_run - datetime.now(timezone.utc)).total_seconds(),
                )
                await asyncio.sleep(wait_seconds)
        except asyncio.CancelledError:
            logger.info("Horoscope prewarm scheduler stopped.")
            raise

    def start(self) -> None:
        settings = get_settings()
        if not settings.horoscope_prewarm_enabled:
            return
        if self._task is not None and not self._task.done():
            return
        self._next_run_utc = self._compute_next_run()
        self._task = asyncio.create_task(self._loop(), name="horoscope-prewarmer")

    async def stop(self) -> None:
        if self._task is not None and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        self._task = None


horoscope_prewarmer = HoroscopePrewarmer()
