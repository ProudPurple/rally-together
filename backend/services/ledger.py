"""Hash-chained hours ledger.

Each entry stores ``hash = sha256(prev_hash + canonical_json(fields))``, so changing any
saved row breaks every link after it. ``verify`` walks the chain and reports the first
broken link. Edits never rewrite a row: a correction is appended as a new entry.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.db.models import HoursEntry

GENESIS = "0" * 64


def canonical_json(entry: HoursEntry) -> str:
    """Serialize the fields that the hash protects, with stable key order and formatting."""
    fields = {
        "user_id": entry.user_id,
        "shift_id": entry.shift_id,
        "org_id": entry.org_id,
        "date": entry.date.isoformat(),
        "hours": round(float(entry.hours), 2),
        "verified_by": entry.verified_by,
        "method": entry.verification_method,
        "corrects_id": entry.corrects_id,
    }
    return json.dumps(fields, sort_keys=True, separators=(",", ":"))


def compute_hash(prev_hash: str, entry: HoursEntry) -> str:
    """Return the SHA-256 link hash for ``entry`` following ``prev_hash``."""
    return hashlib.sha256((prev_hash + canonical_json(entry)).encode()).hexdigest()


def last_hash(session: Session) -> str:
    """Return the hash at the end of the chain, or the genesis value for an empty ledger."""
    h = session.scalar(select(HoursEntry.hash).order_by(HoursEntry.id.desc()).limit(1))
    return h or GENESIS


def append(session: Session, entry: HoursEntry) -> HoursEntry:
    """Link ``entry`` to the end of the chain and add it to the session."""
    entry.prev_hash = last_hash(session)
    entry.hash = compute_hash(entry.prev_hash, entry)
    session.add(entry)
    session.flush()
    return entry


@dataclass(frozen=True)
class LedgerReport:
    """Result of walking the chain."""

    ok: bool
    checked: int
    broken_at_id: int | None


def verify(session: Session) -> LedgerReport:
    """Recompute every link in id order and report the first entry that does not match."""
    prev = GENESIS
    count = 0
    for entry in session.scalars(select(HoursEntry).order_by(HoursEntry.id)):
        count += 1
        if entry.prev_hash != prev or compute_hash(prev, entry) != entry.hash:
            return LedgerReport(ok=False, checked=count, broken_at_id=entry.id)
        prev = entry.hash
    return LedgerReport(ok=True, checked=count, broken_at_id=None)
