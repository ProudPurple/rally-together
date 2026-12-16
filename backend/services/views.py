"""Turn ORM rows into the plain dicts the bridge returns (the shapes in ``types.ts``)."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime
from typing import Any

from backend.db.models import HoursEntry, Opportunity, Shift, Signup, Source, User


def iso(dt: datetime | None) -> str | None:
    """Format an aware datetime as ISO 8601 (UTC offset included)."""
    return dt.isoformat() if dt else None


def open_spots(shift: Shift) -> int | None:
    """Return remaining spots, or ``None`` when the source doesn't publish capacity."""
    if shift.capacity is None:
        return None
    return max(0, shift.capacity - (shift.filled or 0))


def shift_brief(shift: Shift) -> dict[str, Any]:
    """Minimal shift info used inside conflict lists and alerts."""
    return {
        "id": shift.id,
        "title": shift.opportunity.title,
        "org_name": shift.opportunity.org.name,
        "starts_at": iso(shift.starts_at),
        "ends_at": iso(shift.ends_at),
    }


def shift_view(
    shift: Shift,
    my_signup: Signup | None = None,
    conflicts: Iterable[Shift] = (),
    eligible: bool = True,
) -> dict[str, Any]:
    """Full shift row for tables, calendars and detail pages."""
    opp = shift.opportunity
    return {
        **shift_brief(shift),
        "opportunity_id": opp.id,
        "location_text": opp.location_text,
        "category": opp.category,
        "min_age": opp.min_age,
        "capacity": shift.capacity,
        "filled": shift.filled,
        "open_spots": open_spots(shift),
        "source_url": shift.source_url,
        "source_type": shift.source.type if shift.source else "rally",
        "removed": shift.removed_at is not None,
        # Other sites listing the same shift (duplicates merged into this one).
        "also_on": sorted(
            {c.source.label for c in shift.copies if c.source and c.removed_at is None}
        ),
        "my_signup_id": my_signup.id if my_signup else None,
        "my_status": my_signup.status if my_signup else None,
        "conflicts": [shift_brief(c) for c in conflicts],
        "eligible": eligible,
    }


def source_view(source: Source) -> dict[str, Any]:
    """Source row with health fields. Config is returned without secrets (none are stored)."""
    return {
        "id": source.id,
        "type": source.type,
        "label": source.label,
        "config": source.config,
        "status": source.status,
        "fail_count": source.fail_count,
        "last_error": source.last_error,
        "last_sync_at": iso(source.last_sync_at),
        "last_success_at": iso(source.last_success_at),
        "is_demo": bool(source.config.get("demo")),
    }


def opportunity_card(
    opp: Opportunity, upcoming: list[Shift], interests: Iterable[str] = ()
) -> dict[str, Any]:
    """Discover-feed card for an opportunity and its upcoming shifts (sorted by start)."""
    spots = [open_spots(s) for s in upcoming]
    known = [s for s in spots if s is not None]
    source = next((s.source for s in upcoming if s.source), None)
    nxt = upcoming[0] if upcoming else None
    return {
        "id": opp.id,
        "title": opp.title,
        "description": opp.description,
        "org_id": opp.org_id,
        "org_name": opp.org.name,
        "category": opp.category,
        "tags": opp.tags,
        "location_text": opp.location_text,
        "min_age": opp.min_age,
        "source_type": source.type if source else "rally",
        "source_label": source.label if source else "Rally Together",
        "next_shift": None
        if nxt is None
        else {"id": nxt.id, "starts_at": iso(nxt.starts_at), "ends_at": iso(nxt.ends_at)},
        "upcoming_shifts": len(upcoming),
        "open_spots_total": sum(known) if known else None,
        "interest_match": sorted(set(opp.tags) & set(interests)),
    }


def hours_view(entry: HoursEntry, superseded: bool, shift_title: str | None) -> dict[str, Any]:
    """Hours log row."""
    return {
        "id": entry.id,
        "date": entry.date.isoformat(),
        "hours": entry.hours,
        "org_id": entry.org_id,
        "org_name": entry.org.name if entry.org else None,
        "shift_id": entry.shift_id,
        "shift_title": shift_title,
        "note": entry.note,
        "verification_method": entry.verification_method,
        "verified_by": entry.verified_by,
        "corrects_id": entry.corrects_id,
        "superseded": superseded,
        "hash": entry.hash,
    }


def profile_view(user: User) -> dict[str, Any]:
    """Local profile for the Settings and wizard screens."""
    return {
        "id": user.id,
        "role": user.role,
        "display_name": user.display_name,
        "email": user.email,
        "birth_year": user.birth_year,
        "goal_hours": user.goal_hours,
        "interests": user.interests,
        "availability": user.availability,
    }
