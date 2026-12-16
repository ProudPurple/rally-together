"""Organizer editing: events, shifts, attendance and hours verification.

Every change is written to ``audit_log`` with the organizer's name, so a nonprofit can see
who changed a shift or verified someone's hours. Shifts that come from a real outside source
are read-only here, because that site owns them; Rally-run shifts and demo shifts are editable.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.db.models import (
    AuditLog,
    EventOrg,
    HoursEntry,
    Opportunity,
    Organization,
    Shift,
    Signup,
    Source,
    User,
)
from backend.db.repositories import ACTIVE_SIGNUP, OrgRepo, Repo, SignupRepo
from backend.errors import AppError, ErrorCode
from backend.services import ledger
from backend.services import validation as v
from backend.services.hours import effective_entries
from backend.services.organizer import reliability
from backend.services.profile import require_profile
from backend.services.views import hours_view, iso, open_spots

ATTENDANCE = ("attended", "no_show")


def _audit(
    session: Session,
    actor: str,
    action: str,
    target: str,
    target_id: int,
    **details: Any,  # noqa: ANN401
) -> None:
    session.add(
        AuditLog(
            actor=actor, action=action, target_type=target, target_id=target_id, details=details
        )
    )


def actor_name(session: Session) -> str:
    """The organizer's name for audit rows and ``verified_by``."""
    return require_profile(session).display_name


_actor = actor_name


def _editable(shift: Shift) -> bool:
    """Rally-run and demo shifts can be edited; live-source shifts belong to the source site."""
    return shift.source is None or bool(shift.source.config.get("demo"))


def shift_hours(shift: Shift) -> float:
    """Length of a shift in hours, rounded to the quarter hour used by the hours ledger."""
    return round((shift.ends_at - shift.starts_at).total_seconds() / 3600 * 4) / 4


# ----- events -----


def list_orgs(session: Session) -> list[dict[str, Any]]:
    """Organizations for the event form."""
    return [{"id": o.id, "name": o.name} for o in OrgRepo(session).all()]


def event_detail(session: Session, event_id: int) -> dict[str, Any]:
    """One event with its shifts and, for each shift, the people signed up."""
    event = Repo(session).get_or_404(EventOrg, event_id)
    org = session.get(Organization, event.org_id)
    shifts = session.scalars(
        select(Shift)
        .join(Opportunity)
        .where(Opportunity.event_id == event.id, Shift.removed_at.is_(None))
        .order_by(Shift.starts_at)
    ).all()
    from backend.services import forecast  # local import: forecast reads views and models

    projections = {row["shift_id"]: row for row in forecast.for_event(session, event.id)}
    rows = []
    for shift in shifts:
        people = session.scalars(
            select(Signup).where(Signup.shift_id == shift.id).order_by(Signup.id)
        ).all()
        rows.append(
            {
                "id": shift.id,
                "role": shift.opportunity.title,
                "category": shift.opportunity.category,
                "min_age": shift.opportunity.min_age,
                "starts_at": iso(shift.starts_at),
                "ends_at": iso(shift.ends_at),
                "capacity": shift.capacity,
                "filled": shift.filled,
                "open_spots": open_spots(shift),
                "editable": _editable(shift),
                "source_label": shift.source.label if shift.source else None,
                "forecast": projections.get(shift.id),
                "signups": [
                    {
                        "id": su.id,
                        "user_id": su.user_id,
                        "display_name": su.user.display_name,
                        "status": su.status,
                    }
                    for su in people
                ],
            }
        )
    return {
        "id": event.id,
        "title": event.title,
        "description": event.description,
        "location_text": event.location_text,
        "org_id": event.org_id,
        "org_name": org.name if org else "",
        "starts_on": event.starts_on.isoformat(),
        "ends_on": event.ends_on.isoformat(),
        "shifts": rows,
    }


