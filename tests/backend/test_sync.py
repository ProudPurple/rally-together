from sqlalchemy import select

from backend.db.models import Notification, Shift, Snapshot, Source
from backend.events import EventBus
from backend.scrapers.base import ConnectorError, RawSnapshot
from backend.services.secrets import MemorySecretStore
from backend.services.sync import SyncService
from backend.worker.scraper_process import fetch_in_worker
from tests.backend.slow_connector import SlowConnector

FIX = "backend/scrapers/fixtures/"


class Recorder:
    def __init__(self, bus):
        self.events = []
        bus.subscribe(lambda name, payload: self.events.append((name, payload)))

    def names(self):
        return [n for n, _ in self.events]


def fixture_fetch(holder):
    def fetch(connector):
        with open(FIX + holder["file"], "rb") as f:
            return RawSnapshot(f.read(), "application/json", holder["at"])

    return fetch


def make_source(db, stype="signupgenius_web"):
    with db.session() as s:
        src = Source(
            type=stype, label="Winter drive", config={"url": "https://www.signupgenius.com/go/x"}
        )
        s.add(src)
        s.flush()
        return src.id


def setup(db, retries=None):
    from datetime import datetime

    bus = EventBus()
    rec = Recorder(bus)
    holder = {"file": "signupgenius_winterdrive.json", "at": datetime(2027, 1, 1).astimezone()}
    svc = SyncService(
        db,
        bus,
        MemorySecretStore(),
        fetch=fixture_fetch(holder),
        on_retry=(lambda sid, d: retries.append(d)) if retries is not None else None,
    )
    return svc, rec, holder


def test_first_sync_creates_shifts(db):
    svc, rec, _ = setup(db)
    sid = make_source(db)
    result = svc.sync_source(sid)
    assert result.created == 4
    assert rec.names() == ["sync.started", "sync.finished"]
    with db.session() as s:
        assert len(s.scalars(select(Shift)).all()) == 4
        assert s.get(Source, sid).status == "ok"


def test_unchanged_snapshot_stops_early(db):
    svc, _, _ = setup(db)
    sid = make_source(db)
    svc.sync_source(sid)
    second = svc.sync_source(sid)
    assert second.changed is False
    with db.session() as s:
        assert len(s.scalars(select(Snapshot)).all()) == 1


def test_reopened_slot_emits_slot_opened(db):
    svc, rec, holder = setup(db)
    sid = make_source(db)
    svc.sync_source(sid)
    holder["file"] = "signupgenius_winterdrive_changed.json"
    result = svc.sync_source(sid)
    opened = [p for n, p in rec.events if n == "slot.opened"]
    assert len(opened) == 1 and opened[0]["open_spots"] == 1
    assert result.as_dict()["slots_opened"] == 1
    with db.session() as s:
        assert s.scalars(select(Notification)).one().kind == "slot.opened"


def test_missing_shift_is_marked_removed_not_deleted(db, tmp_path):
    import json

    svc, rec, holder = setup(db)
    sid = make_source(db)
    svc.sync_source(sid)
    data = json.load(open(FIX + "signupgenius_winterdrive.json"))
    data["rows"] = data["rows"][:3]
    (tmp_path / "fewer.json").write_text(json.dumps(data))
    holder["file"] = "../../../" + str(tmp_path / "fewer.json")
    svc.fetch = lambda c: RawSnapshot((tmp_path / "fewer.json").read_bytes(), "x", holder["at"])
    result = svc.sync_source(sid)
    assert result.removed == 1
    assert "shift.removed" in rec.names()
    with db.session() as s:
        shifts = s.scalars(select(Shift)).all()
        assert len(shifts) == 4
        assert sum(1 for x in shifts if x.removed_at) == 1


def test_failing_connector_backs_off(db):
    retries = []
    svc, rec, _ = setup(db, retries)

    def boom(connector):
        raise ConnectorError("network down")

    svc.fetch = boom
    sid = make_source(db)
    for _ in range(4):
        svc.sync_source(sid)
    assert retries == [30, 120, 480]
    with db.session() as s:
        src = s.get(Source, sid)
        assert src.status == "failing" and src.fail_count == 4
    assert rec.names().count("sync.failed") == 4


def test_layout_change_marks_needs_repair(db):
    svc, _, _ = setup(db)
    svc.fetch = lambda c: RawSnapshot(
        b'{"rows": []}',
        "x",
        RawSnapshot(b"", "", __import__("datetime").datetime.now().astimezone()).fetched_at,
    )
    sid = make_source(db)
    svc.sync_source(sid)
    with db.session() as s:
        assert s.get(Source, sid).status == "needs_repair"


def test_killed_worker_leaves_database_consistent(db):
    svc, _, _ = setup(db)
    sid = make_source(db)
    svc.sync_source(sid)
    svc.fetch = lambda c: fetch_in_worker(SlowConnector, {}, timeout=2)
    result = svc.sync_source(sid)
    assert result.skipped == "failed"
    with db.session() as s:
        assert len(s.scalars(select(Shift)).all()) == 4
        assert all(x.removed_at is None for x in s.scalars(select(Shift)))
        src = s.get(Source, sid)
        assert src.status == "failing" and "longer than" in src.last_error


def test_demo_sources_are_skipped(demo_db):
    svc, rec, _ = setup(demo_db)
    with demo_db.session() as s:
        sid = s.scalars(select(Source)).first().id
    assert svc.sync_source(sid).skipped == "demo"
    assert rec.events == []
