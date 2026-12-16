"""Sync pipeline: fetch -> snapshot -> normalize -> upsert -> diff -> events.

1. The connector fetches a ``RawSnapshot`` (browser connectors run in the worker process).
2. The snapshot is saved with its SHA-256; an unchanged hash ends the sync early.
3. ``normalize`` produces ``ShiftRecord``s, upserted by (source_id, external_id).
4. Shifts missing from the snapshot get ``removed_at``; they are never deleted.
5. Each new or changed shift is checked against other sources' shifts (``dedupe``); the
   newer copy of a duplicate points at the older one.
6. Differences become events (observer pattern): ``slot.opened`` (a spot reopened, or a new
   shift that fits the volunteer), ``shift.changed``, ``shift.removed``. Failures back off
   30 s, 2 min, 8 min, then wait for the schedule; a failed live sync re-runs the connector's
   fixture self-test so the repair banner can say whether the site changed.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session

from backend.db.models import Notification, Shift, Snapshot, Source, User
from backend.db.repositories import OpportunityRepo, OrgRepo, Repo, ShiftRepo, SnapshotRepo
from backend.db.session import Database
from backend.events import EventBus
from backend.scrapers import registry
from backend.scrapers.base import (
    REQUIRED_FIELDS,
    Connector,
    ConnectorError,
    RawSnapshot,
    SecretStore,
    ShiftRecord,
)
from backend.scrapers.polite import DEFAULT_FETCHER, PoliteFetcher
from backend.services import dedupe, events_admin
from backend.services.dashboard import fits_availability
from backend.services.views import iso, open_spots
from backend.worker.scraper_process import fetch_in_worker

log = logging.getLogger(__name__)
BACKOFF_S = (30, 120, 480)

Fetcher = Callable[[Connector], RawSnapshot]


@dataclass
class SyncResult:
    """What one sync did, returned to the UI and attached to ``sync.finished``."""

    source_id: int
    changed: bool = False
    skipped: str | None = None
    created: int = 0
    updated: int = 0
    removed: int = 0
    merged: int = 0
    error: str | None = None
    events: list[tuple[str, dict[str, Any]]] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        """Bridge-friendly summary (events are delivered separately)."""
        return {
            "source_id": self.source_id,
            "changed": self.changed,
            "skipped": self.skipped,
            "created": self.created,
            "updated": self.updated,
            "removed": self.removed,
            "merged": self.merged,
            "error": self.error,
            "slots_opened": sum(1 for name, _ in self.events if name == "slot.opened"),
        }


def default_fetch(connector: Connector, polite: PoliteFetcher = DEFAULT_FETCHER) -> RawSnapshot:
    """Fetch in-process for simple connectors, in the worker for browser ones."""
    if connector.requires_browser:
        polite.check(connector.target_url)  # type: ignore[attr-defined]
        return fetch_in_worker(type(connector), connector.config)
    return connector.fetch()


class SyncService:
    """Runs the pipeline for one source at a time and reports through the event bus."""

    def __init__(
        self,
        db: Database,
        bus: EventBus,
        secrets: SecretStore | None,
        fetch: Fetcher = default_fetch,
        on_retry: Callable[[int, int], None] | None = None,
    ) -> None:
        """Wire the database, event bus, keychain, fetch strategy and retry scheduler."""
        self.db = db
        self.bus = bus
        self.secrets = secrets
        self.fetch = fetch
        self.on_retry = on_retry
        # True after a sync failed because the internet couldn't be reached; cleared by the
        # next successful fetch. The UI shows an offline banner while it is set.
        self.offline = False

    def _set_offline(self, offline: bool) -> None:
        if offline != self.offline:
            self.offline = offline
            self.bus.emit("network.status", {"offline": offline})

    def sync_source(self, source_id: int) -> SyncResult:
        """Run the whole pipeline for one source. Never raises for connector failures."""
        with self.db.session() as s:
            source = Repo(s).get_or_404(Source, source_id)
            stype, config, label = source.type, dict(source.config), source.label
            if config.get("demo"):
                source.last_sync_at = datetime.now(UTC)
                return SyncResult(source_id, skipped="demo")
        self.bus.emit("sync.started", {"source_id": source_id, "label": label})
        try:
            connector = registry.create(stype, config, self.secrets)
            snapshot = self.fetch(connector)
            with self.db.session() as s:
                result = self._apply(s, source_id, connector, snapshot)
        except ConnectorError as exc:
            if exc.network:
                self._set_offline(True)
            self._record_failure(source_id, label, str(exc), exc.needs_repair)
            return SyncResult(source_id, skipped="failed", error=str(exc))
        except Exception as exc:
            log.exception("Sync crashed for source %s", source_id)
            self._record_failure(source_id, label, f"Unexpected error: {exc}", False)
            return SyncResult(source_id, skipped="failed", error=f"Unexpected error: {exc}")
        self._set_offline(False)
        for name, payload in result.events:
            self.bus.emit(name, payload)
        self.bus.emit("sync.finished", {**result.as_dict(), "label": label})
        return result

    def sync_all(self) -> list[SyncResult]:
        """Sync every non-demo source in turn."""
        with self.db.session() as s:
            ids = [src.id for src in Repo(s).s.query(Source).all() if not src.config.get("demo")]
        return [self.sync_source(i) for i in ids]

    # ----- pipeline steps -----

    def _apply(
        self, s: Session, source_id: int, connector: Connector, snapshot: RawSnapshot
    ) -> SyncResult:
        source = Repo(s).get_or_404(Source, source_id)
        now = datetime.now(UTC)
        result = SyncResult(source_id)
        snaps = SnapshotRepo(s)
        previous = snaps.latest(source_id)
        first_sync = previous is None
        source.last_sync_at = now
        if previous is not None and previous.content_hash == snapshot.content_hash:
            self._mark_ok(source, now)
            return result
        s.add(
            Snapshot(
                source_id=source_id,
                fetched_at=snapshot.fetched_at,
                content_hash=snapshot.content_hash,
                payload=snapshot.content,
            )
        )
        records = connector.normalize(snapshot)
        check_required_fields(records)
        result.changed = True
        seen: set[str] = set()
        for record in records:
            seen.add(record.external_id)
            self._upsert(s, source, record, now, result, first_sync)
        for shift in ShiftRepo(s).for_source(source_id):
            if shift.external_id not in seen and shift.removed_at is None:
                shift.removed_at = now
                result.removed += 1
                result.events.append(("shift.removed", {"shift_id": shift.id}))
        s.flush()
        dedupe.release_orphans(s)
        if source.config.get("event_title"):
            events_admin.attach_to_event(s, source)
        snaps.prune(source_id)
        self._mark_ok(source, now)
        return result

    def _upsert(
        self,
        s: Session,
        source: Source,
        record: ShiftRecord,
        now: datetime,
        result: SyncResult,
        first_sync: bool,
    ) -> None:
        org = OrgRepo(s).get_or_create(record.org_name)
        opp = OpportunityRepo(s).get_or_create(org, record.title)
        for attr in ("description", "category", "location_text", "min_age"):
            value = getattr(record, attr)
            if value is not None:
                setattr(opp, attr, value)
        if record.tags:
            opp.tags = sorted(set(opp.tags) | set(record.tags))
        shift = ShiftRepo(s).by_external(source.id, record.external_id)
        if shift is None:
            shift = Shift(
                opportunity_id=opp.id,
                source_id=source.id,
                external_id=record.external_id,
                source_url=record.source_url,
                starts_at=record.starts_at,
                ends_at=record.ends_at,
                capacity=record.capacity,
                filled=record.filled,
            )
            s.add(shift)
            s.flush()
            result.created += 1
            if dedupe.merge(s, shift) is not None:
                result.merged += 1
            elif not first_sync:
                self._alert_if_fits(s, shift, now, result)
            return
        old_open = open_spots(shift)
        moved = shift.starts_at != record.starts_at or shift.ends_at != record.ends_at
        shift.opportunity_id = opp.id
        shift.starts_at, shift.ends_at = record.starts_at, record.ends_at
        shift.capacity, shift.filled = record.capacity, record.filled
        shift.source_url = record.source_url or shift.source_url
        shift.removed_at = None
        result.updated += 1
        was_merged = shift.merged_into_id is not None
        if dedupe.merge(s, shift) is not None and not was_merged:
            result.merged += 1
        new_open = open_spots(shift)
        if moved:
            result.events.append(
                ("shift.changed", {"shift_id": shift.id, "starts_at": iso(shift.starts_at)})
            )
        if not first_sync and old_open is not None and new_open and new_open > old_open:
            self._alert(s, shift, "reopened", result)

    def _alert(self, s: Session, shift: Shift, reason: str, result: SyncResult) -> None:
        """Save a slot alert and queue its event (the desktop notifier listens for it)."""
        if shift.merged_into_id is not None:
            return  # the original already alerts; one alert per real shift
        opp = shift.opportunity
        payload = {
            "shift_id": shift.id,
            "opportunity_id": opp.id,
            "title": opp.title,
            "org_name": opp.org.name,
            "starts_at": iso(shift.starts_at),
            "open_spots": open_spots(shift),
            "reason": reason,
        }
        s.add(Notification(kind="slot.opened", payload=payload))
        result.events.append(("slot.opened", payload))

    def _alert_if_fits(self, s: Session, shift: Shift, now: datetime, result: SyncResult) -> None:
        """Alert on a new upcoming shift that matches the volunteer's interests and free time."""
        me = s.query(User).filter(User.is_local_profile.is_(True)).first()
        if me is None or shift.starts_at <= now or open_spots(shift) == 0:
            return
        opp = shift.opportunity
        # Scraped shifts rarely carry tags, so words in the title count too ("Food sorting").
        topics = {t.lower() for t in opp.tags} | ({opp.category.lower()} if opp.category else set())
        topics |= set(re.findall(r"[a-z]+", opp.title.lower()))
        if not topics & {i.lower() for i in me.interests}:
            return
        if me.availability and not fits_availability(shift.starts_at, me.availability):
            return
        self._alert(s, shift, "new", result)

    def _mark_ok(self, source: Source, now: datetime) -> None:
        source.status, source.fail_count, source.last_error = "ok", 0, None
        source.last_success_at = now

    def _record_failure(self, source_id: int, label: str, message: str, needs_repair: bool) -> None:
        with self.db.session() as s:
            source = s.get(Source, source_id)
            if source is None:
                return
            source.fail_count += 1
            source.status = "needs_repair" if needs_repair else "failing"
            source.last_error = message
            source.last_sync_at = datetime.now(UTC)
            attempt = source.fail_count
            # Health monitor: re-run the fixture self-test so the repair banner can tell
            # "the site changed" (test passes) from "Rally Together's reader is broken".
            try:
                test = registry.get(source.type)(source.config, None).self_test()
                source.config = {**source.config, "self_test_ok": test.ok}
            except Exception:  # noqa: BLE001 - a broken self-test must not hide the failure
                log.exception("Self-test crashed for source %s", source_id)
        delay = BACKOFF_S[attempt - 1] if attempt <= len(BACKOFF_S) else None
        self.bus.emit(
            "sync.failed",
            {
                "source_id": source_id,
                "label": label,
                "message": message,
                "needs_repair": needs_repair,
                "retry_in_s": delay,
            },
        )
        if delay is not None and self.on_retry is not None and not needs_repair:
            self.on_retry(source_id, delay)


def check_required_fields(records: list[ShiftRecord]) -> None:
    """Fail as "needs repair" when the live page stops giving a title or times.

    The connector's selectors may still find rows after a site redesign but read the wrong
    cells; empty required fields are the sign (scraper health, BUILD_PLAN section 7).
    """
    missing = sorted({f for r in records for f in REQUIRED_FIELDS if not getattr(r, f)})
    if missing:
        raise ConnectorError(
            "The page no longer gives "
            + ", ".join(f.replace("_", " ") for f in missing)
            + " for some shifts. Its layout may have changed.",
            needs_repair=True,
        )
