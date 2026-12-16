"""Connector health monitor: fixture self-tests at startup and after failed syncs.

Every connector can test itself against its saved fixture without the network. At startup a
failing self-test means Rally Together's own reader for that site is broken, so its sources
are marked ``needs_repair`` straight away. After a failed live sync the self-test runs again
(see ``SyncService._record_failure``): if it passes while the live page fails, the site's
layout changed. The shell shows a repair banner while any source needs repair, and
``repair`` lets the user fix a source's link and try it once.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.db.models import Source
from backend.db.repositories import Repo
from backend.scrapers import registry
from backend.services.views import source_view


def run_self_tests() -> dict[str, dict[str, Any]]:
    """Run every connector's ``self_test`` against its saved fixture (no network)."""
    out = {}
    for stype, cls in registry.all_types().items():
        result = cls({}, None).self_test()
        out[stype] = {"ok": result.ok, "records": result.records, "message": result.message}
    return out


def source_health(session: Session, source_id: int) -> dict[str, Any]:
    """Return a source's live status plus its connector's fixture self-test."""
    source = Repo(session).get_or_404(Source, source_id)
    cls = registry.get(source.type)
    test = cls(source.config, None).self_test()
    return {
        **source_view(source),
        "self_test": {"ok": test.ok, "records": test.records, "message": test.message},
    }


def startup_check(session: Session) -> dict[str, dict[str, Any]]:
    """Run every self-test and mark sources of a failing connector as needing repair."""
    results = run_self_tests()
    for source in session.scalars(select(Source)):
        result = results.get(source.type)
        if source.config.get("demo") or result is None:
            continue
        source.config = {**source.config, "self_test_ok": result["ok"]}
        if not result["ok"]:
            source.status = "needs_repair"
            source.last_error = (
                "Rally Together's reader for this site failed its built-in test: "
                + result["message"]
            )
    session.flush()
    return results


def needing_repair(session: Session) -> list[dict[str, Any]]:
    """Sources the repair banner should name."""
    rows = session.scalars(select(Source).where(Source.status == "needs_repair")).all()
    return [{"id": s.id, "label": s.label} for s in rows if not s.config.get("demo")]
