"""SQLAlchemy models for every table in BUILD_PLAN section 4.

All times are stored in UTC (see ``UTCDateTime``) and converted to local time in the UI.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    Float,
    ForeignKey,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from backend.db.types import UTCDateTime, utcnow


class Base(DeclarativeBase):
    """Declarative base: every table gets an id and created/updated timestamps."""

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow)


class User(Base):
    """The local volunteer profile (``is_local_profile``) or a roster person."""

    __tablename__ = "users"

    role: Mapped[str] = mapped_column(String(20), default="volunteer")
    display_name: Mapped[str] = mapped_column(String(80))
    email: Mapped[str | None] = mapped_column(String(254))
    birth_year: Mapped[int | None] = mapped_column(Integer)
    goal_hours: Mapped[float | None] = mapped_column(Float)
    interests: Mapped[list[str]] = mapped_column(JSON, default=list)
    availability: Mapped[dict[str, list[str]]] = mapped_column(JSON, default=dict)
    home_lat: Mapped[float | None] = mapped_column(Float)
    home_lng: Mapped[float | None] = mapped_column(Float)
    settings: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    is_local_profile: Mapped[bool] = mapped_column(Boolean, default=False)


class Organization(Base):
    """A nonprofit that posts opportunities."""

    __tablename__ = "organizations"

    name: Mapped[str] = mapped_column(String(120), unique=True)
    contact_email: Mapped[str | None] = mapped_column(String(254))
    website: Mapped[str | None] = mapped_column(String(500))
    verified: Mapped[bool] = mapped_column(Boolean, default=False)


class Source(Base):
    """A connected signup site, feed or file. Secrets live in the keychain, not here."""

    __tablename__ = "sources"

    type: Mapped[str] = mapped_column(String(40))
    label: Mapped[str] = mapped_column(String(120))
    config: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    keychain_ref: Mapped[str | None] = mapped_column(String(120))
    last_sync_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    last_success_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    status: Mapped[str] = mapped_column(String(20), default="ok")
    fail_count: Mapped[int] = mapped_column(Integer, default=0)
    last_error: Mapped[str | None] = mapped_column(Text)


class EventOrg(Base):
    """An organizer's event (a food drive, a weekend clean-up)."""

    __tablename__ = "events_org"

    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"))
    title: Mapped[str] = mapped_column(String(160))
    description: Mapped[str | None] = mapped_column(Text)
    location_text: Mapped[str | None] = mapped_column(String(240))
    starts_on: Mapped[date] = mapped_column(Date)
    ends_on: Mapped[date] = mapped_column(Date)

    org: Mapped[Organization] = relationship()


class Opportunity(Base):
    """A volunteer role at an organization; it has one or more shifts."""

    __tablename__ = "opportunities"

    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"))
    event_id: Mapped[int | None] = mapped_column(ForeignKey("events_org.id"))
    title: Mapped[str] = mapped_column(String(160))
    description: Mapped[str | None] = mapped_column(Text)
    category: Mapped[str | None] = mapped_column(String(60))
    location_text: Mapped[str | None] = mapped_column(String(240))
    lat: Mapped[float | None] = mapped_column(Float)
    lng: Mapped[float | None] = mapped_column(Float)
    min_age: Mapped[int | None] = mapped_column(Integer)
    tags: Mapped[list[str]] = mapped_column(JSON, default=list)

    org: Mapped[Organization] = relationship()
    event: Mapped[EventOrg | None] = relationship()
    shifts: Mapped[list[Shift]] = relationship(back_populates="opportunity")


