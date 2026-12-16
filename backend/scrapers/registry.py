"""Maps a source type string to its connector class."""

from __future__ import annotations

from typing import Any

from backend.scrapers.base import Connector, SecretStore

_REGISTRY: dict[str, type[Connector]] = {}


def register[C: type[Connector]](cls: C) -> C:
    """Class decorator that adds a connector to the registry."""
    _REGISTRY[cls.source_type] = cls
    return cls


def get(source_type: str) -> type[Connector]:
    """Return the connector class for ``source_type``."""
    _load_builtin()
    try:
        return _REGISTRY[source_type]
    except KeyError:
        raise KeyError(f"No connector for source type {source_type!r}") from None


def create(source_type: str, config: dict[str, Any], secrets: SecretStore | None) -> Connector:
    """Instantiate the connector for a source."""
    return get(source_type)(config, secrets)


def all_types() -> dict[str, type[Connector]]:
    """Return every registered connector."""
    _load_builtin()
    return dict(_REGISTRY)


def _load_builtin() -> None:
    # Imported lazily so each module can import ``register`` without a cycle.
    from backend.scrapers import (  # noqa: F401
        csv_import,
        googleforms,
        ical_feed,
        signupcom,
        signupgenius_api,
        signupgenius_web,
    )
