"""``rallytogether://`` links: the kiosk's QR codes hold one, and opening it starts the app.

``parse_link`` turns a link into a screen of the app (only known, well-formed links are
accepted, so a crafted link can't send the UI anywhere else). ``register_protocol`` tells
Windows to start Rally Together when such a link is opened, for the current user only
(``HKEY_CURRENT_USER``, no administrator rights needed).
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path
from types import ModuleType
from urllib.parse import parse_qs, urlsplit

from backend.services.kiosk import LINK_SCHEME

log = logging.getLogger("rally")

MAX_ID = 10**9


def parse_link(url: str) -> str | None:
    """Return the app route for a rallytogether:// link, or None if it isn't one we know."""
    try:
        parts = urlsplit((url or "").strip())
    except ValueError:
        return None
    if parts.scheme.lower() != LINK_SCHEME:
        return None
    # rallytogether://checkin?event=4 puts "checkin" in the host part; accept a path form too.
    target = (parts.netloc or parts.path.strip("/")).lower()
    if target != "checkin":
        return None
    raw = parse_qs(parts.query).get("event", [""])[0]
    if not raw.isdigit() or not 0 < int(raw) < MAX_ID:
        return None
    return f"/checkin/{int(raw)}"


def find_link(argv: list[str]) -> str | None:
    """The first argument that is a rallytogether:// link (Windows passes it as ``%1``)."""
    prefix = f"{LINK_SCHEME}:"
    return next((a for a in argv if a.lower().startswith(prefix)), None)


def launch_command() -> str:
    """The command Windows runs for a link: the built app, or ``python main.py`` in development."""
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" "%1"'
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    python = pythonw if pythonw.exists() else Path(sys.executable)
    main = Path(__file__).resolve().parent.parent / "main.py"
    return f'"{python}" "{main}" "%1"'


def register_protocol(winreg: ModuleType | None = None) -> bool:
    """Register rallytogether:// for the current Windows user; returns True if it changed.

    Runs at every start and only writes when the saved command differs (the app was moved or
    updated). Other systems are skipped: macOS registers link types in the app bundle at build.
    """
    if winreg is None:
        if sys.platform != "win32":
            return False
        import winreg as _winreg

        winreg = _winreg
    key_path = rf"Software\Classes\{LINK_SCHEME}"
    command = launch_command()
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path + r"\shell\open\command") as key:
            if winreg.QueryValueEx(key, "")[0] == command:
                return False
    except OSError:
        pass  # not registered yet
    try:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key_path) as key:
            winreg.SetValueEx(key, "", 0, winreg.REG_SZ, "URL:Rally Together check-in")
            winreg.SetValueEx(key, "URL Protocol", 0, winreg.REG_SZ, "")
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key_path + r"\shell\open\command") as key:
            winreg.SetValueEx(key, "", 0, winreg.REG_SZ, command)
    except OSError as exc:
        log.warning("Couldn't register rallytogether:// links: %s", exc)
        return False
    return True
