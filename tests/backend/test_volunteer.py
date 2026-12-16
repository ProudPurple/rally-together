from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import select, update

from backend.db.models import HoursEntry, Opportunity, Shift, Signup
from backend.db.repositories import UserRepo
from backend.errors import AppError
from backend.services import (
    conflicts,
    dashboard,
    goals,
    hours,
    ledger,
    opportunities,
    profile,
    signups,
)
from backend.services import validation as v

NOW = datetime.now(UTC)


def code_of(fn, *args, **kwargs):
    with pytest.raises(AppError) as exc:
        fn(*args, **kwargs)
    return exc.value.code


# ---------- conflicts ----------


def test_overlap_rule_includes_travel_buffer():
    t = datetime(2027, 1, 9, 9, tzinfo=UTC)
    h = timedelta(hours=1)
    assert conflicts.overlaps(t, t + 3 * h, t + 2 * h, t + 4 * h)
    assert conflicts.overlaps(t, t + 3 * h, t + 3 * h + timedelta(minutes=20), t + 5 * h)
    assert not conflicts.overlaps(t, t + 3 * h, t + 3 * h + timedelta(minutes=45), t + 5 * h)


# ---------- validation (section 6) ----------


def test_format_checks():
    assert code_of(v.hours_value, 0.1) == "HOURS_RANGE"
    assert code_of(v.hours_value, 25) == "HOURS_RANGE"
    assert code_of(v.hours_value, "abc") == "NUMBER_FORMAT"
    assert code_of(v.capacity_value, 0) == "CAPACITY_RANGE"
    assert code_of(v.capacity_value, 501) == "CAPACITY_RANGE"
    assert code_of(v.email, "nope") == "EMAIL_FORMAT"
    assert code_of(v.https_url, "not a url") == "URL_FORMAT"
    assert code_of(v.https_url, "http://x.org") == "URL_SCHEME"
    assert code_of(v.parse_date, "2027-13-01", "date") == "DATE_FORMAT"
    assert code_of(v.required_text, {"name": " "}, "name", "Name", 10) == "REQUIRED"
    assert code_of(v.required_text, {"name": "x" * 11}, "name", "Name", 10) == "TOO_LONG"


def test_meaning_checks():
    t = datetime(2027, 1, 9, 9, tzinfo=UTC)
    today = date(2027, 1, 1)
    assert code_of(v.shift_times, t, t) == "SHIFT_END_BEFORE_START"
    assert code_of(v.shift_times, t, t + timedelta(hours=25)) == "SHIFT_TOO_LONG"
    assert code_of(v.manual_hours, date(2027, 1, 2), 2, today, None) == "HOURS_IN_FUTURE"
    assert code_of(v.manual_hours, today, 4, today, 3.0) == "HOURS_EXCEED_SHIFT"
    assert code_of(v.min_age, 2015, 14, today) == "UNDER_MIN_AGE"
    assert code_of(v.capacity_not_below, 3, 5) == "CAPACITY_BELOW_SIGNUPS"
    assert code_of(v.goal, 50, today, 10, today) == "GOAL_DATE_PAST"
    assert code_of(v.goal, 10, None, 23, today) == "GOAL_BELOW_EARNED"
    assert code_of(v.date_range, date(2027, 2, 1), date(2027, 1, 1)) == "RANGE_START_AFTER_END"
    v.min_age(2000, 14, today)
    v.capacity_not_below(5, 5)


# ---------- feed ----------


def test_search_and_filters(demo_db):
    with demo_db.session() as s:
        all_cards = opportunities.search(s, {})
        assert all_cards and all(c["next_shift"] for c in all_cards)
        animals = opportunities.search(s, {"categories": ["Animal care"]})
        assert animals and all(c["category"] == "Animal care" for c in animals)
        text = opportunities.search(s, {"text": "kitten"})
        assert all("Kitten" in c["title"] for c in text)
        assert (
            code_of(opportunities.search, s, {"date_from": "2027-02-01", "date_to": "2027-01-01"})
            == "RANGE_START_AFTER_END"
        )
        facets = opportunities.facets(s)
        assert len(facets["organizations"]) == 3


def test_detail_marks_my_signups(demo_db):
    with demo_db.session() as s:
        mine = signups.list_mine(s, {"from": NOW.isoformat()})
        assert len(mine) == 4  # three upcoming plus the shift happening today
        detail = opportunities.detail(s, mine[1]["shift"]["opportunity_id"])
        assert any(row["my_signup_id"] for row in detail["shifts"])


