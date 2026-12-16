"""M9 stretch features: slot alerts, duplicate merging, forecast, matching, QR check-in,
scraper health and the SignUp.com connector. Fixture data only; no live sites."""

import base64
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
import sqlalchemy as sa
from sqlalchemy import select

from backend.db.models import (
    EventOrg,
    HoursEntry,
    Notification,
    Opportunity,
    Organization,
    Shift,
    Signup,
    Source,
    User,
)
from backend.events import EventBus
from backend.scrapers.base import ConnectorError, RawSnapshot, ShiftRecord
from backend.scrapers.signupcom import SignUpComConnector, parse_status
from backend.services import dedupe, forecast, health, kiosk, matching, sources
from backend.services.notifications import DesktopAlerts, describe
from backend.services.secrets import MemorySecretStore
from backend.services.settings_store import SettingsStore
from backend.services.sync import SyncService, check_required_fields

FIX = Path("backend/scrapers/fixtures")
SUG_URL = "https://www.signupgenius.com/go/fictional"
SUC_URL = "https://signup.com/go/fictionalWinterHelpers"
NOW = datetime.now(UTC)


def fixture_sync(db, files, bus=None):
    """SyncService whose browser connectors read saved fixtures (``files`` maps type to name)."""
    bus = bus or EventBus()

    def fetch(connector):
        if connector.source_type in files:
            data = (FIX / files[connector.source_type]).read_bytes()
            return RawSnapshot(data, "application/json", datetime(2026, 12, 1, 12).astimezone())
        return connector.fetch()

    return SyncService(db, bus, MemorySecretStore(), fetch=fetch), bus


def add_source(db, stype, url):
    with db.session() as s:
        src = Source(type=stype, label=stype, config={"url": url})
        s.add(src)
        s.flush()
        return src.id


def recorder(bus):
    events = []
    bus.subscribe(lambda n, p: events.append((n, p)))
    return events


# ----- duplicate merging -----


def test_same_shift_on_two_sites_is_merged_into_the_older_copy(db):
    files = {
        "signupgenius_web": "signupgenius_winterdrive.json",
        "signupcom": "signupcom_winterdrive.json",
    }
    sync, _ = fixture_sync(db, files)
    sync.sync_source(add_source(db, "signupgenius_web", SUG_URL))
    result = sync.sync_source(add_source(db, "signupcom", SUC_URL))
    assert result.merged == 1
    with db.session() as s:
        copies = s.scalars(select(Shift).where(Shift.merged_into_id.is_not(None))).all()
        assert len(copies) == 1
        copy = copies[0]
        original = s.get(Shift, copy.merged_into_id)
        assert "Coat Sorting" in copy.opportunity.title
        assert original.id < copy.id and original.source.type == "signupgenius_web"
        assert copy.fingerprint and len(copy.fingerprint) == 64


def test_merged_copy_is_hidden_and_original_says_where_else_it_is_listed(db):
    from backend.services import opportunities

    files = {
        "signupgenius_web": "signupgenius_winterdrive.json",
        "signupcom": "signupcom_winterdrive.json",
    }
    sync, _ = fixture_sync(db, files)
    sync.sync_source(add_source(db, "signupgenius_web", SUG_URL))
    sync.sync_source(add_source(db, "signupcom", SUC_URL))
    now = datetime(2026, 12, 20, tzinfo=UTC)
    with db.session() as s:
        cards = opportunities.search(s, {}, now)
        assert not any(c["title"].endswith("Coat Sorting") for c in cards)
        original = s.scalars(select(Shift).where(Shift.copies.any())).one()
        detail = opportunities.detail(s, original.opportunity_id, now)
        row = next(r for r in detail["shifts"] if r["id"] == original.id)
        assert row["also_on"] == ["signupcom"]


def _shift(s, title, start, source_id, lat=None, lng=None):
    org = s.scalars(select(Organization)).first() or Organization(name="Fictional Org")
    s.add(org)
    s.flush()
    opp = Opportunity(org_id=org.id, title=title, lat=lat, lng=lng)
    s.add(opp)
    s.flush()
    sh = Shift(
        opportunity_id=opp.id,
        source_id=source_id,
        starts_at=start,
        ends_at=start + timedelta(hours=2),
    )
    s.add(sh)
    s.flush()
    return sh


