"""Conflict detection between shifts.

Two shifts conflict when ``a.start < b.end + buffer and b.start < a.end + buffer``. The
buffer (30 minutes by default) leaves travel time between back-to-back shifts.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime, timedelta

from backend.db.models import Shift

TRAVEL_BUFFER = timedelta(minutes=30)


def overlaps(
    a_start: datetime,
    a_end: datetime,
    b_start: datetime,
    b_end: datetime,
    buffer: timedelta = TRAVEL_BUFFER,
) -> bool:
    """Return True when two time ranges are closer together than ``buffer``."""
    return a_start < b_end + buffer and b_start < a_end + buffer


def conflicting(shift: Shift, others: Iterable[Shift]) -> list[Shift]:
    """Return the shifts in ``others`` that conflict with ``shift`` (excluding itself)."""
    return [
        o
        for o in others
        if o.id != shift.id and overlaps(shift.starts_at, shift.ends_at, o.starts_at, o.ends_at)
    ]