# ---------- signups ----------


def _free_shift(s):
    me = UserRepo(s).local_profile()
    mine = {su.shift_id for su in s.scalars(select(Signup).where(Signup.user_id == me.id))}
    for shift in s.scalars(select(Shift).order_by(Shift.starts_at)):
        if (
            shift.starts_at > NOW
            and shift.id not in mine
            and (shift.opportunity.min_age or 0) <= date.today().year - me.birth_year
            and not signups.check_conflicts(s, shift.id)
        ):
            return shift
    raise AssertionError("no free shift")


def test_record_conflict_and_cancel(demo_db):
    with demo_db.session() as s:
        shift = _free_shift(s)
        first = signups.record(s, shift.id)
        assert first["status"] == "planned"
        assert code_of(signups.record, s, shift.id) == "ALREADY_SIGNED_UP"
        clone = Shift(
            opportunity_id=shift.opportunity_id,
            starts_at=shift.starts_at + timedelta(minutes=30),
            ends_at=shift.ends_at + timedelta(minutes=30),
            capacity=5,
            filled=0,
        )
        s.add(clone)
        s.flush()
        with pytest.raises(AppError) as exc:
            signups.record(s, clone.id)
        assert exc.value.code == "SHIFT_CONFLICT"
        assert exc.value.details["conflicts"][0]["id"] == shift.id
        assert signups.check_conflicts(s, clone.id)[0]["id"] == shift.id
        confirmed = signups.record(s, clone.id, confirm_conflict=True)
        assert clone.filled == 1  # Rally-run shift: Rally keeps the count
        signups.cancel(s, confirmed["id"])
        assert clone.filled == 0
        assert signups.check_conflicts(s, clone.id)[0]["id"] == shift.id


def test_min_age_blocks_signup(demo_db):
    with demo_db.session() as s:
        me = UserRepo(s).local_profile()
        me.birth_year = date.today().year - 10
        shift = next(
            x
            for x in s.scalars(select(Shift).join(Opportunity).where(Opportunity.min_age >= 12))
            if x.starts_at > NOW
        )
        assert code_of(signups.record, s, shift.id) == "UNDER_MIN_AGE"


def test_past_shift_unavailable(demo_db):
    with demo_db.session() as s:
        past = s.scalars(select(Shift).order_by(Shift.starts_at)).first()
        assert code_of(signups.record, s, past.id) == "SHIFT_UNAVAILABLE"


# ---------- hours, ledger, goals ----------


def test_manual_hours_validation_and_totals(demo_db):
    with demo_db.session() as s:
        before = hours.list_hours(s)["totals"]
        assert before["verified"] == 23
        today = date.today()
        future = {"date": (today + timedelta(days=1)).isoformat(), "hours": 2, "org_name": "X"}
        assert code_of(hours.add_manual, s, future) == "HOURS_IN_FUTURE"
        assert (
            code_of(hours.add_manual, s, {"date": today.isoformat(), "hours": 30}) == "HOURS_RANGE"
        )
        assert code_of(hours.add_manual, s, {"date": today.isoformat(), "hours": 2}) == "REQUIRED"
        past_shift = s.scalars(select(Shift).order_by(Shift.starts_at)).first()
        too_long = {"date": today.isoformat(), "hours": 10, "shift_id": past_shift.id}
        assert code_of(hours.add_manual, s, too_long) == "HOURS_EXCEED_SHIFT"
        row = hours.add_manual(s, {"date": today.isoformat(), "hours": 2, "org_name": "Park Crew"})
        assert row["verification_method"] == "self"
        after = hours.list_hours(s)
        assert after["totals"]["self"] == before["self"] + 2
        assert after["ledger"]["ok"]


def test_correction_appends_and_supersedes(demo_db):
    with demo_db.session() as s:
        entry = hours.add_manual(
            s, {"date": date.today().isoformat(), "hours": 2, "org_name": "Park Crew"}
        )
        total_before = hours.list_hours(s)["totals"]["total"]
        hours.correct(s, entry["id"], {"hours": 1.5, "note": "Left early"})
        data = hours.list_hours(s)
        assert data["totals"]["total"] == total_before - 0.5
        assert next(e for e in data["entries"] if e["id"] == entry["id"])["superseded"]
        assert ledger.verify(s).ok