@pytest.mark.parametrize(
    ("title_b", "minutes", "coords", "merged"),
    [
        ("Food Drive: Coat sorting", 10, None, True),  # subset title, inside 15 minutes
        ("Coat sorting", 20, None, False),  # too far apart in time
        ("Dog walking", 0, None, False),  # different work
        ("Front desk", 5, ((40.7, -74.0), (40.705, -74.0)), True),  # same place, 0.6 km
        ("Front desk", 5, ((40.7, -74.0), (40.75, -74.0)), False),  # 5.6 km apart
    ],
)
def test_merge_rule(db, title_b, minutes, coords, merged):
    start = datetime(2027, 3, 6, 15, tzinfo=UTC)
    with db.session() as s:
        a_src, b_src = add_source(db, "csv", ""), add_source(db, "ical_feed", "")
        (la, lo), (lb, lob) = coords or ((None, None), (None, None))
        a = _shift(s, "Coat sorting", start, a_src, la, lo)
        b = _shift(s, title_b, start + timedelta(minutes=minutes), b_src, lb, lob)
        assert (dedupe.merge(s, b) is not None) is merged
        assert (b.merged_into_id == a.id) is merged


def test_rows_from_one_source_never_merge_with_each_other(db):
    start = datetime(2027, 3, 6, 15, tzinfo=UTC)
    with db.session() as s:
        src = add_source(db, "csv", "")
        _shift(s, "Coat sorting", start, src)
        twin = _shift(s, "Coat sorting", start, src)
        assert dedupe.merge(s, twin) is None


def test_copy_is_released_when_the_original_disappears(db):
    start = datetime(2027, 3, 6, 15, tzinfo=UTC)
    a_src, b_src = add_source(db, "csv", ""), add_source(db, "ical_feed", "")
    with db.session() as s:
        a = _shift(s, "Coat sorting", start, a_src)
        b = _shift(s, "Coat sorting", start, b_src)
        dedupe.merge(s, b)
        a.removed_at = NOW
        assert dedupe.release_orphans(s) == 1
        assert b.merged_into_id is None


# ----- slot alerts and desktop notifications -----


def _with_new_shift(tmp_path):
    data = json.loads((FIX / "signupgenius_winterdrive.json").read_text(encoding="utf-8"))
    data["rows"].append(
        {
            "date": "01/23/2027 (Sat.)",
            "time": "9:00am - 12:00pm",
            "item": "Food sorting",
            "slots": "1 of 6 slots filled",
            "location": "412 Maple Street Warehouse",
        }
    )
    path = tmp_path / "with_new.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_new_shift_that_fits_the_volunteer_raises_a_slot_alert(demo_db, tmp_path):
    holder = {"file": FIX / "signupgenius_winterdrive.json"}
    bus = EventBus()
    events = recorder(bus)

    def fetch(connector):
        return RawSnapshot(holder["file"].read_bytes(), "application/json", NOW)

    sync = SyncService(demo_db, bus, MemorySecretStore(), fetch=fetch)
    sid = add_source(demo_db, "signupgenius_web", SUG_URL)
    with demo_db.session() as s:  # the demo volunteer likes food and is free Saturday mornings
        s.query(Source).filter_by(id=sid).one().config = {"url": SUG_URL}
    sync.sync_source(sid)
    holder["file"] = _with_new_shift(tmp_path)
    sync.sync_source(sid)
    alerts = [p for n, p in events if n == "slot.opened"]
    assert [a["reason"] for a in alerts] == ["new"]
    assert alerts[0]["title"].endswith("Food sorting")
    with demo_db.session() as s:
        assert s.scalars(select(Notification).where(Notification.kind == "slot.opened")).all()


