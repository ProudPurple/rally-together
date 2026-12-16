"""OS keychain access through ``keyring`` (Windows Credential Manager, macOS Keychain).

The database only ever stores the reference name, never the secret itself.
"""

from __future__ import annotations

import keyring
from keyring.errors import KeyringError

SERVICE = "Rally"


class KeyringSecretStore:
    """Secret store backed by the operating system's keychain."""

    def get(self, ref: str) -> str | None:
        """Return the secret saved under ``ref``, or ``None``."""
        try:
            return keyring.get_password(SERVICE, ref)
        except KeyringError:
            return None

    def set(self, ref: str, value: str) -> None:
        """Save ``value`` under ``ref``."""
        keyring.set_password(SERVICE, ref, value)

    def delete(self, ref: str) -> None:
        """Remove the secret saved under ``ref``, if present."""
        try:
            keyring.delete_password(SERVICE, ref)
        except KeyringError:
            pass


class MemorySecretStore:
    """In-memory store for tests and demo mode."""

    def __init__(self) -> None:
        """Start empty."""
        self._data: dict[str, str] = {}

    def get(self, ref: str) -> str | None:
        """Return the secret saved under ``ref``, or ``None``."""
        return self._data.get(ref)

    def set(self, ref: str, value: str) -> None:
        """Save ``value`` under ``ref``."""
        self._data[ref] = value

    def delete(self, ref: str) -> None:
        """Remove the secret saved under ``ref``, if present."""
        self._data.pop(ref, None)
