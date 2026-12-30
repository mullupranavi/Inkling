"""APScheduler setup: runs the news pipeline every FETCH_INTERVAL_HOURS.

Started from the FastAPI lifespan so a single `uvicorn` process does both.
(Move to Celery + Redis later when there is more than one job worker.)
"""
import logging
from datetime import datetime, timedelta, timezone

from apscheduler.schedulers.background import BackgroundScheduler

from app.core.config import get_settings
from app.core.db import SessionLocal
from app.services.pipeline import run_pipeline

log = logging.getLogger(__name__)
_scheduler: BackgroundScheduler | None = None


def news_job() -> None:
    """Wrapper with its own session and error logging so one failure never kills the scheduler."""
    db = SessionLocal()
    try:
        run_pipeline(db)
    except Exception:  # noqa: BLE001
        log.exception("Scheduled news job crashed")
    finally:
        db.close()


def start_scheduler() -> None:
    global _scheduler
    s = get_settings()
    if not s.enable_scheduler or _scheduler:
        return
    _scheduler = BackgroundScheduler(timezone="UTC")
    _scheduler.add_job(
        news_job, "interval", hours=s.fetch_interval_hours, id="news_pipeline",
        next_run_time=datetime.now(timezone.utc) + timedelta(seconds=20),  # first run shortly after boot
        max_instances=1, coalesce=True, misfire_grace_time=3600,
    )
    _scheduler.start()
    log.info("Scheduler started: news pipeline every %sh", s.fetch_interval_hours)


def stop_scheduler() -> None:
    global _scheduler
    if _scheduler:
        _scheduler.shutdown(wait=False)
        _scheduler = None