def test_desktop_alerts_follow_mode_and_setting(tmp_path):
    settings = SettingsStore(tmp_path / "settings.json")
    sent = []
    alerts = DesktopAlerts(settings, send=lambda t, m: sent.append((t, m)), background=False)
    slot = {
        "title": "Coat sorting",
        "org_name": "Maple Street Food Bank",
        "starts_at": "2027-01-16T14:00:00+00:00",
        "open_spots": 2,
        "reason": "reopened",
    }
    alerts("slot.opened", slot)
    alerts("forecast.at_risk", {"title": "Packing", "projected_fill": 0.4})  # volunteer mode
    assert [t for t, _ in sent] == ["A spot opened: Coat sorting"]
    settings.update({"mode": "organizer"})
    alerts("forecast.at_risk", {"title": "Packing", "org_name": "X", "projected_fill": 0.4})
    assert sent[-1][0] == "Shift at risk: Packing" and "Projected 40% full" in sent[-1][1]
    settings.update({"desktop_alerts": False})
    alerts("forecast.at_risk", {"title": "Packing", "projected_fill": 0.4})
    assert len(sent) == 2


def test_notification_text_is_plain_ascii():
    title, body = describe("slot.opened", {"title": "T", "org_name": "O", "reason": "new"})
    assert title == "New shift: T"
    assert (title + body).isascii()


def test_a_failing_notification_service_is_swallowed(tmp_path):
    def broken(title, message):
        raise RuntimeError("no notification service")

    alerts = DesktopAlerts(SettingsStore(tmp_path / "s.json"), send=broken, background=False)
    alerts("slot.opened", {"title": "T"})  # must not raise


# ----- understaffing forecast -----


def _org_with_history(s, shares):
    """An org with past shifts whose signups were in at the given share 48 hours before."""
    org = Organization(name="Fictional Shelter")
    s.add(org)
    s.flush()
    opp = Opportunity(org_id=org.id, title="Front desk")
    s.add(opp)
    s.flush()
    people = [User(display_name=f"Person {i}") for i in range(10)]
    s.add_all(people)
    s.flush()
    for i, share in enumerate(shares):
        start = NOW - timedelta(days=10 + i)
        sh = Shift(
            opportunity_id=opp.id, starts_at=start, ends_at=start + timedelta(hours=2), capacity=10
        )
        s.add(sh)
        s.flush()
        for j in range(10):  # 10 final signups; share of them already in at 48 hours
            early = j < share * 10
            s.add(
                Signup(
                    user_id=people[j].id,
                    shift_id=sh.id,
                    status="attended",
                    created_at=start - timedelta(hours=100 if early else 10),
                )
            )
    return opp


def test_projection_uses_the_organizations_fill_curve(db):
    with db.session() as s:
        opp = _org_with_history(s, [0.5, 0.5, 0.5])
        start = NOW + timedelta(hours=48)
        shift = Shift(
            opportunity_id=opp.id,
            starts_at=start,
            ends_at=start + timedelta(hours=2),
            capacity=10,
            filled=3,
        )
        s.add(shift)
        s.flush()
        p = forecast.project(shift, forecast.FillCurves(s, NOW), NOW)
        assert p.history == 3 and p.share == pytest.approx(0.5)
        assert p.projected_fill == pytest.approx(0.6)  # 3 now / half in so far = 6 of 10
        assert p.at_risk
        shift.filled = 5
        assert not forecast.project(shift, forecast.FillCurves(s, NOW), NOW).at_risk


def test_only_shifts_within_72_hours_are_flagged(db):
    with db.session() as s:
        opp = _org_with_history(s, [0.5, 0.5, 0.5])
        start = NOW + timedelta(hours=120)
        shift = Shift(
            opportunity_id=opp.id, starts_at=start, ends_at=start + timedelta(hours=2), capacity=10
        )
        s.add(shift)
        s.flush()
        p = forecast.project(shift, forecast.FillCurves(s, NOW), NOW)
        assert p.projected_fill < 0.8 and not p.at_risk


