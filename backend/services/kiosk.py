"""Check-in kiosk: find today's signups by name, check people in, undo the last check-in.

The kiosk also shows an automatic QR code for each event happening today. It holds a
``rallytogether://`` link that opens Rally Together's check-in screen for that event, so a
volunteer can scan it and check themself in.

A check-in marks the signup attended and appends a ledger entry verified by the kiosk, so a
volunteer's hours are verified the moment they arrive. Undo appends a zero-hour correction
instead of deleting anything, which keeps the hash chain intact.
"""

from __future__ import annotations

import base64
import io
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.db.models import EventOrg, HoursEntry, Opportunity, Shift, Signup, User
from backend.db.repositories import ACTIVE_SIGNUP, Repo
from backend.errors import AppError, ErrorCode
from backend.services import events_admin, ledger
from backend.services.hours import effective_entries
from backend.services.profile import require_profile
from backend.services.views import iso

WINDOW = timedelta(hours=12)
MAX_RESULTS = 20


def _row(su: Signup) -> dict[str, Any]:
    return {
        "signup_id": su.id,
        "display_name": su.user.display_name,
        "shift_title": su.shift.opportunity.title,
        "org_name": su.shift.opportunity.org.name,
        "starts_at": iso(su.shift.starts_at),
        "ends_at": iso(su.shift.ends_at),
        "status": su.status,
        "checked_in_at": iso(su.checked_in_at),
    }


def search(session: Session, text: str, now: datetime | None = None) -> list[dict[str, Any]]:
    """Signups on shifts within 12 hours of now whose person's name contains ``text``.

    An empty search lists everyone due today, so a volunteer can also find themselves by
    scrolling. People already checked in are included so the desk can see who has arrived.
    """
    now = now or datetime.now(UTC)
    needle = text.strip().lower()
    stmt = (
        select(Signup)
        .join(Shift)
        .join(User, Signup.user_id == User.id)
        .where(
            Shift.starts_at <= now + WINDOW,
            Shift.ends_at >= now - WINDOW,
            Shift.removed_at.is_(None),
            Signup.status.in_((*ACTIVE_SIGNUP, "attended")),
        )
        .order_by(User.display_name)
    )
    rows = [su for su in session.scalars(stmt) if needle in su.user.display_name.lower()]
    return [_row(su) for su in rows[:MAX_RESULTS]]


def check_in(session: Session, signup_id: int, now: datetime | None = None) -> dict[str, Any]:
    """Mark a signup attended and credit the shift's hours, verified by the kiosk."""
    now = now or datetime.now(UTC)
    su = Repo(session).get_or_404(Signup, signup_id)
    if su.status == "attended":
        raise AppError(ErrorCode.CONFLICT, f"{su.user.display_name} is already checked in.")
    if su.status not in ACTIVE_SIGNUP:
        raise AppError(ErrorCode.CONFLICT, "This signup was cancelled, so it can't be checked in.")
    if not (su.shift.starts_at - WINDOW <= now <= su.shift.ends_at + WINDOW):
        raise AppError(ErrorCode.CONFLICT, "Check-in is open on the day of the shift.")
    su.status = "attended"
    su.checked_in_at = now
    events_admin.credit_shift(session, su, "checkin", f"{su.shift.opportunity.org.name} kiosk")
    session.flush()
    return _row(su)


def undo(session: Session, signup_id: int) -> dict[str, Any]:
    """Reverse a check-in: back to signed up, and a zero-hour correction for the credited hours."""
    su = Repo(session).get_or_404(Signup, signup_id)
    if su.status != "attended":
        raise AppError(ErrorCode.CONFLICT, "That person is not checked in.")
    entries = session.scalars(
        select(HoursEntry).where(
            HoursEntry.user_id == su.user_id,
            HoursEntry.shift_id == su.shift_id,
            HoursEntry.verification_method == "checkin",
        )
    ).all()
    for entry in effective_entries(list(entries)):
        if entry.hours > 0:
            ledger.append(
                session,
                HoursEntry(
                    user_id=entry.user_id,
                    shift_id=entry.shift_id,
                    org_id=entry.org_id,
                    date=entry.date,
                    hours=0,
                    note="Check-in undone at the kiosk",
                    verified_by=entry.verified_by,
                    verification_method="checkin",
                    corrects_id=entry.id,
                ),
            )
    su.status = "confirmed"
    su.checked_in_at = None
    session.flush()
    return _row(su)


# ----- QR check-in -----
#
# The kiosk shows one QR code per event happening today. The code holds a
# ``rallytogether://checkin?event=<id>`` link; scanning it on a computer with Rally Together
# installed opens the app's check-in screen for that event, where the person using the app
# checks themself in. Nobody carries a personal code.

