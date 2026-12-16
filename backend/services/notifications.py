"""Desktop notifications for slot alerts and at-risk shifts (observer pattern).

``DesktopAlerts`` subscribes to the event bus. A ``slot.opened`` event (a spot reopened, or a
new shift that fits the volunteer) becomes a system notification in Volunteer mode, and
``forecast.at_risk`` becomes one in Organizer mode. The in-app alert list and toasts work
either way; this only adds the operating-system popup, and the "Desktop alerts" setting
turns it off. Sending runs on a short-lived thread so a slow notification service never
blocks a sync.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from datetime import datetime
from typing import Any

from backend.services.settings_store import SettingsStore

log = logging.getLogger(__name__)

APP_NAME = "Rally Together"
Sender = Callable[[str, str], None]


def system_send(title: str, message: str) -> None:
    """Show a notification through the operating system (desktop-notifier)."""
    from desktop_notifier import DesktopNotifierSync

    DesktopNotifierSync(app_name=APP_NAME).send(title=title, message=message)


def _when(starts_at: str | None) -> str:
    if not starts_at:
        return ""
    local = datetime.fromisoformat(starts_at).astimezone()
    hour = local.strftime("%I:%M %p").lstrip("0")
    return f"{local.strftime('%a, %b')} {local.day}, {hour}"


def describe(name: str, payload: dict[str, Any]) -> tuple[str, str] | None:
    """Title and body for an event, or ``None`` when it doesn't get a popup."""
    if name == "slot.opened":
        prefix = "New shift" if payload.get("reason") == "new" else "A spot opened"
        spots = payload.get("open_spots")
        tail = f" ({spots} open)" if spots else ""
        body = f"{payload.get('org_name', '')}, {_when(payload.get('starts_at'))}{tail}"
        return f"{prefix}: {payload.get('title', '')}", body
    if name == "forecast.at_risk":
        pct = round(float(payload.get("projected_fill") or 0) * 100)
        body = (
            f"{payload.get('org_name', '')}, {_when(payload.get('starts_at'))}. "
            f"Projected {pct}% full at start."
        )
        return f"Shift at risk: {payload.get('title', '')}", body
    return None


class DesktopAlerts:
    """Turns bus events into system notifications, respecting mode and the setting."""

    MODE_FOR = {"slot.opened": "volunteer", "forecast.at_risk": "organizer"}

    def __init__(
        self, settings: SettingsStore, send: Sender = system_send, background: bool = True
    ) -> None:
        """Use ``send`` to show popups (tests pass a recorder and ``background=False``)."""
        self._settings = settings
        self._send = send
        self._background = background

    def __call__(self, name: str, payload: dict[str, Any]) -> None:
        """Event bus listener."""
        if name not in self.MODE_FOR:
            return
        current = self._settings.get()
        if not current.get("desktop_alerts", True) or current["mode"] != self.MODE_FOR[name]:
            return
        text = describe(name, payload)
        if text is None:
            return
        if self._background:
            threading.Thread(target=self._safe_send, args=text, daemon=True).start()
        else:
            self._safe_send(*text)

    def _safe_send(self, title: str, message: str) -> None:
        try:
            self._send(title, message)
        except Exception:  # noqa: BLE001 - a missing notification service must not crash
            log.warning("Desktop notification failed", exc_info=True)
