"""Demo mode: load or reset the fictional seed data (the backup plan the event rules require)."""

from __future__ import annotations

from sqlalchemy.orm import Session

from backend.db import seed_demo
from backend.db.models import Shift
from backend.db.repositories import Repo, UserRepo
from backend.errors import AppError, ErrorCode


def load(session: Session) -> None:
    """Seed demo data into an empty database; refuse if real data already exists."""
    if UserRepo(session).local_profile() is not None or Repo(session).count(Shift) > 0:
        raise AppError(
            ErrorCode.CONFLICT,
            "Rally Together already has data. Use Reset demo data in Settings to replace it.",
        )
    seed_demo.seed(session)


def reset(session: Session) -> None:
    """Delete everything and reseed the same demo story."""
    seed_demo.wipe(session)
    seed_demo.seed(session)


def is_demo(session: Session) -> bool:
    """True when the data in Rally is the fictional demo set."""
    me = UserRepo(session).local_profile()
    return bool(me and me.settings.get("demo"))


def set_enabled(session: Session, enabled: bool) -> bool:
    """Demo mode switch. On: load the demo set into an empty Rally. Off: remove it.

    Turning it off only ever deletes demo data; real records are refused with a message, so
    the switch can never wipe someone's own hours.
    """
    if enabled:
        if not is_demo(session):
            load(session)
        return True
    if UserRepo(session).local_profile() is not None and not is_demo(session):
        raise AppError(ErrorCode.CONFLICT, "Demo mode is already off; this is your own data.")
    seed_demo.wipe(session)
    return False
