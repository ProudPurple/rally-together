"""App settings (mode, theme, text size) kept in a small JSON file next to the database.

Settings live outside the database so they work before setup creates a profile.
"""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

from backend.errors import AppError
from backend.services.validation import Rule

DEFAULTS: dict[str, Any] = {
    "mode": "volunteer",
    "theme": "light",
    "text_size": 100,
    "reduced_motion": False,
    "readable_font": False,
    "focus_always": False,
    "tour_seen": False,
    "desktop_alerts": True,
    "mobile_view": False,
    "language": "en",
    "sync_interval_minutes": 30,
}
CHOICES: dict[str, tuple[Any, ...]] = {
    "mode": ("volunteer", "organizer"),
    "theme": ("light", "dark", "contrast"),
    "language": ("en", "es"),
}
BOOLS = (
    "reduced_motion",
    "readable_font",
    "focus_always",
    "tour_seen",
    "desktop_alerts",
    "mobile_view",
)
RANGES: dict[str, tuple[int, int]] = {"text_size": (100, 150), "sync_interval_minutes": (15, 240)}


class SettingsStore:
    """Thread-safe JSON settings file with validation on every update."""

    def __init__(self, path: Path) -> None:
        """Use ``path`` as the settings file (created on first save)."""
        self._path = path
        self._lock = threading.Lock()

    def get(self) -> dict[str, Any]:
        """Return all settings with defaults filled in."""
        with self._lock:
            return {**DEFAULTS, **self._read()}

    def update(self, patch: dict[str, Any]) -> dict[str, Any]:
        """Validate and merge ``patch`` and return the full settings."""
        for key, value in patch.items():
            if key not in DEFAULTS:
                raise AppError(Rule.REQUIRED, f"Unknown setting: {key}", key)
            if key in CHOICES and value not in CHOICES[key]:
                raise AppError(Rule.REQUIRED, f"{key} must be one of {CHOICES[key]}.", key)
            if key in RANGES:
                low, high = RANGES[key]
                if not isinstance(value, int | float) or not low <= value <= high:
                    raise AppError(Rule.NUMBER_FORMAT, f"{key} must be {low} to {high}.", key)
            if key in BOOLS and not isinstance(value, bool):
                raise AppError(Rule.REQUIRED, f"{key} must be true or false.", key)
        with self._lock:
            data = {**self._read(), **patch}
            self._path.parent.mkdir(parents=True, exist_ok=True)
            self._path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        return self.get()

    def _read(self) -> dict[str, Any]:
        try:
            return json.loads(self._path.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError):
            return {}
