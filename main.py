"""Rally entry point: open the PyWebview window around the React UI.

Dev mode (``--dev`` or ``RALLY_ENV=development``) loads the Vite server so hot reload
works; otherwise the built ``frontend/dist/index.html`` is loaded. A ``rallytogether://``
link (from a kiosk QR code) can be passed as an argument; the app then opens on that screen.
"""

from __future__ import annotations

import argparse
import json
import logging
import multiprocessing
import os
import sys
from typing import Any

import webview

from backend import deeplink, logging_setup, unblock
from backend.api import Api, window_size
from backend.config import DEV_URL, app_data_dir, frontend_dist, use_bundled_browsers
from backend.db.session import Database
from backend.events import EventBus
from backend.scheduler import RallyScheduler
from backend.services import health
from backend.services.notifications import DesktopAlerts
from backend.services.secrets import KeyringSecretStore
from backend.services.settings_store import SettingsStore
from backend.services.sync import SyncService

log = logging.getLogger("rally")


def resolve_url(dev: bool) -> str:
    """Pick the dev server URL or the built UI, failing clearly if neither exists."""
    if dev:
        return DEV_URL
    index = frontend_dist() / "index.html"
    if not index.exists():
        sys.exit("frontend/dist is missing. Run `cd frontend && npm run build` or use --dev.")
    return str(index)


def main() -> None:
    """Build the services, open the window, and start background jobs once it is shown."""
    parser = argparse.ArgumentParser(description="Rally Together volunteer hub")
    parser.add_argument("--dev", action="store_true", help="load the Vite dev server")
    parser.add_argument("link", nargs="?", help="a rallytogether:// link to open")
    args = parser.parse_args()
    dev = args.dev or os.environ.get("RALLY_ENV") == "development"
    data_dir = app_data_dir()
    log_path = logging_setup.configure(data_dir)
    log.info("Starting Rally Together (dev=%s), data folder %s", dev, data_dir)
    unblock.unblock_bundle()  # a downloaded zip marks every DLL; .NET won't load marked ones
    if bundled := use_bundled_browsers():
        log.info("Using the bundled Chromium in %s as the last-resort browser", bundled)
    db = Database(data_dir / "rally.db")
    settings = SettingsStore(data_dir / "settings.json")
    bus = EventBus()
    secrets = KeyringSecretStore()
    sync = SyncService(db, bus, secrets)
    scheduler = RallyScheduler(db, sync, settings.get()["sync_interval_minutes"])
    sync.on_retry = scheduler.schedule_retry
    api = Api(
        db,
        settings,
        bus,
        sync,
        secrets,
        on_sources_changed=lambda: scheduler.refresh(settings.get()["sync_interval_minutes"]),
        log_path=log_path,
    )

    width, height = window_size(settings.get()["mobile_view"])
    window = webview.create_window(
        "Rally Together", resolve_url(dev), js_api=api, width=width, height=height
    )
    api._window = window  # noqa: SLF001 - private on purpose so pywebview doesn't expose it
    link = args.link or deeplink.find_link(sys.argv[1:])
    api._launch_route = deeplink.parse_link(link) if link else None  # noqa: SLF001

    def push(name: str, payload: dict[str, Any]) -> None:
        event = json.dumps({"name": name, "payload": payload})
        window.evaluate_js(f"window.__rallyEmit && window.__rallyEmit({event})")

    bus.subscribe(push)
    bus.subscribe(DesktopAlerts(settings))  # system popups for slot alerts and at-risk shifts

    def on_started() -> None:
        deeplink.register_protocol()  # so scanning a kiosk QR code opens Rally Together
        with db.session() as s:
            results = health.startup_check(s)  # marks sources of a broken reader for repair
        for stype, result in results.items():
            if not result["ok"]:
                log.warning("Connector self-test failed for %s: %s", stype, result["message"])
        scheduler.start()

    try:
        webview.start(on_started, debug=dev)
    finally:
        scheduler.shutdown()
        db.dispose()


if __name__ == "__main__":
    multiprocessing.freeze_support()  # needed for the scraper worker in a PyInstaller build
    main()
