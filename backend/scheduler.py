"""Background jobs (APScheduler): periodic syncs, failure retries and the at-risk forecast."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

from apscheduler.schedulers.background import BackgroundScheduler

from backend.db.models import Source
from backend.db.session import Database
from backend.services import forecast
from backend.services.sync import SyncService

log = logging.getLogger(__name__)


class RallyScheduler:
    """Owns one sync job per source and one-off retry jobs."""

    def __init__(self, db: Database, sync: SyncService, interval_minutes: int = 30) -> None:
        """Create a paused scheduler; call ``start`` once the window is up."""
        self.db = db
        self.sync = sync
        self.interval_minutes = interval_minutes
        self._sched = BackgroundScheduler(daemon=True, job_defaults={"coalesce": True})

    def start(self) -> None:
        """Start the scheduler, add jobs for every source and the forecast check."""
        self._sched.start()
        self.refresh()
        self._sched.add_job(
            self.check_forecast,
            "interval",
            minutes=30,
            id="forecast",
            next_run_time=datetime.now() + timedelta(seconds=30),
            max_instances=1,
            replace_existing=True,
        )

    def check_forecast(self) -> int:
        """Emit ``forecast.at_risk`` for shifts that newly crossed the 72-hour risk line."""
        try:
            with self.db.session() as s:
                return forecast.alert_new_risks(s, self.sync.bus)
        except Exception:  # noqa: BLE001 - a forecast error must not stop the scheduler
            log.exception("Forecast check failed")
            return 0

    def refresh(self, interval_minutes: int | None = None) -> None:
        """Rebuild the periodic jobs after sources or the sync interval change."""
        if interval_minutes:
            self.interval_minutes = interval_minutes
        for job in self._sched.get_jobs():
            if job.id.startswith("sync-"):
                job.remove()
        with self.db.session() as s:
            ids = [src.id for src in s.query(Source).all() if not src.config.get("demo")]
        for source_id in ids:
            self._sched.add_job(
                self.sync.sync_source,
                "interval",
                minutes=self.interval_minutes,
                args=[source_id],
                id=f"sync-{source_id}",
                next_run_time=datetime.now() + timedelta(seconds=20),
                max_instances=1,
            )

    def schedule_retry(self, source_id: int, delay_s: int) -> None:
        """Retry a failed source once after ``delay_s`` seconds."""
        self._sched.add_job(
            self.sync.sync_source,
            "date",
            run_date=datetime.now() + timedelta(seconds=delay_s),
            args=[source_id],
            id=f"retry-{source_id}",
            replace_existing=True,
        )

    def shutdown(self) -> None:
        """Stop all jobs without waiting for running syncs."""
        if self._sched.running:
            self._sched.shutdown(wait=False)
