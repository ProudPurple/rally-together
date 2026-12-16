"""Connector interface (strategy pattern): one subclass per signup source.

The sync pipeline only talks to ``Connector``; adding a site means adding one subclass
and registering it, without touching the rest of the app.
"""

from __future__ import annotations

import hashlib
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, ClassVar, Protocol

FIXTURES = Path(__file__).resolve().parent / "fixtures"
REQUIRED_FIELDS = ("external_id", "title", "starts_at", "ends_at")


class SecretStore(Protocol):
    """Reads secrets by reference name (implemented with ``keyring`` in services/secrets.py)."""

    def get(self, ref: str) -> str | None:
        """Return the secret stored under ``ref``, if any."""
        ...


class ConnectorError(Exception):
    """A fetch or parse failure.

    ``needs_repair`` means the page layout changed; ``network`` means the site couldn't be
    reached at all (no internet, DNS or timeout), which drives the offline banner.
    """

    def __init__(self, message: str, needs_repair: bool = False, network: bool = False) -> None:
        """Store the message and what kind of failure it was."""
        super().__init__(message)
        self.needs_repair = needs_repair
        self.network = network


def is_network_error(exc: BaseException) -> bool:
    """True for failures that mean "can't reach the internet" rather than "bad response"."""
    import requests

    if isinstance(exc, requests.ConnectionError | requests.Timeout):
        return True
    return "net::ERR_" in str(exc)  # Playwright navigation errors


@dataclass(frozen=True)
class RawSnapshot:
    """Exactly what a connector fetched, before any interpretation."""

    content: bytes
    content_type: str
    fetched_at: datetime
    url: str | None = None

    @property
    def content_hash(self) -> str:
        """SHA-256 of the content, used to skip unchanged syncs."""
        return hashlib.sha256(self.content).hexdigest()


@dataclass
class ShiftRecord:
    """One normalized shift. ``capacity``/``filled`` are ``None`` when the source hides them."""

    external_id: str
    title: str
    starts_at: datetime
    ends_at: datetime
    org_name: str
    source_url: str | None = None
    description: str | None = None
    category: str | None = None
    location_text: str | None = None
    capacity: int | None = None
    filled: int | None = None
    min_age: int | None = None
    tags: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class HealthResult:
    """Outcome of a connector self-test."""

    ok: bool
    records: int
    message: str


class Connector(ABC):
    """Strategy interface: ``fetch`` gets raw content, ``normalize`` turns it into shifts."""

    source_type: ClassVar[str]
    label: ClassVar[str]
    requires_browser: ClassVar[bool] = False
    fixture_name: ClassVar[str | None] = None

    def __init__(self, config: dict[str, Any], secrets: SecretStore | None = None) -> None:
        """Keep the source's config and access to the keychain."""
        self.config = config
        self.secrets = secrets

    @abstractmethod
    def fetch(self) -> RawSnapshot:
        """Fetch raw content from the source."""

    @abstractmethod
    def normalize(self, snapshot: RawSnapshot) -> list[ShiftRecord]:
        """Turn a snapshot into shift records. Must not touch the network."""

    @classmethod
    def validate_config(cls, config: dict[str, Any]) -> dict[str, Any]:
        """Check and clean the config the user entered. Subclasses override."""
        return config

    @classmethod
    def fixture_snapshot(cls) -> RawSnapshot | None:
        """Load the saved fixture for this connector, if it has one."""
        if not cls.fixture_name:
            return None
        path = FIXTURES / cls.fixture_name
        return RawSnapshot(path.read_bytes(), "fixture", datetime(2026, 12, 1, 12).astimezone())

    def self_test(self) -> HealthResult:
        """Run ``normalize`` on the saved fixture and check every required field is present."""
        snap = self.fixture_snapshot()
        if snap is None:
            return HealthResult(True, 0, "No fixture for this connector.")
        try:
            records = self.normalize(snap)
        except ConnectorError as exc:
            return HealthResult(False, 0, str(exc))
        if not records:
            return HealthResult(False, 0, "The fixture produced no shifts.")
        missing = [f for r in records for f in REQUIRED_FIELDS if not getattr(r, f)]
        if missing:
            return HealthResult(False, len(records), f"Missing fields: {sorted(set(missing))}")
        return HealthResult(True, len(records), "OK")


def stable_id(*parts: object) -> str:
    """Build a repeatable id from parts when a source has no ids of its own."""
    return hashlib.sha1("|".join(str(p) for p in parts).encode()).hexdigest()[:16]  # noqa: S324
