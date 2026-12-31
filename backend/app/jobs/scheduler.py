"""Background jobs (APScheduler). Phase 5 registers the nightly retention pass
(🔒 §6.3). The 06:15 canary search arrives in Phase 8."""

from __future__ import annotations

import structlog
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

log = structlog.get_logger(__name__)

_scheduler: AsyncIOScheduler | None = None


async def _retention_job() -> None:
    from app.services.retention import refresh_due_tracks, run_retention

    try:
        refreshed = await refresh_due_tracks()
        log.info("retention.refreshed", count=refreshed)
    except Exception as exc:  # best-effort; the strip below is the real guarantee
        log.warning("retention.refresh_failed", error=str(exc))

    stats = run_retention()
    log.info(
        "retention.done",
        cache_purged=stats.cache_purged,
        tracks_stripped=stats.tracks_stripped,
        artists_stripped=stats.artists_stripped,
        albums_stripped=stats.albums_stripped,
        docs_stripped=stats.docs_stripped,
    )


def start_scheduler() -> AsyncIOScheduler:
    global _scheduler
    if _scheduler is not None:
        return _scheduler
    scheduler = AsyncIOScheduler(timezone="UTC")
    scheduler.add_job(
        _retention_job,
        CronTrigger(hour=3, minute=30),
        id="retention",
        replace_existing=True,
        misfire_grace_time=3600,
    )
    scheduler.start()
    log.info("scheduler.started", jobs=["retention@03:30"])
    _scheduler = scheduler
    return scheduler


def shutdown_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None