def save_event(session: Session, data: dict[str, Any]) -> dict[str, Any]:
    """Create or update an event (format checks, then start date not after end date)."""
    actor = _actor(session)
    title = v.required_text(data, "title", "Event name", 160)
    org_name = v.required_text(data, "org_name", "Organization", 120)
    starts_on = v.parse_date(data.get("starts_on"), "starts_on", "Start date")
    ends_on = v.parse_date(data.get("ends_on"), "ends_on", "End date")
    v.date_range(starts_on, ends_on)
    org = OrgRepo(session).get_or_create(org_name)
    fields = {
        "org_id": org.id,
        "title": title,
        "description": v.optional_text(data, "description", "Description", 2000),
        "location_text": v.optional_text(data, "location_text", "Location", 240),
        "starts_on": starts_on,
        "ends_on": ends_on,
    }
    if data.get("id"):
        event = Repo(session).get_or_404(EventOrg, int(data["id"]))
        for key, value in fields.items():
            setattr(event, key, value)
        action = "event.updated"
    else:
        event = EventOrg(**fields)
        session.add(event)
        action = "event.created"
    session.flush()
    _audit(session, actor, action, "event", event.id, title=title)
    return event_detail(session, event.id)


def duplicate_event(session: Session, event_id: int, days: int = 7) -> dict[str, Any]:
    """Copy an event and its shifts ``days`` later, as Rally-run shifts with nobody signed up."""
    actor = _actor(session)
    if not 1 <= days <= 365:
        v.fail(v.Rule.NUMBER_FORMAT, "Move the copy between 1 and 365 days later.", "days")
    old = Repo(session).get_or_404(EventOrg, event_id)
    delta = timedelta(days=days)
    new = EventOrg(
        org_id=old.org_id,
        title=f"{old.title} (copy)",
        description=old.description,
        location_text=old.location_text,
        starts_on=old.starts_on + delta,
        ends_on=old.ends_on + delta,
    )
    session.add(new)
    session.flush()
    for opp in session.scalars(select(Opportunity).where(Opportunity.event_id == old.id)):
        copy = Opportunity(
            org_id=opp.org_id,
            event_id=new.id,
            title=opp.title,
            description=opp.description,
            category=opp.category,
            location_text=opp.location_text,
            lat=opp.lat,
            lng=opp.lng,
            min_age=opp.min_age,
            tags=list(opp.tags),
        )
        session.add(copy)
        session.flush()
        for shift in opp.shifts:
            if shift.removed_at is None:
                session.add(
                    Shift(
                        opportunity_id=copy.id,
                        starts_at=shift.starts_at + delta,
                        ends_at=shift.ends_at + delta,
                        capacity=shift.capacity,
                        filled=0,
                    )
                )
    session.flush()
    _audit(session, actor, "event.duplicated", "event", new.id, from_event=old.id, days=days)
    return event_detail(session, new.id)


# ----- shifts -----


def save_shift(session: Session, data: dict[str, Any]) -> dict[str, Any]:
    """Create or update a shift in an event.

    Meaning checks: the shift ends after it starts and lasts at most 24 hours, and its
    capacity is never set below the number of people already signed up.
    """
    actor = _actor(session)
    role = v.required_text(data, "role", "Role", 160)
    starts_at = v.parse_datetime(data.get("starts_at"), "starts_at", "Start")
    ends_at = v.parse_datetime(data.get("ends_at"), "ends_at", "End")
    capacity = v.capacity_value(data.get("capacity"))
    min_age_raw = data.get("min_age")
    min_age = None
    if min_age_raw not in (None, ""):
        min_age = int(v.number(min_age_raw, "min_age", "Minimum age"))
        if not 0 <= min_age <= 99:
            v.fail(v.Rule.AGE_RANGE, "Minimum age must be a whole number from 0 to 99.", "min_age")
    v.shift_times(starts_at, ends_at)

    if data.get("id"):
        shift = Repo(session).get_or_404(Shift, int(data["id"]))
        if not _editable(shift):
            raise AppError(
                ErrorCode.CONFLICT,
                "This shift comes from a connected signup site. Change it there; "
                "Rally Together will pick it up on the next sync.",
            )
        v.capacity_not_below(capacity, SignupRepo(session).count_active(shift.id))
        opp = shift.opportunity
        if opp.title != role:
            opp.title = role
        opp.min_age = min_age
        shift.starts_at, shift.ends_at, shift.capacity = starts_at, ends_at, capacity
        action = "shift.updated"
    else:
        event = Repo(session).get_or_404(EventOrg, int(data.get("event_id") or 0))
        opp = session.scalar(
            select(Opportunity).where(Opportunity.event_id == event.id, Opportunity.title == role)
        )
        if opp is None:
            opp = Opportunity(
                org_id=event.org_id,
                event_id=event.id,
                title=role,
                category=v.optional_text(data, "category", "Category", 60),
                location_text=event.location_text,
                min_age=min_age,
                tags=[],
            )
            session.add(opp)
            session.flush()
        shift = Shift(
            opportunity_id=opp.id,
            starts_at=starts_at,
            ends_at=ends_at,
            capacity=capacity,
            filled=0,
        )
        session.add(shift)
        action = "shift.created"
    session.flush()
    _audit(session, actor, action, "shift", shift.id, role=role, capacity=capacity)
    event_id = shift.opportunity.event_id
    assert event_id is not None
    return event_detail(session, event_id)