def test_too_little_history_uses_the_default_and_says_so(db):
    with db.session() as s:
        opp = _org_with_history(s, [0.5])
        start = NOW + timedelta(hours=24)
        shift = Shift(
            opportunity_id=opp.id,
            starts_at=start,
            ends_at=start + timedelta(hours=2),
            capacity=10,
            filled=5,
        )
        s.add(shift)
        s.flush()
        row = forecast.project(shift, forecast.FillCurves(s, NOW), NOW).as_dict()
        assert row["basis"] == "default" and row["history"] == 1
        assert row["projected_fill"] == pytest.approx(5 / 0.85 / 10, abs=0.01)


def test_at_risk_alert_fires_once_per_shift(demo_db):
    bus = EventBus()
    events = recorder(bus)
    with demo_db.session() as s:
        first = forecast.alert_new_risks(s, bus)
    with demo_db.session() as s:
        second = forecast.alert_new_risks(s, bus)
    assert first >= 1 and second == 0
    assert all(n == "forecast.at_risk" for n, _ in events)


# ----- volunteer matching -----


def _risky_shift(demo_db):
    with demo_db.session() as s:
        return forecast.at_risk(s)[0].shift.id


def test_matching_excludes_people_already_on_the_shift_or_busy(demo_db):
    sid = _risky_shift(demo_db)
    with demo_db.session() as s:
        result = matching.suggest(s, sid)
        on_shift = {
            su.user_id
            for su in s.scalars(
                select(Signup).where(Signup.shift_id == sid, Signup.status == "planned")
            )
        }
    ids = {m["user_id"] for m in result["matches"]}
    assert ids and not ids & on_shift
    assert result["excluded"]["signed_up"] == len(on_shift) - 0  # local profile isn't on roster
    scores = [m["score"] for m in result["matches"]]
    assert scores == sorted(scores, reverse=True) and len(scores) <= 10


def test_matching_leaves_out_people_under_the_minimum_age(demo_db):
    sid = _risky_shift(demo_db)
    with demo_db.session() as s:
        shift = s.get(Shift, sid)
        shift.opportunity.min_age = 99
        result = matching.suggest(s, sid)
    assert result["matches"] == [] and result["excluded"]["age"] > 0


def test_reasons_are_codes_the_ui_can_word():
    person = User(
        display_name="A",
        interests=["food", "kids"],
        availability={"sat": ["morning"]},
        home_lat=40.70,
        home_lng=-74.0,
    )
    org = Organization(id=1, name="O")
    opp = Opportunity(org_id=1, title="Packing", tags=["food"], lat=40.71, lng=-74.0)
    opp.org = org
    start = datetime(2027, 1, 16, 9).astimezone()  # a Saturday morning
    shift = Shift(starts_at=start, ends_at=start + timedelta(hours=2), capacity=4, filled=1)
    shift.opportunity = opp
    score, reasons = matching.score_person(person, shift, [], start - timedelta(days=2))
    assert {r["code"] for r in reasons} == {"interest", "available", "nearby"}
    assert reasons[0]["code"] == "available"  # 0.25 x 1 beats interest 0.35 x 1/2
    assert next(r for r in reasons if r["code"] == "interest")["tags"] == ["food"]
    assert 0.0 < score <= 1.0


def test_assign_refuses_full_and_source_owned_shifts(demo_db, db):
    sid = _risky_shift(demo_db)
    with demo_db.session() as s:
        result = matching.suggest(s, sid)
        best = result["matches"][0]["user_id"]
        shift = s.get(Shift, sid)
        shift.filled = shift.capacity
    from backend.errors import AppError

    with demo_db.session() as s, pytest.raises(AppError, match="already full"):
        matching.assign(s, sid, best, "Organizer")
    with demo_db.session() as s:
        shift = s.get(Shift, sid)
        shift.filled = 0
        shift.source.config = {"url": SUG_URL}
    with demo_db.session() as s, pytest.raises(AppError, match="source site"):
        matching.assign(s, sid, best, "Organizer")


# ----- QR check-in (one automatic code per event) -----


def _today_event(demo_db) -> int:
    with demo_db.session() as s:
        shift = s.scalars(select(Shift).where(Shift.external_id == "demo-today")).one()
        return shift.opportunity.event_id


