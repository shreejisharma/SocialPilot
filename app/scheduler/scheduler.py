"""Phase 4 - APScheduler (in-process, DB-backed state so restarts lose nothing)."""
import logging

from apscheduler.schedulers.background import BackgroundScheduler

from app.analytics.collector import collect_all
from app.config import settings
from app.services.publisher import dispatch_due

log = logging.getLogger(__name__)
_scheduler: BackgroundScheduler | None = None


def start_scheduler() -> None:
    global _scheduler
    if not settings.enable_scheduler or _scheduler:
        return
    _scheduler = BackgroundScheduler(timezone="UTC", job_defaults={"coalesce": True, "max_instances": 1})
    _scheduler.add_job(dispatch_due, "interval", seconds=settings.dispatch_interval_seconds, id="dispatch")
    _scheduler.add_job(collect_all, "interval", hours=settings.metrics_interval_hours, id="metrics")
    _scheduler.start()
    log.info("Scheduler started (dispatch=%ss, metrics=%sh)",
             settings.dispatch_interval_seconds, settings.metrics_interval_hours)


def stop_scheduler() -> None:
    global _scheduler
    if _scheduler:
        _scheduler.shutdown(wait=False)
        _scheduler = None
