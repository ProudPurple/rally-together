"""Understaffing forecast (BUILD_PLAN section 7).

For an upcoming shift ``h`` hours away, look at the same organization's past shifts and ask:
on average, what share of each one's final signups were already in ``h`` hours before it
started? That is the fill curve at ``h``. Dividing the shift's current signups by that share
projects how full it will be at the start. A shift starting within 72 hours whose projected
fill is under 80 percent is flagged at risk.

With fewer than three past shifts to learn from, the curve falls back to a default share
(``DEFAULT_SHARE``), and the result says so, so organizers know how much to trust it.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.db.models import Notification, Opportunity, Shift, Signup
from backend.events import EventBus
from backend.services.views import iso

RISK_WINDOW = timedelta(hours=72)
RISK_THRESHOLD = 0.8
MIN_HISTORY = 3
DEFAULT_SHARE = 0.85  # assume most signups are already in when there's no history
MIN_SHARE = 0.05  # avoid dividing by a near-zero share far ahead of a shift


@dataclass(frozen=True)
class Projection:
    """The forecast for one shift."""

    shift: Shift
    hours_before: float
    share: float
    history: int
    projected_fill: float
    at_risk: bool

    def as_dict(self) -> dict[str, Any]:
        """Bridge shape (``ForecastRow`` in types.ts)."""
        opp = self.shift.opportunity
        return {
            "shift_id": self.shift.id,
            "event_id": opp.event_id,
            "title": opp.title,
            "org_name": opp.org.name,
            "starts_at": iso(self.shift.starts_at),
            "capacity": self.shift.capacity,
            "filled": self.shift.filled or 0,
            "open_spots": max(0, (self.shift.capacity or 0) - (self.shift.filled or 0)),
            "hours_before": round(self.hours_before, 1),
            "projected_fill": round(self.projected_fill, 2),
            "at_risk": self.at_risk,
            "basis": "history" if self.history >= MIN_HISTORY else "default",
            "history": self.history,
        }


def _active_at(signups: list[Signup], moment: datetime) -> int:
    """Signups that existed at ``moment`` and hadn't been cancelled yet."""
    return sum(
        1
        for su in signups
        if su.created_at <= moment and (su.cancelled_at is None or su.cancelled_at > moment)
    )


class FillCurves:
    """Past shifts and their signups per organization, loaded once per forecast run."""

    def __init__(self, session: Session, now: datetime) -> None:
        """Load every finished shift with capacity, grouped by organization."""
        rows = session.execute(
            select(Shift, Opportunity.org_id)
            .join(Opportunity)
            .where(Shift.ends_at < now, Shift.removed_at.is_(None), Shift.capacity > 0)
        ).all()
        signups: dict[int, list[Signup]] = defaultdict(list)
        for su in session.scalars(select(Signup)):
            signups[su.shift_id].append(su)
        self._past: dict[int, list[tuple[Shift, list[Signup]]]] = defaultdict(list)
        for shift, org_id in rows:
            final = _active_at(signups[shift.id], shift.starts_at)
            if final > 0:
                self._past[org_id].append((shift, signups[shift.id]))

    def share(self, org_id: int, hours_before: float) -> tuple[float, int]:
        """Average share of final signups already in ``hours_before`` the start, and n."""
        history = self._past.get(org_id, [])
        if len(history) < MIN_HISTORY:
            return DEFAULT_SHARE, len(history)
        shares = []
        for shift, sus in history:
            final = _active_at(sus, shift.starts_at)
            then = _active_at(sus, shift.starts_at - timedelta(hours=hours_before))
            shares.append(then / final)
        return max(MIN_SHARE, sum(shares) / len(shares)), len(history)


def project(shift: Shift, curves: FillCurves, now: datetime) -> Projection | None:
    """Forecast one upcoming shift, or ``None`` when it has no capacity to measure against."""
    if not shift.capacity or shift.starts_at <= now:
        return None
    hours_before = (shift.starts_at - now).total_seconds() / 3600
    share, history = curves.share(shift.opportunity.org_id, hours_before)
    projected = min(1.0, (shift.filled or 0) / share / shift.capacity)
    at_risk = hours_before <= RISK_WINDOW.total_seconds() / 3600 and projected < RISK_THRESHOLD
    return Projection(shift, hours_before, share, history, projected, at_risk)


def _upcoming(session: Session, now: datetime, event_id: int | None = None) -> list[Shift]:
    stmt = select(Shift).where(
        Shift.starts_at > now, Shift.removed_at.is_(None), Shift.merged_into_id.is_(None)
    )
    if event_id is not None:
        stmt = stmt.join(Opportunity).where(Opportunity.event_id == event_id)
    return list(session.scalars(stmt.order_by(Shift.starts_at)))


def for_event(session: Session, event_id: int, now: datetime | None = None) -> list[dict]:
    """Forecast every upcoming shift in an event."""
    now = now or datetime.now(UTC)
    curves = FillCurves(session, now)
    rows = (project(s, curves, now) for s in _upcoming(session, now, event_id))
    return [p.as_dict() for p in rows if p is not None]


def at_risk(session: Session, now: datetime | None = None) -> list[Projection]:
    """Every shift currently at risk, soonest first."""
    now = now or datetime.now(UTC)
    curves = FillCurves(session, now)
    out = [project(s, curves, now) for s in _upcoming(session, now)]
    return [p for p in out if p is not None and p.at_risk]


def alert_new_risks(session: Session, bus: EventBus, now: datetime | None = None) -> int:
    """Emit ``forecast.at_risk`` once per shift that newly crossed into at risk.

    Run by the scheduler. A notification row records each alert so restarts don't repeat it.
    """
    alerted = {
        n.payload.get("shift_id")
        for n in session.scalars(
            select(Notification).where(Notification.kind == "forecast.at_risk")
        )
    }
    count = 0
    for p in at_risk(session, now):
        if p.shift.id in alerted:
            continue
        payload = p.as_dict()
        session.add(Notification(kind="forecast.at_risk", payload=payload))
        bus.emit("forecast.at_risk", payload)
        count += 1
    session.flush()
    return count