def test_kiosk_makes_a_qr_code_for_each_event_today(api, demo_db):
    event_id = _today_event(demo_db)
    codes = api.kiosk_qr_codes()["data"]
    assert [c["event_id"] for c in codes] == [event_id]
    assert codes[0]["link"] == f"rallytogether://checkin?event={event_id}"
    svg = base64.b64decode(codes[0]["qr"].split(",", 1)[1])
    assert codes[0]["qr"].startswith("data:image/svg+xml;base64,") and b"<svg" in svg


def test_kiosk_has_no_codes_when_no_event_is_left(demo_db):
    with demo_db.session() as s:
        assert kiosk.event_qr_codes(s, datetime.now(UTC) + timedelta(days=400)) == []


def test_kiosk_codes_for_today_have_no_opening_time(demo_db):
    with demo_db.session() as s:
        rows = kiosk.event_qr_codes(s)
    assert rows and all(r["opens_at"] is None for r in rows)
    assert _today_event(demo_db) in {r["event_id"] for r in rows}


def test_kiosk_shows_the_next_events_code_when_nothing_is_on_today(demo_db):
    with demo_db.session() as s:
        quiet = _quiet_moment(s)
        rows = kiosk.event_qr_codes(s, quiet)
        assert len(rows) == 1
        row = rows[0]
        first = s.scalars(
            select(Shift)
            .join(Opportunity, Shift.opportunity_id == Opportunity.id)
            .where(Opportunity.event_id.is_not(None), Shift.starts_at > quiet)
            .order_by(Shift.starts_at)
        ).first()
        first_event = first.opportunity.event_id
    assert row["event_id"] == first_event
    assert row["opens_at"] is not None and row["link"].endswith(f"event={row['event_id']}")
    assert row["qr"].startswith("data:image/")


def _quiet_moment(s):
    """A time with no event shift within 12 hours but a later one still to come."""
    shifts = s.scalars(
        select(Shift)
        .join(Opportunity, Shift.opportunity_id == Opportunity.id)
        .where(Opportunity.event_id.is_not(None))
    ).all()
    window = kiosk.WINDOW
    for candidate in sorted(x.starts_at for x in shifts):
        moment = candidate - window - timedelta(minutes=30)
        busy = any(x.starts_at <= moment + window and x.ends_at >= moment - window for x in shifts)
        if not busy:
            return moment
    raise AssertionError("the demo data has no quiet gap between event shifts")


def test_scanning_the_event_code_checks_me_in_once(api, demo_db):
    event_id = _today_event(demo_db)
    info = api.get_checkin(event_id)["data"]
    assert info["shift"]["display_name"] == "Jamie Rivera" and info["shift"]["status"] != "attended"
    row = api.self_check_in(event_id)["data"]
    assert row["status"] == "attended"
    assert api.get_checkin(event_id)["data"]["shift"]["status"] == "attended"
    again = api.self_check_in(event_id)["error"]
    assert again["code"] == "CONFLICT" and "already checked in" in again["message"]
    with demo_db.session() as s:
        entry = s.scalars(select(HoursEntry).order_by(HoursEntry.id.desc())).first()
        me = s.scalars(select(User).where(User.is_local_profile)).one()
        assert entry.verification_method == "checkin" and entry.user_id == me.id


def test_scanning_an_event_im_not_on_is_refused(api, demo_db):
    with demo_db.session() as s:
        other = s.scalars(select(EventOrg).where(EventOrg.id != _today_event(demo_db))).first()
        other_id, title = other.id, other.title
    assert api.get_checkin(other_id)["data"]["shift"] is None
    err = api.self_check_in(other_id)["error"]
    assert err["code"] == "CONFLICT" and title in err["message"]
    assert api.get_checkin(999999)["error"]["code"] == "NOT_FOUND"


