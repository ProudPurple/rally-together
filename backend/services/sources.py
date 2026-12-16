"""Connected sources: add (with config validation and keychain), list, remove."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import delete
from sqlalchemy.orm import Session

from backend.db.models import Snapshot, Source
from backend.db.repositories import Repo, ShiftRepo, SourceRepo
from backend.errors import AppError
from backend.scrapers import registry
from backend.scrapers.signupgenius_api import KEYCHAIN_REF
from backend.services import validation as v
from backend.services.secrets import KeyringSecretStore, MemorySecretStore
from backend.services.views import source_view


def connector_types() -> list[dict[str, Any]]:
    """Return the connectors the Add Source dialog offers."""
    return [
        {
            "type": stype,
            "label": cls.label,
            "requires_browser": cls.requires_browser,
            "available": getattr(cls, "available", True),
        }
        for stype, cls in registry.all_types().items()
    ]


def list_sources(session: Session) -> list[dict[str, Any]]:
    """Return every source with its health fields."""
    return [source_view(s) for s in SourceRepo(session).all()]


def add(
    session: Session,
    source_type: str,
    config: dict[str, Any],
    secrets: KeyringSecretStore | MemorySecretStore,
) -> dict[str, Any]:
    """Validate the config for the connector type, store any API key in the keychain, save."""
    try:
        cls = registry.get(source_type)
    except KeyError:
        raise AppError(v.Rule.REQUIRED, "Choose a source type.", "type") from None
    keychain_ref = None
    if source_type == "signupgenius_api":
        key = str(config.pop("api_key", "") or "").strip()
        if not key:
            raise AppError(v.Rule.REQUIRED, "Paste your SignUpGenius API key.", "api_key")
        secrets.set(KEYCHAIN_REF, key)
        keychain_ref = KEYCHAIN_REF
    label = v.optional_text(config, "label", "Label", 120)
    event_title = v.optional_text(config, "event_title", "Event name", 160)
    config.pop("event_title", None)
    clean = cls.validate_config(config)
    if event_title:
        # Imported as an organizer's own sheet: sync groups its shifts under this event.
        clean["event_title"] = event_title
    source = Source(
        type=source_type,
        label=label
        or f"{cls.label}: {clean.get('org_name') or clean.get('url') or clean.get('path', '')}"[
            :120
        ],
        config=clean,
        keychain_ref=keychain_ref,
        status="ok",
    )
    session.add(source)
    session.flush()
    return source_view(source)


def remove(
    session: Session, source_id: int, secrets: KeyringSecretStore | MemorySecretStore
) -> None:
    """Remove a source. Its shifts stay (signups and hours point at them) but are marked removed."""
    source = Repo(session).get_or_404(Source, source_id)
    now = datetime.now(UTC)
    for shift in ShiftRepo(session).for_source(source_id):
        shift.removed_at = shift.removed_at or now
        shift.source_id = None
        shift.external_id = None
    session.flush()
    session.execute(delete(Snapshot).where(Snapshot.source_id == source_id))
    if source.keychain_ref:
        secrets.delete(source.keychain_ref)
    session.delete(source)


def repair(session: Session, source_id: int, config: dict[str, Any]) -> dict[str, Any]:
    """Save a corrected link (or file path) for a source; the caller syncs it once after.

    Only the connector's own settings change; the label, event and history stay.
    """
    source = Repo(session).get_or_404(Source, source_id)
    cls = registry.get(source.type)
    kept = {k: source.config[k] for k in ("event_title",) if k in source.config}
    merged = {
        **{k: val for k, val in source.config.items() if k not in ("self_test_ok",)},
        **config,
    }
    clean = cls.validate_config(merged)
    source.config = {**clean, **kept}
    source.status, source.last_error = "ok", None
    session.flush()
    return source_view(source)