LINK_SCHEME = "rallytogether"


def checkin_link(event_id: int) -> str:
    """The link a kiosk QR code holds for ``event_id``."""
    return f"{LINK_SCHEME}://checkin?event={int(event_id)}"


def qr_data_uri(text: str) -> str:
    """Render ``text`` as a QR code SVG and return it as a data URI for an ``<img>``.

    An image (not inline SVG) means nothing from the link is ever parsed as markup in the UI.
    """
    import qrcode
    import qrcode.image.svg

    img = qrcode.make(text, image_factory=qrcode.image.svg.SvgPathImage, border=2, box_size=10)
    buf = io.BytesIO()
    img.save(buf)
    return "data:image/svg+xml;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def _shifts_now(session: Session, now: datetime) -> list[Shift]:
    stmt = select(Shift).where(
        Shift.starts_at <= now + WINDOW,
        Shift.ends_at >= now - WINDOW,
        Shift.removed_at.is_(None),
        Shift.merged_into_id.is_(None),
    )
    return list(session.scalars(stmt))


def _qr_row(event: EventOrg, starts_at: datetime | None) -> dict[str, Any]:
    link = checkin_link(event.id)
    return {
        "event_id": event.id,
        "title": event.title,
        "org_name": event.org.name,
        "link": link,
        "qr": qr_data_uri(link),
        "opens_at": iso(starts_at),
    }


def event_qr_codes(session: Session, now: datetime | None = None) -> list[dict[str, Any]]:
    """A check-in QR code for each event with a shift within 12 hours, made automatically.

    When nothing is on today, the code for the next event is returned with ``opens_at`` set
    to its first shift's start, so the kiosk can still show it (and an organizer can print it
    early: an event's code never changes). ``opens_at`` is None for events happening now.
    """
    now = now or datetime.now(UTC)
    events: dict[int, Any] = {}
    for shift in _shifts_now(session, now):
        event = shift.opportunity.event
        if event is not None:
            events.setdefault(event.id, event)
    if events:
        return [_qr_row(e, None) for e in sorted(events.values(), key=lambda e: e.title.lower())]
    stmt = (
        select(Shift)
        .join(Opportunity, Shift.opportunity_id == Opportunity.id)
        .where(
            Opportunity.event_id.is_not(None),
            Shift.starts_at > now,
            Shift.removed_at.is_(None),
            Shift.merged_into_id.is_(None),
        )
        .order_by(Shift.starts_at)
        .limit(1)
    )
    nxt = session.scalars(stmt).first()
    if nxt is None or nxt.opportunity.event is None:
        return []
    return [_qr_row(nxt.opportunity.event, nxt.starts_at)]


def _my_signups(session: Session, event_id: int, now: datetime) -> list[Signup]:
    me = require_profile(session)
    stmt = (
        select(Signup)
        .join(Shift)
        .join(Opportunity, Shift.opportunity_id == Opportunity.id)
        .where(
            Signup.user_id == me.id,
            Opportunity.event_id == event_id,
            Shift.starts_at <= now + WINDOW,
            Shift.ends_at >= now - WINDOW,
            Shift.removed_at.is_(None),
            Signup.status.in_((*ACTIVE_SIGNUP, "attended")),
        )
    )
    return sorted(session.scalars(stmt), key=lambda su: abs(su.shift.starts_at - now))


def checkin_info(session: Session, event_id: int, now: datetime | None = None) -> dict[str, Any]:
    """What the check-in screen shows after a QR scan: the event and the user's shift today."""
    now = now or datetime.now(UTC)
    event = Repo(session).get_or_404(EventOrg, event_id)
    mine = _my_signups(session, event.id, now)
    return {
        "event_id": event.id,
        "title": event.title,
        "org_name": event.org.name,
        "location_text": event.location_text,
        "shift": _row(mine[0]) if mine else None,
    }


def self_check_in(session: Session, event_id: int, now: datetime | None = None) -> dict[str, Any]:
    """Check the person using the app in for their nearest shift at ``event_id`` today."""
    now = now or datetime.now(UTC)
    event = Repo(session).get_or_404(EventOrg, event_id)
    mine = _my_signups(session, event.id, now)
    waiting = [su for su in mine if su.status != "attended"]
    if not waiting:
        if mine:
            raise AppError(ErrorCode.CONFLICT, "You're already checked in.")
        raise AppError(
            ErrorCode.CONFLICT, f"You aren't signed up for a shift at {event.title} today."
        )
    return check_in(session, waiting[0].id, now)
