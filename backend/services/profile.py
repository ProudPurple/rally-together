"""The local profile and the setup wizard."""

from __future__ import annotations

from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from backend.db.models import User
from backend.db.repositories import UserRepo
from backend.errors import AppError, ErrorCode
from backend.services import validation as v
from backend.services.views import profile_view

DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
PARTS = ("morning", "afternoon", "evening")
INTERESTS = (
    "food",
    "animals",
    "literacy",
    "kids",
    "tutoring",
    "outdoor",
    "sorting",
    "people",
    "events",
    "cleanup",
    "seniors",
    "environment",
)


def require_profile(session: Session) -> User:
    """Return the local profile or ask the user to finish setup."""
    user = UserRepo(session).local_profile()
    if user is None:
        raise AppError(ErrorCode.NOT_FOUND, "Finish setup first to create your profile.")
    return user


def _clean(data: dict[str, Any], today: date) -> dict[str, Any]:
    """Validate profile fields (format checks) and return cleaned values."""
    interests = data.get("interests") or []
    if not isinstance(interests, list) or any(i not in INTERESTS for i in interests):
        v.fail(v.Rule.REQUIRED, "Pick interests from the list.", "interests")
    availability = data.get("availability") or {}
    if not isinstance(availability, dict) or any(
        d not in DAYS or not isinstance(p, list) or any(x not in PARTS for x in p)
        for d, p in availability.items()
    ):
        v.fail(v.Rule.REQUIRED, "Availability must use the days and times shown.", "availability")
    goal = data.get("goal_hours")
    return {
        "display_name": v.required_text(data, "display_name", "Name", 80),
        "email": v.email(v.optional_text(data, "email", "Email", 254)),
        "birth_year": v.birth_year(data.get("birth_year"), today),
        "goal_hours": None if goal in (None, "") else v.goal_hours(goal, "goal_hours"),
        "interests": list(interests),
        "availability": {d: p for d, p in availability.items() if p},
    }


def get(session: Session) -> dict[str, Any] | None:
    """Return the profile, or ``None`` before setup."""
    user = UserRepo(session).local_profile()
    return profile_view(user) if user else None


def save(session: Session, data: dict[str, Any], today: date | None = None) -> dict[str, Any]:
    """Validate and save the profile, creating it if needed."""
    clean = _clean(data, today or date.today())
    user = UserRepo(session).local_profile()
    if user is None:
        user = User(is_local_profile=True, settings={}, **clean)
        session.add(user)
    else:
        for key, value in clean.items():
            setattr(user, key, value)
    if data.get("role") in ("volunteer", "organizer"):
        user.role = data["role"]
    session.flush()
    return profile_view(user)


def complete_setup(
    session: Session, data: dict[str, Any], today: date | None = None
) -> dict[str, Any]:
    """Save everything the wizard collected and mark setup complete."""
    result = save(session, data, today)
    user = require_profile(session)
    user.settings = {**user.settings, "setup_complete": True}
    return result


def setup_complete(session: Session) -> bool:
    """Return True once the wizard has been finished (or demo data loaded)."""
    user = UserRepo(session).local_profile()
    return bool(user and user.settings.get("setup_complete"))
