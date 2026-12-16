"""Hours log: listing, manual entries, corrections and totals over the ledger."""

from __future__ import annotations

from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from backend.db.models import HoursEntry, Organization, Shift
from backend.db.repositories import HoursRepo, OrgRepo, Repo
from backend.errors import AppError, ErrorCode
from backend.services import ledger
from backend.services import validation as v
from backend.services.profile import require_profile
from backend.services.views import hours_view


def effective_entries(entries: list[HoursEntry]) -> list[HoursEntry]:
    """Drop entries that a later correction replaced."""
    replaced = {e.corrects_id for e in entries if e.corrects_id}
    return [e for e in entries if e.id not in replaced]


def totals(entries: list[HoursEntry]) -> dict[str, float]:
    """Total, verified and self-reported hours over effective entries."""
    live = effective_entries(entries)
    verified = sum(e.hours for e in live if e.verification_method != "self")
    total = sum(e.hours for e in live)
    return {
        "total": round(total, 2),
        "verified": round(verified, 2),
        "self": round(total - verified, 2),
    }


def earned_hours(session: Session, user_id: int) -> float:
    """Return the user's total effective hours."""
    return totals(list(HoursRepo(session).for_user(user_id)))["total"]


def list_hours(session: Session, filters: dict[str, Any] | None = None) -> dict[str, Any]:
    """Return log rows (filtered), totals over all rows, and the ledger check."""
    f = filters or {}
    me = require_profile(session)
    entries = list(HoursRepo(session).for_user(me.id))
    replaced = {e.corrects_id for e in entries if e.corrects_id}
    d_from = v.parse_date(f["date_from"], "date_from") if f.get("date_from") else None
    d_to = v.parse_date(f["date_to"], "date_to") if f.get("date_to") else None
    v.date_range(d_from, d_to)
    rows = []
    for e in entries:
        if d_from and e.date < d_from or d_to and e.date > d_to:
            continue
        if f.get("org_id") and e.org_id != f["org_id"]:
            continue
        if f.get("verified") is True and e.verification_method == "self":
            continue
        shift = session.get(Shift, e.shift_id) if e.shift_id else None
        rows.append(hours_view(e, e.id in replaced, shift.opportunity.title if shift else None))
    report = ledger.verify(session)
    return {
        "entries": rows,
        "totals": totals(entries),
        "goal_hours": me.goal_hours,
        "ledger": {"ok": report.ok, "checked": report.checked, "broken_at_id": report.broken_at_id},
    }


def add_manual(session: Session, data: dict[str, Any], today: date | None = None) -> dict[str, Any]:
    """Validate and append a self-reported entry to the ledger."""
    today = today or date.today()
    me = require_profile(session)
    day = v.parse_date(data.get("date"), "date")
    hours = v.hours_value(data.get("hours"))
    note = v.optional_text(data, "note", "Note", 500)
    shift = None
    if data.get("shift_id"):
        shift = Repo(session).get_or_404(Shift, int(data["shift_id"]))
    shift_hours = (shift.ends_at - shift.starts_at).total_seconds() / 3600 if shift else None
    v.manual_hours(day, hours, today, shift_hours)
    if shift:
        org_id = shift.opportunity.org_id
    elif data.get("org_id"):
        org_id = Repo(session).get_or_404(Organization, int(data["org_id"])).id
    else:
        org_id = (
            OrgRepo(session)
            .get_or_create(v.required_text(data, "org_name", "Organization", 120))
            .id
        )
    entry = HoursEntry(
        user_id=me.id,
        shift_id=shift.id if shift else None,
        org_id=org_id,
        date=day,
        hours=hours,
        note=note,
        verification_method="self",
    )
    ledger.append(session, entry)
    return hours_view(entry, False, shift.opportunity.title if shift else None)


def correct(session: Session, entry_id: int, data: dict[str, Any]) -> dict[str, Any]:
    """Append a correction for one of the volunteer's entries instead of editing it."""
    me = require_profile(session)
    old = Repo(session).get_or_404(HoursEntry, entry_id)
    if old.user_id != me.id:
        raise AppError(ErrorCode.NOT_FOUND, "That entry was not found.")
    hours = v.hours_value(data.get("hours"))
    note = v.required_text(data, "note", "Reason for the correction", 500)
    entry = HoursEntry(
        user_id=me.id,
        shift_id=old.shift_id,
        org_id=old.org_id,
        date=old.date,
        hours=hours,
        note=note,
        verification_method="self",
        corrects_id=old.id,
    )
    ledger.append(session, entry)
    return hours_view(entry, False, None)
