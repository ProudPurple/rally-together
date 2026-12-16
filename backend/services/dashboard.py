"""Volunteer home dashboard."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session

from backend.db.models import Notification
from backend.db.repositories import ACTIVE_SIGNUP, HoursRepo, NotificationRepo, SignupRepo
from backend.services import goals, opportunities
from backend.services.hours import totals
from backend.services.profile import require_profile
from backend.services.views import shift_view

PART_HOURS = {"morning": (5, 12), "afternoon": (12, 17), "evening": (17, 23)}
WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


def fits_availability(starts_at: datetime, availability: dict[str, list[str]]) -> bool:
    """Return True when a shift's local start falls in one of the volunteer's free blocks."""
    local = starts_at.astimezone()
    parts = availability.get(WEEKDAYS[local.weekday()], [])
    return any(PART_HOURS[p][0] <= local.hour < PART_HOURS[p][1] for p in parts)


def notification_view(n: Notification) -> dict[str, Any]:
    """Alert row."""
    return {
        "id": n.id,
        "kind": n.kind,
        "payload": n.payload,
        "created_at": n.created_at.isoformat(),
        "read": n.read_at is not None,
    }


def get(session: Session, now: datetime | None = None) -> dict[str, Any]:
    """Return next shifts, hour totals, goals, three suggestions and recent alerts.

    Suggestions here are a simple interest and availability match; the weighted
    recommendation score arrives in M9.
    """
    now = now or datetime.now(UTC)
    me = require_profile(session)
    upcoming = SignupRepo(session).for_user(me.id, start=now, statuses=ACTIVE_SIGNUP)
    mine = {su.shift.opportunity_id for su in upcoming}
    cards = [c for c in opportunities.search(session, {}, now) if c["id"] not in mine]

    def score(card: dict[str, Any]) -> tuple[int, int]:
        nxt = datetime.fromisoformat(card["next_shift"]["starts_at"])
        return (len(card["interest_match"]), int(fits_availability(nxt, me.availability)))

    suggestions = sorted(cards, key=score, reverse=True)[:3]
    for card in suggestions:
        nxt = datetime.fromisoformat(card["next_shift"]["starts_at"])
        card["reasons"] = (
            [f"matches_interest:{t}" for t in card["interest_match"][:2]]
            + (["fits_availability"] if fits_availability(nxt, me.availability) else [])
        )[:2]
    return {
        "display_name": me.display_name,
        "next_shifts": [shift_view(su.shift, su) for su in upcoming[:5]],
        "hours": totals(list(HoursRepo(session).for_user(me.id))),
        "goal_hours": me.goal_hours,
        "goals": goals.list_goals(session),
        "suggestions": suggestions,
        "alerts": [
            notification_view(n) for n in NotificationRepo(session).recent(5, kind="slot.opened")
        ],
    }
