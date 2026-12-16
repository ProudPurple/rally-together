"""Recording, cancelling and listing the local volunteer's signups.

Rally only records that the volunteer signed up (or already joined on the source site);
it never submits a signup to an outside site.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy.orm import Session

from backend.db.models import Shift, Signup
from backend.db.repositories import ACTIVE_SIGNUP, Repo, SignupRepo
from backend.errors import AppError, ErrorCode
from backend.services import conflicts
from backend.services import validation as v
from backend.services.opportunities import my_active_shifts
from backend.services.profile import require_profile
from backend.services.views import shift_brief, shift_view


def _range(rng: dict[str, Any] | None) -> tuple[datetime | None, datetime | None]:
    rng = rng or {}
    start = v.parse_datetime(rng["from"], "from", "Start") if rng.get("from") else None
    end = v.parse_datetime(rng["to"], "to", "End") if rng.get("to") else None
    if start and end and start > end:
        v.fail(v.Rule.RANGE_START_AFTER_END, "The start date must be before the end date.", "to")
    return start, end


def list_mine(session: Session, rng: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Return the volunteer's signups (any status) overlapping the optional range."""
    me = require_profile(session)
    start, end = _range(rng)
    active = my_active_shifts(session, me)
    out = []
    for su in SignupRepo(session).for_user(me.id, start, end):
        clashes = conflicts.conflicting(su.shift, active) if su.status in ACTIVE_SIGNUP else []
        out.append(
            {
                "id": su.id,
                "status": su.status,
                "checked_in_at": su.checked_in_at.isoformat() if su.checked_in_at else None,
                "shift": shift_view(su.shift, su, clashes),
            }
        )
    return out


def check_conflicts(session: Session, shift_id: int) -> list[dict[str, Any]]:
    """Return the volunteer's active shifts that clash with ``shift_id``."""
    me = require_profile(session)
    shift = Repo(session).get_or_404(Shift, shift_id)
    mine = [s for s in my_active_shifts(session, me) if s.id != shift_id]
    return [shift_brief(c) for c in conflicts.conflicting(shift, mine)]


def record(
    session: Session,
    shift_id: int,
    confirm_conflict: bool = False,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Record a signup after the meaning checks: available, not duplicate, age, conflicts."""
    now = now or datetime.now(UTC)
    me = require_profile(session)
    repo = SignupRepo(session)
    shift = repo.get_or_404(Shift, shift_id)
    if shift.removed_at is not None or shift.ends_at <= now:
        v.fail(v.Rule.SHIFT_UNAVAILABLE, "This shift is no longer available.", "shift_id")
    if repo.active_for(me.id, shift_id):
        v.fail(v.Rule.ALREADY_SIGNED_UP, "You're already signed up for this shift.", "shift_id")
    v.min_age(me.birth_year, shift.opportunity.min_age, date.today())
    clashes = conflicts.conflicting(shift, my_active_shifts(session, me))
    if clashes and not confirm_conflict:
        v.fail(
            v.Rule.SHIFT_CONFLICT,
            "This shift overlaps another shift you signed up for "
            "(including 30 minutes of travel time).",
            "shift_id",
            conflicts=[shift_brief(c) for c in clashes],
        )
    signup = Signup(user_id=me.id, shift_id=shift.id, status="planned")
    session.add(signup)
    if shift.source_id is None:  # Rally-run shift: Rally owns the count
        shift.filled = (shift.filled or 0) + 1
    session.flush()
    return {"id": signup.id, "status": signup.status, "shift": shift_view(shift, signup)}


def cancel(session: Session, signup_id: int, now: datetime | None = None) -> dict[str, Any]:
    """Cancel a planned or confirmed signup."""
    me = require_profile(session)
    signup = Repo(session).get_or_404(Signup, signup_id)
    if signup.user_id != me.id:
        raise AppError(ErrorCode.NOT_FOUND, "That signup was not found.")
    if signup.status not in ACTIVE_SIGNUP:
        raise AppError(ErrorCode.CONFLICT, "Only upcoming signups can be cancelled.")
    signup.status = "cancelled"
    signup.cancelled_at = now or datetime.now(UTC)
    if signup.shift.source_id is None and signup.shift.filled:
        signup.shift.filled -= 1
    return {"id": signup.id, "status": signup.status}
