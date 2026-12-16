"""Hours goals with progress."""

from __future__ import annotations

from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from backend.db.models import Goal
from backend.db.repositories import GoalRepo, Repo
from backend.errors import AppError, ErrorCode
from backend.services import validation as v
from backend.services.hours import earned_hours
from backend.services.profile import require_profile


def _view(goal: Goal, earned: float) -> dict[str, Any]:
    return {
        "id": goal.id,
        "name": goal.name,
        "target_hours": goal.target_hours,
        "due_date": goal.due_date.isoformat() if goal.due_date else None,
        "earned": earned,
        "percent": min(100, round(100 * earned / goal.target_hours)),
    }


def list_goals(session: Session) -> list[dict[str, Any]]:
    """Return goals with hours earned so far."""
    me = require_profile(session)
    earned = earned_hours(session, me.id)
    return [_view(g, earned) for g in GoalRepo(session).for_user(me.id)]


def save(session: Session, data: dict[str, Any], today: date | None = None) -> dict[str, Any]:
    """Create or update a goal after format and meaning checks."""
    today = today or date.today()
    me = require_profile(session)
    name = v.required_text(data, "name", "Goal name", 120)
    target = v.goal_hours(data.get("target_hours"))
    due = v.parse_date(data["due_date"], "due_date", "Goal date") if data.get("due_date") else None
    earned = earned_hours(session, me.id)
    v.goal(target, due, earned, today)
    if data.get("id"):
        goal = Repo(session).get_or_404(Goal, int(data["id"]))
        if goal.user_id != me.id:
            raise AppError(ErrorCode.NOT_FOUND, "That goal was not found.")
    else:
        goal = Goal(user_id=me.id)
        session.add(goal)
    goal.name, goal.target_hours, goal.due_date = name, target, due
    session.flush()
    return _view(goal, earned)


def delete(session: Session, goal_id: int) -> None:
    """Delete one of the volunteer's goals."""
    me = require_profile(session)
    goal = Repo(session).get_or_404(Goal, goal_id)
    if goal.user_id != me.id:
        raise AppError(ErrorCode.NOT_FOUND, "That goal was not found.")
    session.delete(goal)
