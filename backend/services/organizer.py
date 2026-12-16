"""Organizer read views: events, roster with reliability, dashboard metrics.

M2 ships these read-only so organizer screens show real data; M5 adds editing.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.db.models import EventOrg, HoursEntry, Opportunity, Organization, Shift, Signup
from backend.db.repositories import UserRepo
from backend.services.hours import effective_entries


def reliability(signups: list[Signup], now: datetime) -> dict[str, Any]:
    """Attended / (signed up minus cancelled more than 24 hours ahead), over past shifts.

    The count is returned too, so "100%" from one shift isn't mistaken for a track record.
    """
    past = [s for s in signups if s.shift.ends_at < now]
    excused = [
        s
        for s in past
        if s.status == "cancelled"
        and s.cancelled_at
        and s.shift.starts_at - s.cancelled_at > timedelta(hours=24)
    ]
    counted = len(past) - len(excused)
    attended = sum(1 for s in past if s.status == "attended")
    return {
        "score": round(attended / counted, 2) if counted else None,
        "attended": attended,
        "counted": counted,
    }


def list_events(session: Session) -> list[dict[str, Any]]:
    """Return events with organization, shift count and fill."""
    rows = []
    stmt = select(EventOrg, Organization.name).join(Organization).order_by(EventOrg.starts_on)
    for event, org_name in session.execute(stmt):
        shifts = session.scalars(
            select(Shift).join(Opportunity).where(Opportunity.event_id == event.id)
        ).all()
        capacity = sum(s.capacity or 0 for s in shifts)
        filled = sum(s.filled or 0 for s in shifts)
        rows.append(
            {
                "id": event.id,
                "title": event.title,
                "org_name": org_name,
                "location_text": event.location_text,
                "starts_on": event.starts_on.isoformat(),
                "ends_on": event.ends_on.isoformat(),
                "shift_count": len(shifts),
                "capacity": capacity,
                "filled": filled,
            }
        )
    return rows


def list_roster(
    session: Session, filters: dict[str, Any] | None = None, now: datetime | None = None
) -> list[dict[str, Any]]:
    """Return roster people with verified hours and reliability, optionally filtered by text."""
    now = now or datetime.now(UTC)
    text = str((filters or {}).get("text") or "").strip().lower()
    by_user: dict[int, list[Signup]] = defaultdict(list)
    for su in session.scalars(select(Signup)):
        by_user[su.user_id].append(su)
    hours: dict[int, list[HoursEntry]] = defaultdict(list)
    for h in session.scalars(select(HoursEntry)):
        hours[h.user_id].append(h)
    rows = []
    for person in UserRepo(session).roster():
        if text and text not in f"{person.display_name} {person.email or ''}".lower():
            continue
        live = effective_entries(hours[person.id])
        rows.append(
            {
                "id": person.id,
                "display_name": person.display_name,
                "email": person.email,
                "interests": person.interests,
                "hours": round(sum(h.hours for h in live), 2),
                "signups": len(by_user[person.id]),
                "reliability": reliability(by_user[person.id], now),
            }
        )
    return rows


def dashboard(session: Session, now: datetime | None = None) -> dict[str, Any]:
    """Fill rate and open spots for upcoming shifts, at-risk shifts, and the no-show rate."""
    from backend.services import forecast  # imported here: forecast imports this module's peers

    now = now or datetime.now(UTC)
    shifts = session.scalars(
        select(Shift).where(Shift.removed_at.is_(None), Shift.merged_into_id.is_(None))
    ).all()
    upcoming = [s for s in shifts if s.starts_at > now and s.capacity]
    capacity = sum(s.capacity or 0 for s in upcoming)
    filled = sum(min(s.filled or 0, s.capacity or 0) for s in upcoming)
    risky = forecast.at_risk(session, now)
    past_signups = [
        su
        for su in session.scalars(select(Signup))
        if su.shift.ends_at < now and su.status in ("attended", "no_show")
    ]
    no_shows = sum(1 for su in past_signups if su.status == "no_show")
    return {
        "upcoming_shifts": len(upcoming),
        "fill_rate": round(filled / capacity, 2) if capacity else None,
        "open_spots": capacity - filled,
        "at_risk_count": len(risky),
        "no_show_rate": round(no_shows / len(past_signups), 2) if past_signups else None,
        "at_risk": [p.as_dict() for p in risky[:5]],
    }