@pytest.mark.parametrize(
    ("link", "route"),
    [
        ("rallytogether://checkin?event=4", "/checkin/4"),
        ("RallyTogether://CheckIn?event=12", "/checkin/12"),
        ("rallytogether:checkin?event=7", "/checkin/7"),
        ("rallytogether://checkin?event=0", None),
        ("rallytogether://checkin?event=-1", None),
        ("rallytogether://checkin?event=4%2F..%2Fsettings", None),
        ("rallytogether://settings?event=4", None),
        ("https://example.org/checkin?event=4", None),
        ("", None),
    ],
)
def test_only_well_formed_checkin_links_open_a_screen(link, route):
    from backend.deeplink import parse_link

    assert parse_link(link) == route


def test_launch_link_is_handed_to_the_ui_once(api):
    from backend.deeplink import find_link, parse_link

    link = find_link(["--dev", "rallytogether://checkin?event=3"])
    api._launch_route = parse_link(link)
    assert api.take_launch_route()["data"] == "/checkin/3"
    assert api.take_launch_route()["data"] is None


class FakeWinreg:
    """Just enough of ``winreg`` to test link registration without touching the registry."""

    HKEY_CURRENT_USER = "HKCU"
    REG_SZ = 1

    def __init__(self):
        self.values: dict[tuple[str, str], str] = {}
        self.writes = 0

    class _Key:
        def __init__(self, path):
            self.path = path

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    def OpenKey(self, root, path):  # noqa: N802 - mirrors winreg
        if not any(p == path for p, _ in self.values):
            raise OSError("missing")
        return self._Key(path)

    def CreateKey(self, root, path):  # noqa: N802
        return self._Key(path)

    def QueryValueEx(self, key, name):  # noqa: N802
        return (self.values[(key.path, name)], self.REG_SZ)

    def SetValueEx(self, key, name, _reserved, _type, value):  # noqa: N802
        self.writes += 1
        self.values[(key.path, name)] = value


def test_link_type_is_registered_for_this_user_only_once():
    from backend.deeplink import launch_command, register_protocol

    reg = FakeWinreg()
    assert register_protocol(reg) is True
    command = reg.values[(r"Software\Classes\rallytogether\shell\open\command", "")]
    assert command == launch_command() and command.endswith('"%1"') and "main.py" in command
    assert reg.values[(r"Software\Classes\rallytogether", "URL Protocol")] == ""
    writes = reg.writes
    assert register_protocol(reg) is False and reg.writes == writes


def test_migrations_add_then_remove_personal_codes_and_downgrade_cleanly(tmp_path):
    from alembic import command

    from backend.db.session import _alembic_config

    engine = sa.create_engine(f"sqlite:///{tmp_path / 'old.db'}")
    cfg = _alembic_config()
    cols = lambda conn: [c["name"] for c in sa.inspect(conn).get_columns("users")]  # noqa: E731
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "d976d45e7efa")
        conn.execute(
            sa.text(
                "INSERT INTO users (role, display_name, interests, availability, settings, "
                "is_local_profile, created_at, updated_at) VALUES "
                "('volunteer', 'Old Person', '[]', '{}', '{}', 0, '2026-01-01', '2026-01-01')"
            )
        )
        command.upgrade(cfg, "3b1f0c2a9d47")
        assert conn.execute(sa.text("SELECT checkin_code FROM users")).scalar_one()
        command.upgrade(cfg, "head")
        assert "checkin_code" not in cols(conn)
        command.downgrade(cfg, "3b1f0c2a9d47")
        code = conn.execute(sa.text("SELECT checkin_code FROM users")).scalar_one()
        assert code.startswith("RT-")
        command.downgrade(cfg, "d976d45e7efa")
        assert "checkin_code" not in cols(conn)
        assert conn.execute(sa.text("SELECT display_name FROM users")).scalar_one() == "Old Person"
    engine.dispose()


# ----- scraper health monitor -----


def test_empty_required_fields_mean_the_page_needs_repair():
    good = ShiftRecord("x", "Title", NOW, NOW, "Org")
    check_required_fields([good])
    with pytest.raises(ConnectorError) as err:
        check_required_fields([good, ShiftRecord("y", "", NOW, NOW, "Org")])
    assert err.value.needs_repair and "title" in str(err.value)


