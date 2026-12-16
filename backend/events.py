"""Push events from Python to the window (observer pattern).

Services publish named events to the ``EventBus``; subscribers (the window bridge in
``main.py``, tests) receive them without the services knowing who is listening.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from typing import Any

log = logging.getLogger(__name__)

EVENT_NAMES = (
    "sync.started",
    "sync.finished",
    "sync.failed",
    "slot.opened",
    "shift.changed",
    "shift.removed",
    "forecast.at_risk",
    "checkin.recorded",
    "network.status",
    "data.restored",
    "test.ping",
)

Listener = Callable[[str, dict[str, Any]], None]


class EventBus:
    """Thread-safe publish/subscribe hub."""

    def __init__(self) -> None:
        """Start with no listeners."""
        self._listeners: list[Listener] = []
        self._lock = threading.Lock()

    def subscribe(self, listener: Listener) -> Callable[[], None]:
        """Register ``listener`` and return a function that unsubscribes it."""
        with self._lock:
            self._listeners.append(listener)

        def unsubscribe() -> None:
            with self._lock:
                if listener in self._listeners:
                    self._listeners.remove(listener)

        return unsubscribe

    def emit(self, name: str, payload: dict[str, Any] | None = None) -> None:
        """Deliver an event to every listener; one failing listener doesn't stop the rest."""
        if name not in EVENT_NAMES:
            raise ValueError(f"Unknown event {name}")
        with self._lock:
            listeners = list(self._listeners)
        for listener in listeners:
            try:
                listener(name, payload or {})
            except Exception:
                log.exception("Event listener failed for %s", name)
