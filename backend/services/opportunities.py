"""Discover feed: search and filter opportunities, and build the detail page."""

from __future__ import annotations

from datetime import UTC, date, datetime, time
from typing import Any

from sqlalchemy.orm import Session

from backend.db.models import Opportunity, Shift, User
from backend.db.repositories import ACTIVE_SIGNUP, OpportunityRepo, SignupRepo, UserRepo
from backend.services import conflicts
from backend.services import validation as v
from backend.services.views import opportunity_card, shift_view


def _upcoming(opp: Opportunity, now: datetime) -> list[Shift]:
    shifts = [
        s
        for s in opp.shifts
        if s.removed_at is None and s.merged_into_id is None and s.starts_at > now
    ]
    return sorted(shifts, key=lambda s: s.starts_at)


def _local_day_bounds(d: date, end: bool) -> datetime:
    return datetime.combine(d, time.max if end else time.min).astimezone()


def search(
    session: Session, filters: dict[str, Any] | None = None, now: datetime | None = None
) -> list[dict[str, Any]]:
    """Return opportunity cards with at least one upcoming shift matching ``filters``.

    Filters: ``text``, ``categories``, ``org_ids``, ``source_types``, ``date_from``,
    ``date_to`` (ISO dates), ``open_only``.
    """
    f = filters or {}
    now = now or datetime.now(UTC)
    d_from = v.parse_date(f["date_from"], "date_from", "From date") if f.get("date_from") else None
    d_to = v.parse_date(f["date_to"], "date_to", "To date") if f.get("date_to") else None
    v.date_range(d_from, d_to)
    text = str(f.get("text") or "").strip().lower()
    me = UserRepo(session).local_profile()
    interests = me.interests if me else []

    cards = []
    for opp in OpportunityRepo(session).all_with_org():
        shifts = _upcoming(opp, now)
        if d_from:
            shifts = [s for s in shifts if s.ends_at >= _local_day_bounds(d_from, end=False)]
        if d_to:
            shifts = [s for s in shifts if s.starts_at <= _local_day_bounds(d_to, end=True)]
        if f.get("open_only"):
            shifts = [s for s in shifts if s.capacity is None or (s.filled or 0) < s.capacity]
        if f.get("source_types"):
            shifts = [
                s for s in shifts if (s.source.type if s.source else "rally") in f["source_types"]
            ]
        if not shifts:
            continue
        if f.get("categories") and opp.category not in f["categories"]:
            continue
        if f.get("org_ids") and opp.org_id not in f["org_ids"]:
            continue
        haystack = " ".join(
            [opp.title, opp.description or "", opp.org.name, opp.location_text or "", *opp.tags]
        ).lower()
        if text and text not in haystack:
            continue
        cards.append(opportunity_card(opp, shifts, interests))
    cards.sort(key=lambda c: c["next_shift"]["starts_at"])
    return cards


def facets(session: Session) -> dict[str, Any]:
    """Return the filter choices (organizations, categories, source types) for the panel."""
    opps = OpportunityRepo(session).all_with_org()
    orgs = {o.org_id: o.org.name for o in opps}
    return {
        "organizations": [
            {"id": i, "name": n} for i, n in sorted(orgs.items(), key=lambda x: x[1])
        ],
        "categories": sorted({o.category for o in opps if o.category}),
        "source_types": sorted(
            {s.source.type if s.source else "rally" for o in opps for s in o.shifts}
        ),
    }


def my_active_shifts(session: Session, user: User) -> list[Shift]:
    """Return shifts the user is planned or confirmed for."""
    return [su.shift for su in SignupRepo(session).for_user(user.id, statuses=ACTIVE_SIGNUP)]


def detail(session: Session, opp_id: int, now: datetime | None = None) -> dict[str, Any]:
    """Return an opportunity card plus its upcoming shifts with conflict and signup info."""
    now = now or datetime.now(UTC)
    repo = OpportunityRepo(session)
    opp = repo.get_or_404(Opportunity, opp_id)
    me = UserRepo(session).local_profile()
    upcoming = _upcoming(opp, now)
    mine = my_active_shifts(session, me) if me else []
    signups = SignupRepo(session)
    today = date.today()
    rows = []
    for shift in upcoming:
        my_signup = signups.active_for(me.id, shift.id) if me else None
        clashes = [] if my_signup else conflicts.conflicting(shift, mine)
        eligible = True
        if me and opp.min_age and me.birth_year:
            eligible = today.year - me.birth_year >= opp.min_age
        rows.append(shift_view(shift, my_signup, clashes, eligible))
    return {**opportunity_card(opp, upcoming, me.interests if me else []), "shifts": rows}