def test_failed_sync_reruns_the_self_test_and_shows_in_app_state(api, demo_db):
    sid = add_source(demo_db, "signupgenius_web", SUG_URL)

    def broken(connector):
        raise ConnectorError("The signup table was not found.", needs_repair=True)

    api._sync.fetch = broken
    api.sync_source(sid)
    with demo_db.session() as s:
        src = s.get(Source, sid)
        assert src.status == "needs_repair" and src.config["self_test_ok"] is True
    state = api.get_app_state()["data"]
    assert {"id": sid, "label": "signupgenius_web"} in state["needs_repair"]


def test_startup_check_flags_sources_whose_reader_is_broken(demo_db, monkeypatch):
    sid = add_source(demo_db, "signupcom", SUC_URL)
    monkeypatch.setattr(
        health,
        "run_self_tests",
        lambda: {"signupcom": {"ok": False, "records": 0, "message": "Missing fields"}},
    )
    with demo_db.session() as s:
        health.startup_check(s)
    with demo_db.session() as s:
        src = s.get(Source, sid)
        assert src.status == "needs_repair" and "built-in test" in src.last_error
        assert health.needing_repair(s) == [{"id": sid, "label": "signupcom"}]


def test_repairing_a_link_saves_it_and_tries_once(api, demo_db):
    sid = add_source(demo_db, "signupgenius_web", "https://www.signupgenius.com/go/old")
    with demo_db.session() as s:
        s.get(Source, sid).status = "needs_repair"

    def fetch(connector):
        assert connector.config["url"] == SUG_URL
        data = (FIX / "signupgenius_winterdrive.json").read_bytes()
        return RawSnapshot(data, "application/json", NOW)

    api._sync.fetch = fetch
    out = api.repair_source(sid, {"url": SUG_URL})["data"]
    assert out["fixed"] and out["source"]["status"] == "ok"
    bad = api.repair_source(sid, {"url": "https://signup.com/go/x"})
    assert bad["error"]["code"] == "SOURCE_URL_MISMATCH"


def test_every_connector_passes_its_fixture_self_test():
    assert all(r["ok"] for r in health.run_self_tests().values())


# ----- SignUp.com connector -----


def test_signupcom_normalizes_date_groups():
    connector = SignUpComConnector({"url": SUC_URL})
    records = connector.normalize(connector.fixture_snapshot())
    assert [r.title for r in records] == [
        "Winter Drive Helpers: Coat Sorting",
        "Winter Drive Helpers: Bake sale table",
        "Winter Drive Helpers: Thank-you card writing",
    ]
    assert records[0].org_name == "Maple Street Food Bank"  # "Hosted by" is stripped
    assert (records[0].capacity, records[0].filled) == (6, 3)
    assert records[0].starts_at.hour == 9 and records[2].starts_at.hour == 14


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("3 of 6 spots filled", (6, 3)),
        ("Full - 5 of 5 spots filled", (5, 5)),
        ("4 needed", (4, 0)),
        ("Sign up now", (None, None)),
        (None, (None, None)),
    ],
)
def test_signupcom_status_text(text, expected):
    assert parse_status(text) == expected


def test_signupcom_only_accepts_signupcom_links(db):
    from backend.errors import AppError

    with db.session() as s, pytest.raises(AppError) as err:
        sources.add(s, "signupcom", {"url": SUG_URL}, MemorySecretStore())
    assert err.value.code == "SOURCE_URL_MISMATCH"
    with db.session() as s:
        added = sources.add(s, "signupcom", {"url": SUC_URL}, MemorySecretStore())
    assert added["type"] == "signupcom"


def test_signupcom_with_no_slots_needs_repair():
    snap = RawSnapshot(json.dumps({"title": "X", "groups": []}).encode(), "application/json", NOW)
    with pytest.raises(ConnectorError) as err:
        SignUpComConnector({"url": SUC_URL}).normalize(snap)
    assert err.value.needs_repair