# ----- roster people, attendance and verification -----


def person_detail(session: Session, user_id: int, now: datetime | None = None) -> dict[str, Any]:
    """A roster person: their signups, hours with who verified them, and reliability."""
    now = now or datetime.now(UTC)
    person = Repo(session).get_or_404(User, user_id)
    signups = session.scalars(
        select(Signup).join(Shift).where(Signup.user_id == user_id).order_by(Shift.starts_at.desc())
    ).all()
    entries = session.scalars(
        select(HoursEntry).where(HoursEntry.user_id == user_id).order_by(HoursEntry.date.desc())
    ).all()
    live = effective_entries(list(entries))
    live_ids = {e.id for e in live}
    return {
        "id": person.id,
        "display_name": person.display_name,
        "email": person.email,
        "interests": person.interests,
        "reliability": reliability(list(signups), now),
        "signups": [
            {
                "id": su.id,
                "shift_id": su.shift_id,
                "title": su.shift.opportunity.title,
                "org_name": su.shift.opportunity.org.name,
                "starts_at": iso(su.shift.starts_at),
                "ends_at": iso(su.shift.ends_at),
                "status": su.status,
                "past": su.shift.ends_at < now,
            }
            for su in signups
        ],
        "hours": [hours_view(e, e.id not in live_ids, e.note) for e in entries if e.id in live_ids],
        "total_hours": round(sum(e.hours for e in live), 2),
    }


def _has_hours_for(session: Session, user_id: int, shift_id: int) -> bool:
    entries = session.scalars(
        select(HoursEntry).where(HoursEntry.user_id == user_id, HoursEntry.shift_id == shift_id)
    ).all()
    return any(e.hours > 0 for e in effective_entries(list(entries)))


def credit_shift(
    session: Session, signup: Signup, method: str, verified_by: str
) -> HoursEntry | None:
    """Append a verified hours entry for an attended shift (once per person per shift)."""
    if _has_hours_for(session, signup.user_id, signup.shift_id):
        return None
    shift = signup.shift
    entry = HoursEntry(
        user_id=signup.user_id,
        shift_id=shift.id,
        org_id=shift.opportunity.org_id,
        date=shift.starts_at.astimezone().date(),
        hours=shift_hours(shift),
        verified_by=verified_by,
        verification_method=method,
    )
    return ledger.append(session, entry)


