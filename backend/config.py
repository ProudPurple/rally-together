"""Paths and runtime settings, read once at startup."""

from __future__ import annotations

import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEV_URL = os.environ.get("RALLY_DEV_URL", "http://localhost:5173")


def frontend_dist() -> Path:
    """Return the built UI folder, inside the PyInstaller bundle when frozen."""
    base = Path(getattr(sys, "_MEIPASS", PROJECT_ROOT))
    return base / "frontend" / "dist"


def help_articles_dir() -> Path:
    """Return the help articles folder (shared with the UI, bundled by PyInstaller)."""
    base = Path(getattr(sys, "_MEIPASS", PROJECT_ROOT))
    return base / "frontend" / "src" / "help" / "articles"


def use_bundled_browsers() -> Path | None:
    """Point Playwright at a Chromium shipped next to the built app, if there is one.

    ``scripts/build.py --bundle-chromium`` puts it in ``ms-playwright`` beside the .exe. It is
    only the last resort: connectors try the installed Edge or Chrome first. A value the user
    already set in ``PLAYWRIGHT_BROWSERS_PATH`` wins. The worker process inherits the setting.
    """
    if not getattr(sys, "frozen", False) or "PLAYWRIGHT_BROWSERS_PATH" in os.environ:
        return None
    bundled = Path(sys.executable).resolve().parent / "ms-playwright"
    if not bundled.is_dir():
        return None
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(bundled)
    return bundled


def app_data_dir() -> Path:
    """Return (and create) the per-user folder for the database and logs."""
    override = os.environ.get("RALLY_DATA_DIR")
    if override:
        path = Path(override)
    elif sys.platform == "win32":
        path = Path(os.environ.get("APPDATA", Path.home())) / "Rally"
    elif sys.platform == "darwin":
        path = Path.home() / "Library" / "Application Support" / "Rally"
    else:
        path = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "rally"
    path.mkdir(parents=True, exist_ok=True)
    return path