def test_signupcom_selectors_extract_fixture_page():
    sync_api = pytest.importorskip("playwright.sync_api")
    from backend.scrapers.signupcom import EXTRACT_JS, load_selectors
    from backend.scrapers.signupgenius_web import launch_browser

    html = (FIX / "signupcom_winterdrive.html").read_text(encoding="utf-8")
    expected = json.loads((FIX / "signupcom_winterdrive.json").read_text(encoding="utf-8"))
    with sync_api.sync_playwright() as p:
        try:
            browser = launch_browser(p)
        except Exception as exc:  # no Edge/Chrome/Chromium installed
            pytest.skip(f"no browser: {exc}")
        page = browser.new_page()
        page.set_content(html)
        data = page.evaluate(EXTRACT_JS, load_selectors())
        browser.close()
    assert data["title"] == expected["title"] and data["org_name"] == expected["org_name"]
    assert data["groups"] == expected["groups"]


# ----- mobile view -----


def test_mobile_view_resizes_the_window_and_back(api):
    from backend.api import DESKTOP_SIZE, MOBILE_SIZE

    class Window:
        sizes: list[tuple[int, int]] = []

        def resize(self, width, height):
            self.sizes.append((width, height))

    api._window = Window()
    assert api.update_settings({"mobile_view": True})["data"]["mobile_view"] is True
    assert api.update_settings({"mobile_view": False})["data"]["mobile_view"] is False
    assert api._window.sizes == [MOBILE_SIZE, DESKTOP_SIZE]
    assert api.update_settings({"mobile_view": "yes"})["ok"] is False


# ----- upgrading a real, linked database (bug found on the packaged app, 2026-12-15) -----


def _downgrade_demo_db_to_first_release(db):
    """Turn a seeded head database back into one made by the first release (rev d976)."""
    from alembic import command

    from backend.db.session import _alembic_config, migration_engine

    path = db.path
    db.dispose()
    cfg = _alembic_config()
    engine = migration_engine(f"sqlite:///{path}")
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        command.downgrade(cfg, "d976d45e7efa")
    engine.dispose()
    return path


def _counts(path):
    import sqlite3

    with sqlite3.connect(path) as c:
        tables = ["users", "signups", "hours_entries", "shifts"]
        return {t: c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in tables}


def _state(path):
    import sqlite3

    with sqlite3.connect(path) as c:
        version = c.execute("SELECT version_num FROM alembic_version").fetchone()[0]
        cols = [r[1] for r in c.execute("PRAGMA table_info(users)")]
    return version, "checkin_code" in cols


def test_upgrade_keeps_every_row_when_signups_and_hours_point_at_people(demo_db):
    from backend.db.session import Database

    path = _downgrade_demo_db_to_first_release(demo_db)
    before = _counts(path)
    assert before["signups"] > 0 and before["hours_entries"] > 0  # rows that point at users
    reopened = Database(path)  # dropping a users column rebuilds the table
    reopened.dispose()
    assert _state(path) == ("7c4e2a91f0b3", False)
    assert _counts(path) == before


def test_upgrade_finishes_a_database_an_earlier_build_left_half_done(demo_db):
    import sqlite3

    from backend.db.session import Database

    path = _downgrade_demo_db_to_first_release(demo_db)
    with sqlite3.connect(path) as c:  # what the failed upgrade left: column added, rev not
        c.execute("ALTER TABLE users ADD COLUMN checkin_code VARCHAR(16)")
    assert _state(path) == ("d976d45e7efa", True)
    Database(path).dispose()
    assert _state(path) == ("7c4e2a91f0b3", False)


def test_a_failed_upgrade_changes_nothing(demo_db):
    import sqlite3

    from backend.db.session import Database, MigrationError

    path = _downgrade_demo_db_to_first_release(demo_db)
    with sqlite3.connect(path) as c:  # a signup pointing at a person who doesn't exist
        c.execute("PRAGMA foreign_keys=OFF")
        c.execute("UPDATE signups SET user_id = 99999 WHERE id = (SELECT MIN(id) FROM signups)")
    before = _counts(path)
    with pytest.raises(MigrationError, match="signups"):
        Database(path)
    assert _state(path) == ("d976d45e7efa", False)  # not even 0002's column stayed
    assert _counts(path) == before