def test_ledger_catches_tampered_row(demo_db):
    with demo_db.session() as s:
        target = s.scalars(select(HoursEntry).order_by(HoursEntry.id).offset(5)).first()
        target_id = target.id
    with demo_db.engine.begin() as conn:  # edit the file directly, bypassing the app
        conn.execute(update(HoursEntry).where(HoursEntry.id == target_id).values(hours=99))
    with demo_db.session() as s:
        report = ledger.verify(s)
    assert not report.ok and report.broken_at_id == target_id


def test_goals(demo_db):
    with demo_db.session() as s:
        listed = goals.list_goals(s)
        assert listed[0]["target_hours"] == 40 and listed[0]["percent"] >= 57
        future = (date.today() + timedelta(days=30)).isoformat()
        assert (
            code_of(goals.save, s, {"name": "Too low", "target_hours": 10, "due_date": future})
            == "GOAL_BELOW_EARNED"
        )
        past = (date.today() - timedelta(days=1)).isoformat()
        assert (
            code_of(goals.save, s, {"name": "Late", "target_hours": 60, "due_date": past})
            == "GOAL_DATE_PAST"
        )
        saved = goals.save(s, {"name": "Summer", "target_hours": 60, "due_date": future})
        goals.delete(s, saved["id"])
        assert len(goals.list_goals(s)) == 1


# ---------- profile and dashboard ----------


def test_setup_on_empty_database(db):
    with db.session() as s:
        assert profile.get(s) is None
        assert code_of(profile.complete_setup, s, {"display_name": ""}) == "REQUIRED"
        assert (
            code_of(profile.complete_setup, s, {"display_name": "Sam", "email": "x"})
            == "EMAIL_FORMAT"
        )
        result = profile.complete_setup(
            s,
            {
                "role": "volunteer",
                "display_name": "Sam Demo",
                "interests": ["animals"],
                "availability": {"sat": ["morning"]},
                "goal_hours": 20,
            },
        )
        assert result["display_name"] == "Sam Demo"
        assert profile.setup_complete(s)


def test_dashboard(demo_db):
    with demo_db.session() as s:
        d = dashboard.get(s)
    assert d["hours"]["verified"] == 23
    assert len(d["next_shifts"]) == 4
    assert len(d["suggestions"]) == 3
    assert d["alerts"] and d["alerts"][0]["kind"] == "slot.opened"
    mine = {x["opportunity_id"] for x in d["next_shifts"]}
    assert not mine & {c["id"] for c in d["suggestions"]}


# ---------- bridge ----------


def test_api_conflict_error_carries_details(api, demo_db):
    with demo_db.session() as s:
        shift = _free_shift(s)
        clone = Shift(
            opportunity_id=shift.opportunity_id,
            starts_at=shift.starts_at,
            ends_at=shift.ends_at,
        )
        s.add(clone)
        s.flush()
        ids = shift.id, clone.id
    assert api.record_signup(ids[0])["ok"]
    result = api.record_signup(ids[1])
    assert result["ok"] is False
    assert result["error"]["code"] == "SHIFT_CONFLICT"
    assert result["error"]["details"]["conflicts"][0]["id"] == ids[0]
    assert api.record_signup(ids[1], True)["ok"]


def test_api_every_read_method_returns_ok(api):
    for name in (
        "get_app_state",
        "get_settings",
        "get_profile",
        "list_sources",
        "list_connector_types",
        "get_dashboard",
        "get_feed_facets",
        "search_opportunities",
        "list_my_signups",
        "list_hours",
        "verify_ledger",
        "get_goals",
        "list_events",
        "list_roster",
        "get_org_dashboard",
    ):
        result = getattr(api, name)()
        assert result["ok"], (name, result)


def test_api_settings_validation(api):
    assert api.set_mode("organizer")["data"]["mode"] == "organizer"
    assert api.set_mode("boss")["ok"] is False
    assert api.update_settings({"text_size": 200})["ok"] is False


def test_api_test_event_reaches_bus(api):
    got = []
    api._bus.subscribe(lambda n, p: got.append(n))
    api.send_test_event()
    assert got == ["test.ping"]


def test_api_export_calendar_writes_ics(api, tmp_path, monkeypatch):
    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
    (tmp_path / "Downloads").mkdir()
    result = api.export_calendar()
    assert result["ok"], result
    text = open(result["data"]["path"], encoding="utf-8").read()
    assert text.count("BEGIN:VEVENT") == 4
