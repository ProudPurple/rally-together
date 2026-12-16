"""Duplicate merging across sources (BUILD_PLAN section 7).

The same shift is often posted on two sites (a SignUpGenius sheet and a club calendar). Two
shifts from different sources are the same when they start on the same day within 15 minutes
of each other and either their titles are at least 85 percent similar
(``rapidfuzz.fuzz.token_set_ratio``, so "Winter Drive: Coat sorting" matches "Coat sorting")
or both have coordinates within 1 km. The newer copy points ``merged_into_id`` at the older
one; nothing is deleted, so signups and hours on either copy keep working, and a copy is
released again if the original disappears or the times drift apart.
"""

from __future__ import annotations

import hashlib
import math
import re
from datetime import timedelta

from rapidfuzz import fuzz
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.db.models import Shift

START_TOLERANCE = timedelta(minutes=15)
TITLE_THRESHOLD = 85
DISTANCE_KM = 1.0


def normalize_title(title: str) -> str:
    """Lowercase words only, so punctuation and spacing differences don't matter."""
    return " ".join(re.findall(r"[a-z0-9]+", title.lower()))


def fingerprint(shift: Shift) -> str:
    """A short, repeatable summary of when and what (stored for inspection and diagnostics)."""
    local = shift.starts_at.astimezone()
    quarter = local.replace(minute=local.minute - local.minute % 15, second=0, microsecond=0)
    words = " ".join(sorted(set(normalize_title(shift.opportunity.title).split())))
    return hashlib.sha256(f"{quarter.isoformat()}|{words}".encode()).hexdigest()


def distance_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance (haversine)."""
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def same_shift(a: Shift, b: Shift) -> bool:
    """Apply the merge rule to two shifts (sources are checked by the caller)."""
    if a.starts_at.astimezone().date() != b.starts_at.astimezone().date():
        return False
    if abs(a.starts_at - b.starts_at) > START_TOLERANCE:
        return False
    title_a = normalize_title(a.opportunity.title)
    title_b = normalize_title(b.opportunity.title)
    if fuzz.token_set_ratio(title_a, title_b) >= TITLE_THRESHOLD:
        return True
    oa, ob = a.opportunity, b.opportunity
    if None not in (oa.lat, oa.lng, ob.lat, ob.lng):
        return distance_km(oa.lat, oa.lng, ob.lat, ob.lng) <= DISTANCE_KM  # type: ignore[arg-type]
    return False


def _root(session: Session, shift: Shift) -> Shift:
    seen = set()
    while shift.merged_into_id is not None and shift.id not in seen:
        seen.add(shift.id)
        parent = session.get(Shift, shift.merged_into_id)
        if parent is None:
            break
        shift = parent
    return shift


def merge(session: Session, shift: Shift) -> Shift | None:
    """Point ``shift`` at an older matching shift from another source, or release it.

    Returns the shift it was merged into, or ``None`` when it stands alone.
    """
    shift.fingerprint = fingerprint(shift)
    if shift.removed_at is not None:
        return None
    candidates = session.scalars(
        select(Shift).where(
            Shift.id < shift.id,
            Shift.removed_at.is_(None),
            Shift.merged_into_id.is_(None),
            Shift.starts_at >= shift.starts_at - START_TOLERANCE,
            Shift.starts_at <= shift.starts_at + START_TOLERANCE,
        )
    ).all()
    for older in sorted(candidates, key=lambda s: s.id):
        if older.source_id == shift.source_id:
            continue  # duplicates are across sources; one sheet's own rows are distinct
        if same_shift(shift, older):
            shift.merged_into_id = _root(session, older).id
            return older
    shift.merged_into_id = None
    return None


def release_orphans(session: Session) -> int:
    """Un-merge copies whose original was removed or no longer matches; return how many."""
    released = 0
    copies = session.scalars(select(Shift).where(Shift.merged_into_id.is_not(None))).all()
    for copy in copies:
        original = session.get(Shift, copy.merged_into_id)
        if original is None or original.removed_at is not None or not same_shift(copy, original):
            copy.merged_into_id = None
            released += 1
            merge(session, copy)  # it may match a different original
    return released


def merge_all(session: Session) -> int:
    """Run ``merge`` over every live shift in id order (used by demo data and repairs)."""
    count = 0
    for shift in session.scalars(select(Shift).order_by(Shift.id)).all():
        if merge(session, shift) is not None:
            count += 1
    session.flush()
    return count
