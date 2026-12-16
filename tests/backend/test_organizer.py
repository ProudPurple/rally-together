"""M5 organizer core: events and shifts, attendance, verification, kiosk and sheet import."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from backend.db.models import AuditLog, HoursEntry, Shift, Signup, Source, User
from backend.errors import AppError
from backend.scrapers.csv_import import preview
from backend.services import events_admin, kiosk, ledger, organizer
from backend.services.hours import effective_entries

FIX = "backend/scrapers/fixtures/"


def code_of(fn, *args, **kwargs):
    with pytest.raises(AppError) as exc:
        fn(*args, **kwargs)
    return exc.value.code


def _event_id(s) -> int:
    return organizer.list_events(s)[0]["id"]


def test_create_event_and_shift_and_audit(demo_db):
    with demo_db.session() as s:
        ev = events_admin.save_event(
            s,
            {
                "title": "Spring Park Clean-up",
                "org_name": "Riverbend Animal Rescue",
                "starts_on": "2027-04-10",
                "ends_on": "2027-04-10",
                "location_text": "Riverbend Park",
            },
        )
        detail = events_admin.save_shift(
            s,
            {
                "event_id": ev["id"],
                "role": "Trash pickup",
                "starts_at": "2027-04-10T09:00:00-05:00",
                "ends_at": "2027-04-10T12:00:00-05:00",
                "capacity": 10,
                "min_age": 12,
            },
        )
        assert detail["shifts"][0]["role"] == "Trash pickup"
        assert detail["shifts"][0]["editable"] is True
        actions = {a.action for a in s.scalars(select(AuditLog))}
        assert {"event.created", "shift.created"} <= actions


def test_event_and_shift_validation(demo_db):
    with demo_db.session() as s:
        bad_dates = {
            "title": "X",
            "org_name": "Y",
            "starts_on": "2027-05-02",
            "ends_on": "2027-05-01",
        }
        assert code_of(events_admin.save_event, s, bad_dates) == "RANGE_START_AFTER_END"
        eid = _event_id(s)
        base = {"event_id": eid, "role": "Helper", "capacity": 5}
        backwards = {**base, "starts_at": "2027-01-01T12:00", "ends_at": "2027-01-01T09:00"}
        assert code_of(events_admin.save_shift, s, backwards) == "SHIFT_END_BEFORE_START"
        too_long = {**base, "starts_at": "2027-01-01T08:00", "ends_at": "2027-01-02T09:00"}
        assert code_of(events_admin.save_shift, s, too_long) == "SHIFT_TOO_LONG"
        huge = {
            **base,
            "capacity": 900,
            "starts_at": "2027-01-01T08:00",
            "ends_at": "2027-01-01T09:00",
        }
        assert code_of(events_admin.save_shift, s, huge) == "CAPACITY_RANGE"


def test_capacity_cannot_drop_below_signups(demo_db):
    with demo_db.session() as s:

        def active(sh):
            rows = s.scalars(select(Signup).where(Signup.shift_id == sh.id)).all()
            return sum(1 for su in rows if su.status in ("planned", "confirmed"))

        shift = next(sh for sh in s.scalars(select(Shift)) if active(sh) >= 2)
        count = active(shift)
        data = {
            "id": shift.id,
            "role": shift.opportunity.title,
            "starts_at": shift.starts_at.isoformat(),
            "ends_at": shift.ends_at.isoformat(),
            "capacity": max(1, count - 1),
        }
        assert code_of(events_admin.save_shift, s, data) == "CAPACITY_BELOW_SIGNUPS"
        data["capacity"] = count + 2
        events_admin.save_shift(s, data)
        assert s.get(Shift, shift.id).capacity == count + 2


def test_live_source_shifts_are_read_only(demo_db):
    with demo_db.session() as s:
        shift = s.scalars(select(Shift)).first()
        shift.source.config = {"path": "x.csv"}  # pretend it is a live, non-demo source
        s.flush()
        data = {
            "id": shift.id,
            "role": "Changed",
            "starts_at": shift.starts_at.isoformat(),
            "ends_at": shift.ends_at.isoformat(),
            "capacity": 50,
        }
        assert code_of(events_admin.save_shift, s, data) == "CONFLICT"


def test_duplicate_event_copies_shifts_later_without_people(demo_db):
    with demo_db.session() as s:
        eid = _event_id(s)
        original = events_admin.event_detail(s, eid)
        copy = events_admin.duplicate_event(s, eid, 14)
        assert copy["title"].endswith("(copy)")
        assert len(copy["shifts"]) == len(original["shifts"])
        assert all(not row["signups"] for row in copy["shifts"])
        first_old = datetime.fromisoformat(original["shifts"][0]["starts_at"])
        first_new = datetime.fromisoformat(copy["shifts"][0]["starts_at"])
        assert first_new - first_old == timedelta(days=14)


def test_mark_attended_credits_hours_with_organizer_name(demo_db):
    now = datetime.now(UTC)
    with demo_db.session() as s:
        organizer_name = s.scalar(select(User).where(User.is_local_profile)).display_name
        su = next(
            x
            for x in s.scalars(select(Signup).where(Signup.status == "no_show"))
            if x.shift.ends_at < now
        )
        person = events_admin.mark_attendance(s, su.id, "attended")
        assert s.get(Signup, su.id).status == "attended"
        entry = next(h for h in person["hours"] if h["shift_id"] == su.shift_id)
        assert entry["verification_method"] == "organizer"
        assert entry["verified_by"] == organizer_name
        # Marking attended twice never double-credits.
        events_admin.mark_attendance(s, su.id, "attended")
        rows = s.scalars(
            select(HoursEntry).where(
                HoursEntry.user_id == su.user_id, HoursEntry.shift_id == su.shift_id
            )
        ).all()
        assert sum(1 for h in effective_entries(list(rows)) if h.hours > 0) == 1
        # Switching to no-show voids the hours with a correction, keeping the chain valid.
        events_admin.mark_attendance(s, su.id, "no_show")
        rows = s.scalars(
            select(HoursEntry).where(
                HoursEntry.user_id == su.user_id, HoursEntry.shift_id == su.shift_id
            )
        ).all()
        assert sum(h.hours for h in effective_entries(list(rows))) == 0
        assert ledger.verify(s).ok


def test_attendance_not_before_shift_starts(demo_db):
    now = datetime.now(UTC)
    with demo_db.session() as s:
        su = next(
            x
            for x in s.scalars(select(Signup).where(Signup.status == "planned"))
            if x.shift.starts_at > now + timedelta(days=1)
        )
        assert code_of(events_admin.mark_attendance, s, su.id, "attended") == "CONFLICT"


def test_verify_self_reported_hours(demo_db):
    with demo_db.session() as s:
        organizer_name = s.scalar(select(User).where(User.is_local_profile)).display_name
        entry = s.scalar(select(HoursEntry).where(HoursEntry.verification_method == "self"))
        person = events_admin.verify_hours(s, entry.id)
        new = next(h for h in person["hours"] if h["corrects_id"] == entry.id)
        assert new["verification_method"] == "organizer"
        assert new["verified_by"] == organizer_name
        assert new["hours"] == entry.hours
        assert code_of(events_admin.verify_hours, s, entry.id) == "CONFLICT"
        assert ledger.verify(s).ok


def test_kiosk_search_check_in_and_undo(demo_db):
    with demo_db.session() as s:
        me = s.scalar(select(User).where(User.is_local_profile))
        everyone = kiosk.search(s, "")
        assert len(everyone) >= 6
        mine = kiosk.search(s, "jamie")
        assert [r["display_name"] for r in mine] == [me.display_name]
        row = kiosk.check_in(s, mine[0]["signup_id"])
        assert row["status"] == "attended"
        entries = effective_entries(
            list(s.scalars(select(HoursEntry).where(HoursEntry.user_id == me.id)))
        )
        kiosk_entry = next(
            e for e in entries if e.shift_id == s.get(Signup, row["signup_id"]).shift_id
        )
        assert kiosk_entry.verification_method == "checkin"
        assert kiosk_entry.verified_by.endswith("kiosk")
        assert kiosk_entry.hours == 3
        assert code_of(kiosk.check_in, s, row["signup_id"]) == "CONFLICT"
        kiosk.undo(s, row["signup_id"])
        entries = effective_entries(
            list(s.scalars(select(HoursEntry).where(HoursEntry.user_id == me.id)))
        )
        assert sum(e.hours for e in entries if e.shift_id == kiosk_entry.shift_id) == 0
        assert s.get(Signup, row["signup_id"]).status == "confirmed"
        assert ledger.verify(s).ok


def test_kiosk_rejects_shifts_on_other_days(demo_db):
    now = datetime.now(UTC)
    with demo_db.session() as s:
        far = next(
            x
            for x in s.scalars(select(Signup).where(Signup.status == "planned"))
            if x.shift.starts_at > now + timedelta(days=3)
        )
        assert code_of(kiosk.check_in, s, far.id) == "CONFLICT"


def test_import_sheet_groups_shifts_into_an_event(api):
    mapping = preview(FIX + "riverbend_shifts.csv")["suggested"]
    result = api.import_sheet(
        "csv",
        {
            "path": FIX + "riverbend_shifts.csv",
            "mapping": mapping,
            "org_name": "Riverbend Animal Rescue",
            "event_title": "Winter Shelter Week",
            "label": "Riverbend winter sheet",
        },
    )
    assert result["ok"], result
    assert result["data"]["sync"]["created"] >= 4
    events = api.list_events()["data"]
    event = next(e for e in events if e["title"] == "Winter Shelter Week")
    assert event["shift_count"] == result["data"]["sync"]["created"]
    detail = api.get_event(event["id"])["data"]
    assert all(row["editable"] is False for row in detail["shifts"])  # the sheet owns them


def test_import_sheet_requires_event_name(api):
    result = api.import_sheet("csv", {"path": FIX + "riverbend_shifts.csv"})
    assert not result["ok"] and result["error"]["field"] == "event_title"


def test_bridge_organizer_methods_return_envelopes(api, demo_db):
    assert api.list_orgs()["ok"]
    with demo_db.session() as s:
        user_id = s.scalar(select(Signup.user_id).where(Signup.status == "attended"))
        source_count = len(s.scalars(select(Source)).all())
    person = api.get_person(user_id)
    assert person["ok"] and person["data"]["reliability"]["counted"] >= 1
    assert source_count == 4  # three nonprofits plus the community calendar
    assert api.kiosk_search("")["ok"]
    assert api.get_event(999999)["error"]["code"] == "NOT_FOUND"
