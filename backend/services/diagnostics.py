"""The "Copy diagnostics" report: plain text a user can paste into a bug report.

It lists versions, paths, database health and source statuses, plus the end of the log.
Anything that looks like a key, token or password is masked before it leaves the app.
"""

from __future__ import annotations

import platform
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.db.models import HoursEntry, Shift, Signup, Source, User
from backend.db.session import Database, pending_migration
from backend.services import ledger

SECRET_RE = re.compile(
    r"(?i)((?:api[_-]?key|user_key|token|password|secret)[\"']?\s*[=:]\s*[\"']?)[^\s&\"',]+"
)
LOG_LINES = 40


def redact(text: str) -> str:
    """Mask values that follow key=, token=, password= and similar."""
    return SECRET_RE.sub(r"\1[hidden]", text)


def _tail(path: Path | None, lines: int) -> list[str]:
    if path is None or not path.exists():
        return ["(no log file yet)"]
    with path.open(encoding="utf-8", errors="replace") as fh:
        return [line.rstrip("\n") for line in fh.readlines()[-lines:]]


def report(
    db: Database,
    session: Session,
    *,
    version: str,
    settings: dict[str, Any],
    offline: bool,
    log_path: Path | None,
) -> str:
    """Build the diagnostics text."""
    current, head = pending_migration(db.engine)
    count = lambda model: session.scalar(select(func.count()).select_from(model))  # noqa: E731
    sources = session.scalars(select(Source)).all()
    statuses = Counter(f"{s.type}: {s.status}" for s in sources)
    chain = ledger.verify(session)
    size_kb = db.path.stat().st_size // 1024 if db.path.exists() else 0
    lines = [
        "Rally Together diagnostics",
        f"Version: {version}",
        f"Python: {sys.version.split()[0]} on {platform.platform()}",
        f"Database: {db.path} ({size_kb} KB)",
        f"Schema: {current} (latest {head})",
        f"Records: {count(User)} people, {count(Shift)} shifts, {count(Signup)} signups, "
        f"{count(HoursEntry)} hours entries",
        f"Hours ledger: {'intact' if chain.ok else f'broken at entry {chain.broken_at_id}'} "
        f"({chain.checked} checked)",
        f"Network: {'offline (last sync could not connect)' if offline else 'ok'}",
        "Sources: " + (", ".join(f"{k} x{n}" for k, n in sorted(statuses.items())) or "none"),
        "Settings: " + ", ".join(f"{k}={v}" for k, v in sorted(settings.items())),
        "",
        f"Last {LOG_LINES} log lines:",
        *_tail(log_path, LOG_LINES),
    ]
    return redact("\n".join(lines))