class Shift(Base):
    """One time slot. Rows are never deleted by sync; ``removed_at`` marks a vanished slot."""

    __tablename__ = "shifts"
    __table_args__ = (UniqueConstraint("source_id", "external_id", name="uq_shift_source_ext"),)

    opportunity_id: Mapped[int] = mapped_column(ForeignKey("opportunities.id"))
    source_id: Mapped[int | None] = mapped_column(ForeignKey("sources.id"))
    external_id: Mapped[str | None] = mapped_column(String(200))
    source_url: Mapped[str | None] = mapped_column(String(500))
    starts_at: Mapped[datetime] = mapped_column(UTCDateTime)
    ends_at: Mapped[datetime] = mapped_column(UTCDateTime)
    capacity: Mapped[int | None] = mapped_column(Integer)
    filled: Mapped[int | None] = mapped_column(Integer)
    fingerprint: Mapped[str | None] = mapped_column(String(64))
    merged_into_id: Mapped[int | None] = mapped_column(ForeignKey("shifts.id"))
    removed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)

    opportunity: Mapped[Opportunity] = relationship(back_populates="shifts")
    source: Mapped[Source | None] = relationship()
    # Newer copies of this shift found on other sources (see services/dedupe.py).
    copies: Mapped[list[Shift]] = relationship(foreign_keys=[merged_into_id])


class Signup(Base):
    """A person's place on a shift. Rally records signups; it never submits them elsewhere."""

    __tablename__ = "signups"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    shift_id: Mapped[int] = mapped_column(ForeignKey("shifts.id"))
    status: Mapped[str] = mapped_column(String(20), default="planned")
    checked_in_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    cancelled_at: Mapped[datetime | None] = mapped_column(UTCDateTime)

    shift: Mapped[Shift] = relationship()
    user: Mapped[User] = relationship()


class HoursEntry(Base):
    """One link in the hash-chained hours ledger. Corrections append; nothing is edited."""

    __tablename__ = "hours_entries"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    shift_id: Mapped[int | None] = mapped_column(ForeignKey("shifts.id"))
    org_id: Mapped[int | None] = mapped_column(ForeignKey("organizations.id"))
    date: Mapped[date] = mapped_column(Date)
    hours: Mapped[float] = mapped_column(Float)
    note: Mapped[str | None] = mapped_column(String(500))
    verified_by: Mapped[str | None] = mapped_column(String(120))
    verification_method: Mapped[str] = mapped_column(String(20), default="self")
    corrects_id: Mapped[int | None] = mapped_column(ForeignKey("hours_entries.id"))
    prev_hash: Mapped[str] = mapped_column(String(64))
    hash: Mapped[str] = mapped_column(String(64), unique=True)

    org: Mapped[Organization | None] = relationship()


class Goal(Base):
    """An hours goal, e.g. 40 hours for a service award by a date."""

    __tablename__ = "goals"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    name: Mapped[str] = mapped_column(String(120))
    target_hours: Mapped[float] = mapped_column(Float)
    due_date: Mapped[date | None] = mapped_column(Date)


class Snapshot(Base):
    """Raw content fetched from a source, kept for change detection (last 20 per source)."""

    __tablename__ = "snapshots"

    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id", ondelete="CASCADE"))
    fetched_at: Mapped[datetime] = mapped_column(UTCDateTime)
    content_hash: Mapped[str] = mapped_column(String(64))
    payload: Mapped[bytes] = mapped_column(LargeBinary)


class Role(Base):
    """A role inside an organizer event, with the skills it needs."""

    __tablename__ = "roles"

    event_id: Mapped[int] = mapped_column(ForeignKey("events_org.id"))
    name: Mapped[str] = mapped_column(String(120))
    required_skills: Mapped[list[str]] = mapped_column(JSON, default=list)


class ReportPreset(Base):
    """A saved report spec."""

    __tablename__ = "report_presets"

    owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    name: Mapped[str] = mapped_column(String(120))
    spec: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)


class Notification(Base):
    """An in-app alert such as a newly opened slot."""

    __tablename__ = "notifications"

    kind: Mapped[str] = mapped_column(String(40))
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    read_at: Mapped[datetime | None] = mapped_column(UTCDateTime)


class AuditLog(Base):
    """Who changed what, for organizer accountability."""

    __tablename__ = "audit_log"

    actor: Mapped[str] = mapped_column(String(120))
    action: Mapped[str] = mapped_column(String(60))
    target_type: Mapped[str] = mapped_column(String(40))
    target_id: Mapped[int | None] = mapped_column(Integer)
    details: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
