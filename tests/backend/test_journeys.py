"""End-to-end journeys from BUILD_PLAN.md section 12, run through the bridge on fixture data.

No live sites: SignUpGenius pages come from saved fixtures, the club sheet from a CSV file.
"""

from datetime import datetime, timedelta
from pathlib import Path

import pytest

from backend.api import Api
from backend.db.models import Signup
from backend.events import EventBus
from backend.scrapers.base import RawSnapshot
from backend.scrapers.csv_import import preview
from backend.services import kiosk
from backend.services.secrets import MemorySecretStore
from backend.services.settings_store import SettingsStore
from backend.services.sync import SyncService

FIX = "backend/scrapers/fixtures/"


@pytest.fixture
def home(tmp_path, monkeypatch):
    """Exports fall back to ~/Downloads outside the desktop window: point that at tmp."""
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    (tmp_path / "Downloads").mkdir()
    return tmp_path


def make_api(db, tmp_path, holder):
    """An Api whose web connectors read saved fixtures; file connectors read their files."""
    bus = EventBus()
    events: list[tuple[str, dict]] = []
    bus.subscribe(lambda n, p: events.append((n, p)))

    def fetch(connector):
        if type(connector).__name__ == "SignUpGeniusWebConnector":
            data = Path(FIX + holder["file"]).read_bytes()
            return RawSnapshot(data, "application/json", datetime.now().astimezone())
        return connector.fetch()

    secrets = MemorySecretStore()
    sync = SyncService(db, bus, secrets, fetch=fetch)
    api = Api(db, SettingsStore(tmp_path / "settings.json"), bus, sync=sync, secrets=secrets)
    return api, events


def ok(env):
    assert env["ok"], env
    return env["data"]


def test_volunteer_journey(db, tmp_path, home):
    holder = {"file": "signupgenius_winterdrive.json"}
    api, events = make_api(db, tmp_path, holder)

    # Finish setup, connect a SignUpGenius source and a club CSV.
    ok(
        api.complete_setup(
            {"role": "volunteer", "display_name": "Sam Example", "interests": ["food"]}
        )
    )
    sug = ok(
        api.add_source("signupgenius_web", {"url": "https://www.signupgenius.com/go/fictional"})
    )
    csv = FIX + "riverbend_shifts.csv"
    club = ok(
        api.add_source(
            "csv", {"path": csv, "mapping": preview(csv)["suggested"], "org_name": "Riverbend"}
        )
    )
    assert ok(api.sync_source(sug["id"]))["created"] == 4
    assert ok(api.sync_source(club["id"]))["created"] >= 4

    # A full Saturday food bank shift opens up: slot alert.
    holder["file"] = "signupgenius_winterdrive_changed.json"
    ok(api.sync_source(sug["id"]))
    alert = next(p for n, p in events if n == "slot.opened")
    assert alert["org_name"] == "Maple Street Food Bank"
    assert datetime.fromisoformat(alert["starts_at"]).astimezone().weekday() == 5

    # Open it, see no conflict, mark as signed up.
    detail = ok(api.get_opportunity(alert["opportunity_id"]))
    shift = next(s for s in detail["shifts"] if s["id"] == alert["shift_id"])
    assert ok(api.check_conflicts(shift["id"])) == []
    signup = ok(api.record_signup(shift["id"]))

    # Check in at the kiosk on the day: hours land as verified.
    start = datetime.fromisoformat(shift["starts_at"])
    with db.session() as s:
        rows = kiosk.search(s, "sam", now=start)
        assert [r["signup_id"] for r in rows] == [signup["id"]]
        kiosk.check_in(s, signup["id"], now=start + timedelta(minutes=5))
    hours = ok(api.list_hours())
    entry = next(e for e in hours["entries"] if e["shift_id"] == shift["id"])
    assert entry["verification_method"] == "checkin" and entry["verified_by"]

    # Run "hours by organization" and export a service letter PDF.
    report = ok(api.run_report({"type": "hours_summary", "group_by": "organization"}))
    maple = next(r for r in report["rows"] if r["label"] == "Maple Street Food Bank")
    assert maple["values"]["verified_hours"] == entry["hours"]
    saved = ok(api.export_service_letter({}))
    assert Path(saved["path"]).read_bytes().startswith(b"%PDF")


def test_organizer_journey(demo_db, tmp_path, home):
    holder = {"file": "signupgenius_winterdrive.json"}
    api, _ = make_api(demo_db, tmp_path, holder)
    ok(api.set_mode("organizer"))

    # Import the winter drive sheet as an event.
    imported = ok(
        api.import_sheet(
            "signupgenius_web",
            {
                "url": "https://www.signupgenius.com/go/fictional",
                "event_title": "Winter Drive 2027",
            },
        )
    )
    assert imported["sync"]["created"] == 4
    event = next(e for e in ok(api.list_events()) if e["title"] == "Winter Drive 2027")
    assert event["shift_count"] == 4

    # See a shift flagged at risk 72 hours out.
    dash = ok(api.get_org_dashboard())
    risky = dash["at_risk"][0]
    hours_away = datetime.fromisoformat(risky["starts_at"]) - datetime.now().astimezone()
    assert risky["at_risk"] and hours_away <= timedelta(hours=72)
    assert risky["projected_fill"] < 0.8 and risky["basis"] == "history"
    event = ok(api.get_event(risky["event_id"]))
    card = next(sh for sh in event["shifts"] if sh["id"] == risky["shift_id"])
    assert card["forecast"]["at_risk"]

    # Open matching and see the top volunteers with reasons; add the best one.
    matches = ok(api.suggest_volunteers(risky["shift_id"]))
    assert 0 < len(matches["matches"]) <= 10
    best = matches["matches"][0]
    assert best["reasons"] and best["score"] >= matches["matches"][-1]["score"]
    added = ok(api.assign_volunteer(risky["shift_id"], best["user_id"]))
    assert added["filled"] == risky["filled"] + 1

    # Run kiosk check-in for today's shift.
    row = ok(api.kiosk_search(""))[0]
    checked = ok(api.kiosk_check_in(row["signup_id"]))
    assert checked["status"] == "attended"
    with demo_db.session() as s:
        assert s.get(Signup, row["signup_id"]).status == "attended"

    # Build a report of hours and no-show rate by event, and export it.
    spec = {"type": "participation", "group_by": "event", "metric": "no_show_rate", "chart": "bar"}
    report = ok(api.run_report(spec))
    assert any(r["values"]["no_shows"] for r in report["rows"])
    hours = ok(
        api.run_report({"type": "hours_summary", "group_by": "organization", "scope": "all"})
    )
    assert hours["totals"]["total_hours"] > 0
    pdf = ok(api.export_report(spec, "pdf"))
    csv = ok(api.export_report(spec, "csv"))
    assert Path(pdf["path"]).read_bytes().startswith(b"%PDF")
    assert Path(csv["path"]).read_bytes().startswith(b"\xef\xbb\xbfEvent,Signups")