def mark_attendance(
    session: Session, signup_id: int, status: str, now: datetime | None = None
) -> dict[str, Any]:
    """Record attended or no-show for a past or current shift; attended credits verified hours."""
    now = now or datetime.now(UTC)
    actor = _actor(session)
    if status not in ATTENDANCE:
        v.fail(v.Rule.REQUIRED, "Choose attended or no-show.", "status")
    signup = Repo(session).get_or_404(Signup, signup_id)
    if signup.shift.starts_at > now:
        raise AppError(ErrorCode.CONFLICT, "Attendance can be recorded once the shift has started.")
    if signup.status == "cancelled":
        raise AppError(
            ErrorCode.CONFLICT, "This person cancelled, so there is no attendance to record."
        )
    was_counted = signup.status in ACTIVE_SIGNUP or signup.status in ATTENDANCE
    signup.status = status
    if status == "attended":
        signup.checked_in_at = signup.checked_in_at or now
        credit_shift(session, signup, "organizer", actor)
    else:
        _void_shift_hours(session, signup, f"Marked no-show by {actor}")
    if not was_counted:
        signup.shift.filled = (signup.shift.filled or 0) + 1
    _audit(session, actor, f"attendance.{status}", "signup", signup.id)
    session.flush()
    return person_detail(session, signup.user_id, now)


def _void_shift_hours(session: Session, signup: Signup, note: str) -> None:
    """Append zero-hour corrections for a shift's credited hours (the ledger never edits)."""
    entries = session.scalars(
        select(HoursEntry).where(
            HoursEntry.user_id == signup.user_id, HoursEntry.shift_id == signup.shift_id
        )
    ).all()
    for entry in effective_entries(list(entries)):
        if entry.hours > 0:
            ledger.append(
                session,
                HoursEntry(
                    user_id=entry.user_id,
                    shift_id=entry.shift_id,
                    org_id=entry.org_id,
                    date=entry.date,
                    hours=0,
                    note=note,
                    verified_by=entry.verified_by,
                    verification_method=entry.verification_method,
                    corrects_id=entry.id,
                ),
            )


def verify_hours(session: Session, entry_id: int) -> dict[str, Any]:
    """Confirm a self-reported entry: append a copy verified by this organizer."""
    actor = _actor(session)
    old = Repo(session).get_or_404(HoursEntry, entry_id)
    replaced = session.scalar(select(HoursEntry.id).where(HoursEntry.corrects_id == old.id))
    if replaced is not None:
        raise AppError(ErrorCode.CONFLICT, "That entry was already replaced by a correction.")
    if old.verification_method != "self":
        raise AppError(ErrorCode.CONFLICT, "Those hours are already verified.")
    ledger.append(
        session,
        HoursEntry(
            user_id=old.user_id,
            shift_id=old.shift_id,
            org_id=old.org_id,
            date=old.date,
            hours=old.hours,
            note=old.note,
            verified_by=actor,
            verification_method="organizer",
            corrects_id=old.id,
        ),
    )
    _audit(session, actor, "hours.verified", "hours_entry", old.id, hours=old.hours)
    session.flush()
    return person_detail(session, old.user_id)


def attach_to_event(session: Session, source: Source) -> list[int]:
    """Group an imported sheet's shifts under an organizer event, one per organization.

    Called after each sync of a source added through "Import existing sheet". The event's
    dates widen to cover every shift, and opportunities not yet in an event join it.
    """
    title = str(source.config.get("event_title") or "")
    shifts = session.scalars(
        select(Shift).where(Shift.source_id == source.id, Shift.removed_at.is_(None))
    ).all()
    by_org: dict[int, list[Shift]] = {}
    for shift in shifts:
        by_org.setdefault(shift.opportunity.org_id, []).append(shift)
    event_ids = []
    for org_id, group in by_org.items():
        first = min(s.starts_at for s in group).astimezone().date()
        last = max(s.ends_at for s in group).astimezone().date()
        event = session.scalar(
            select(EventOrg).where(EventOrg.org_id == org_id, EventOrg.title == title)
        )
        if event is None:
            event = EventOrg(org_id=org_id, title=title, starts_on=first, ends_on=last)
            session.add(event)
            session.flush()
        event.starts_on, event.ends_on = min(event.starts_on, first), max(event.ends_on, last)
        for shift in group:
            if shift.opportunity.event_id is None:
                shift.opportunity.event_id = event.id
                event.location_text = event.location_text or shift.opportunity.location_text
        event_ids.append(event.id)
    session.flush()
    return event_ids
