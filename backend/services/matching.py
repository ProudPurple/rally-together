"""Volunteer matching for short shifts (BUILD_PLAN section 7).

Runs the recommendation score from the organizer's side across the roster for one shift:

    score = 0.35 interest + 0.25 availability + 0.2 distance + 0.1 history + 0.1 urgency

* interest: shared tags (the opportunity's tags and category) over the person's interests
* availability: 1 when the start falls in their free blocks, 0 when not, 0.5 when unknown
* distance: 1 at 0 km falling to 0 at 25 km, 0.5 when either location is unknown
* history: share of their past signups with this organization that they attended
* urgency: open spots and a start within 7 days (the same for everyone on one shift)

People already on the shift, with an overlapping shift (30 minutes travel included), or under
the minimum age are left out. The top 10 come back with their two strongest reasons.
``assign`` lets an organizer add someone to a Rally-run or demo shift.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.db.models import AuditLog, Shift, Signup, User
from backend.db.repositories import ACTIVE_SIGNUP, Repo, UserRepo
from backend.errors import AppError, ErrorCode
from backend.services import conflicts
from backend.services.dashboard import fits_availability
from backend.services.dedupe import distance_km
from backend.services.organizer import reliability

WEIGHTS = {"interest": 0.35, "availability": 0.25, "distance": 0.2, "history": 0.1, "urgency": 0.1}
MAX_KM = 25.0
TOP_N = 10


def _topics(shift: Shift) -> set[str]:
    opp = shift.opportunity
    return {t.lower() for t in opp.tags} | ({opp.category.lower()} if opp.category else set())


def score_person(
    person: User, shift: Shift, history: list[Signup], now: datetime
) -> tuple[float, list[dict[str, Any]]]:
    """Return a 0-1 score and the reasons behind it, strongest first."""
    opp = shift.opportunity
    parts: dict[str, float] = {}
    reasons: list[tuple[float, dict[str, Any]]] = []

    interests = {i.lower() for i in person.interests}
    shared = sorted(interests & _topics(shift))
    parts["interest"] = len(shared) / len(interests) if interests else 0.0
    if shared:
        reasons.append((parts["interest"], {"code": "interest", "tags": shared[:2]}))

    if person.availability:
        fits = fits_availability(shift.starts_at, person.availability)
        parts["availability"] = 1.0 if fits else 0.0
        if fits:
            reasons.append((1.0, {"code": "available"}))
    else:
        parts["availability"] = 0.5

    if None not in (person.home_lat, person.home_lng, opp.lat, opp.lng):
        km = distance_km(person.home_lat, person.home_lng, opp.lat, opp.lng)  # type: ignore[arg-type]
        parts["distance"] = max(0.0, 1 - km / MAX_KM)
        if km <= 10:
            reasons.append((parts["distance"], {"code": "nearby", "km": round(km, 1)}))
    else:
        parts["distance"] = 0.5

    past = [
        su
        for su in history
        if su.shift.opportunity.org_id == opp.org_id
        and su.shift.ends_at < now
        and su.status in ("attended", "no_show")
    ]
    attended = sum(1 for su in past if su.status == "attended")
    parts["history"] = attended / len(past) if past else 0.0
    if attended:
        reasons.append((parts["history"], {"code": "history", "attended": attended}))

    open_now = (shift.capacity or 0) - (shift.filled or 0)
    parts["urgency"] = 1.0 if open_now > 0 and shift.starts_at - now <= timedelta(days=7) else 0.0

    total = sum(WEIGHTS[k] * v for k, v in parts.items())
    ordered = [r for _, r in sorted(reasons, key=lambda x: -WEIGHTS_FOR[x[1]["code"]] * x[0])]
    return total, ordered


WEIGHTS_FOR = {
    "interest": WEIGHTS["interest"],
    "available": WEIGHTS["availability"],
    "nearby": WEIGHTS["distance"],
    "history": WEIGHTS["history"],
}


def suggest(session: Session, shift_id: int, now: datetime | None = None) -> dict[str, Any]:
    """Top 10 people for a shift, with reasons and who was left out and why (counts)."""
    now = now or datetime.now(UTC)
    shift = Repo(session).get_or_404(Shift, shift_id)
    by_user: dict[int, list[Signup]] = defaultdict(list)
    for su in session.scalars(select(Signup)):
        by_user[su.user_id].append(su)
    excluded = {"signed_up": 0, "conflict": 0, "age": 0}
    rows = []
    for person in UserRepo(session).roster():
        mine = by_user[person.id]
        active = [su for su in mine if su.status in ACTIVE_SIGNUP]
        if any(su.shift_id == shift.id for su in active):
            excluded["signed_up"] += 1
            continue
        if conflicts.conflicting(shift, [su.shift for su in active]):
            excluded["conflict"] += 1
            continue
        min_age = shift.opportunity.min_age
        if min_age and person.birth_year and shift.starts_at.year - person.birth_year < min_age:
            excluded["age"] += 1
            continue
        score, reasons = score_person(person, shift, mine, now)
        rows.append(
            {
                "user_id": person.id,
                "display_name": person.display_name,
                "email": person.email,
                "score": round(score * 100),
                "reliability": reliability(mine, now),
                "reasons": reasons[:2],
            }
        )
    rows.sort(key=lambda r: (-r["score"], r["display_name"]))
    return {
        "shift_id": shift.id,
        "can_assign": shift.source is None or bool(shift.source.config.get("demo")),
        "open_spots": max(0, (shift.capacity or 0) - (shift.filled or 0)),
        "matches": rows[:TOP_N],
        "excluded": excluded,
    }


def assign(session: Session, shift_id: int, user_id: int, actor: str) -> dict[str, Any]:
    """Add a person to a Rally-run or demo shift after the same checks as matching."""
    shift = Repo(session).get_or_404(Shift, shift_id)
    person = Repo(session).get_or_404(User, user_id)
    if not (shift.source is None or shift.source.config.get("demo")):
        raise AppError(
            ErrorCode.CONFLICT,
            "This shift's signups are managed on the source site. Invite them there.",
        )
    if shift.capacity is not None and (shift.filled or 0) >= shift.capacity:
        raise AppError(ErrorCode.CONFLICT, "This shift is already full.")
    active = session.scalars(
        select(Signup).where(Signup.user_id == user_id, Signup.status.in_(ACTIVE_SIGNUP))
    ).all()
    if any(su.shift_id == shift.id for su in active):
        raise AppError(ErrorCode.CONFLICT, f"{person.display_name} is already on this shift.")
    if conflicts.conflicting(shift, [su.shift for su in active]):
        raise AppError(ErrorCode.CONFLICT, f"{person.display_name} has another shift at that time.")
    signup = Signup(user_id=user_id, shift_id=shift.id, status="planned")
    session.add(signup)
    shift.filled = (shift.filled or 0) + 1
    session.add(
        AuditLog(
            actor=actor,
            action="assign_volunteer",
            target_type="shift",
            target_id=shift.id,
            details={"user_id": user_id},
        )
    )
    session.flush()
    return {"signup_id": signup.id, "filled": shift.filled}
