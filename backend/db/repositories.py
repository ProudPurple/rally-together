"""Query functions per table (repository pattern).

Services ask these classes for rows instead of writing SQL themselves, so query details
live in one place and services stay readable and testable.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from backend.db.models import (
    Base,
    Goal,
    HoursEntry,
    Notification,
    Opportunity,
    Organization,
    Shift,
    Signup,
    Snapshot,
    Source,
    User,
)
from backend.errors import AppError, ErrorCode


class Repo:
    """Base repository holding the session."""

    def __init__(self, session: Session) -> None:
        """Bind the repository to one session."""
        self.s = session

    def get_or_404[T: Base](self, model: type[T], row_id: int) -> T:
        """Return the row or raise ``NOT_FOUND``."""
        row = self.s.get(model, row_id)
        if row is None:
            raise AppError(ErrorCode.NOT_FOUND, f"{model.__name__} {row_id} was not found.")
        return row

    def count(self, model: type[Base]) -> int:
        """Return the number of rows in a table."""
        return self.s.scalar(select(func.count()).select_from(model)) or 0


class UserRepo(Repo):
    """Users: the local profile and roster people."""

    def local_profile(self) -> User | None:
        """Return the single local profile, if setup has created one."""
        return self.s.scalar(select(User).where(User.is_local_profile.is_(True)))

    def roster(self) -> Sequence[User]:
        """Return everyone except the local profile, by name."""
        stmt = select(User).where(User.is_local_profile.is_(False)).order_by(User.display_name)
        return self.s.scalars(stmt).all()


class OrgRepo(Repo):
    """Organizations."""

    def get_or_create(self, name: str) -> Organization:
        """Find an organization by exact name or create it."""
        org = self.s.scalar(select(Organization).where(Organization.name == name))
        if org is None:
            org = Organization(name=name)
            self.s.add(org)
            self.s.flush()
        return org

    def all(self) -> Sequence[Organization]:
        """Return every organization by name."""
        return self.s.scalars(select(Organization).order_by(Organization.name)).all()


class SourceRepo(Repo):
    """Connected sources."""

    def all(self) -> Sequence[Source]:
        """Return every source in creation order."""
        return self.s.scalars(select(Source).order_by(Source.id)).all()


class OpportunityRepo(Repo):
    """Opportunities."""

    def get_or_create(self, org: Organization, title: str) -> Opportunity:
        """Find an opportunity by organization and title or create it."""
        stmt = select(Opportunity).where(Opportunity.org_id == org.id, Opportunity.title == title)
        opp = self.s.scalar(stmt)
        if opp is None:
            opp = Opportunity(org_id=org.id, title=title, tags=[])
            self.s.add(opp)
            self.s.flush()
        return opp

    def all_with_org(self) -> Sequence[Opportunity]:
        """Return every opportunity with its organization and shifts loaded."""
        stmt = select(Opportunity).options(
            joinedload(Opportunity.org), joinedload(Opportunity.shifts).joinedload(Shift.source)
        )
        return self.s.scalars(stmt).unique().all()


class ShiftRepo(Repo):
    """Shifts."""

    def by_external(self, source_id: int, external_id: str) -> Shift | None:
        """Find a shift by its source and the source's own id."""
        stmt = select(Shift).where(Shift.source_id == source_id, Shift.external_id == external_id)
        return self.s.scalar(stmt)

    def for_source(self, source_id: int) -> Sequence[Shift]:
        """Return every shift a source has ever produced."""
        return self.s.scalars(select(Shift).where(Shift.source_id == source_id)).all()

    def active(self) -> Sequence[Shift]:
        """Return shifts that are neither removed nor merged into another."""
        stmt = select(Shift).where(Shift.removed_at.is_(None), Shift.merged_into_id.is_(None))
        return self.s.scalars(stmt).all()


ACTIVE_SIGNUP = ("planned", "confirmed")


class SignupRepo(Repo):
    """Signups."""

    def for_user(
        self,
        user_id: int,
        start: datetime | None = None,
        end: datetime | None = None,
        statuses: Sequence[str] | None = None,
    ) -> Sequence[Signup]:
        """Return a user's signups with shifts loaded, optionally within a time range."""
        stmt = (
            select(Signup)
            .join(Signup.shift)
            .options(
                joinedload(Signup.shift).joinedload(Shift.opportunity).joinedload(Opportunity.org)
            )
            .where(Signup.user_id == user_id)
            .order_by(Shift.starts_at)
        )
        if start is not None:
            stmt = stmt.where(Shift.ends_at >= start)
        if end is not None:
            stmt = stmt.where(Shift.starts_at <= end)
        if statuses is not None:
            stmt = stmt.where(Signup.status.in_(statuses))
        return self.s.scalars(stmt).all()

    def active_for(self, user_id: int, shift_id: int) -> Signup | None:
        """Return the user's planned or confirmed signup for a shift, if any."""
        stmt = select(Signup).where(
            Signup.user_id == user_id,
            Signup.shift_id == shift_id,
            Signup.status.in_(ACTIVE_SIGNUP),
        )
        return self.s.scalar(stmt)

    def count_active(self, shift_id: int) -> int:
        """Count planned, confirmed and attended signups for a shift."""
        stmt = select(func.count()).where(
            Signup.shift_id == shift_id, Signup.status.in_((*ACTIVE_SIGNUP, "attended"))
        )
        return self.s.scalar(stmt) or 0


class HoursRepo(Repo):
    """Hours ledger rows."""

    def for_user(self, user_id: int) -> Sequence[HoursEntry]:
        """Return a user's entries, newest first, with organizations loaded."""
        stmt = (
            select(HoursEntry)
            .options(joinedload(HoursEntry.org))
            .where(HoursEntry.user_id == user_id)
            .order_by(HoursEntry.date.desc(), HoursEntry.id.desc())
        )
        return self.s.scalars(stmt).all()


class GoalRepo(Repo):
    """Hours goals."""

    def for_user(self, user_id: int) -> Sequence[Goal]:
        """Return a user's goals by due date."""
        stmt = select(Goal).where(Goal.user_id == user_id).order_by(Goal.due_date)
        return self.s.scalars(stmt).all()


class SnapshotRepo(Repo):
    """Raw source snapshots."""

    KEEP = 20

    def latest(self, source_id: int) -> Snapshot | None:
        """Return the newest snapshot for a source."""
        stmt = (
            select(Snapshot)
            .where(Snapshot.source_id == source_id)
            .order_by(Snapshot.id.desc())
            .limit(1)
        )
        return self.s.scalar(stmt)

    def prune(self, source_id: int) -> None:
        """Delete all but the newest ``KEEP`` snapshots for a source."""
        stmt = (
            select(Snapshot)
            .where(Snapshot.source_id == source_id)
            .order_by(Snapshot.id.desc())
            .offset(self.KEEP)
        )
        for old in self.s.scalars(stmt):
            self.s.delete(old)


class NotificationRepo(Repo):
    """In-app notifications."""

    def recent(self, limit: int = 10, kind: str | None = None) -> Sequence[Notification]:
        """Return the newest notifications, optionally of one kind."""
        stmt = select(Notification).order_by(Notification.id.desc()).limit(limit)
        if kind:
            stmt = stmt.where(Notification.kind == kind)
        return self.s.scalars(stmt).all()
