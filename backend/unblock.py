"""Clear Windows' "downloaded from the internet" mark from the app's own files.

When the release zip is downloaded and unzipped with Explorer, Windows copies the zip's
Mark of the Web (a ``Zone.Identifier`` alternate data stream) onto every file inside.
.NET Framework then refuses to load ``Python.Runtime.dll``, so pywebview can't open its
window. Removing the mark from the files in our own install folder fixes that before the
window starts. A ``RallyTogether.exe.config`` next to the exe (written by
``scripts/build.py``) also lets .NET load the file when the folder is read-only.
"""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

log = logging.getLogger("rally.unblock")

MARK = ":Zone.Identifier"
SUFFIXES = {".dll", ".exe", ".pyd"}


def clear_download_marks(folder: Path) -> int:
    """Remove the Zone.Identifier stream from program files under ``folder``.

    Returns how many files were unblocked. Files we can't change are skipped, since the
    app should still try to start.
    """
    cleared = 0
    for root, _dirs, files in os.walk(folder):
        for name in files:
            if Path(name).suffix.lower() not in SUFFIXES:
                continue
            try:
                os.remove(os.path.join(root, name) + MARK)
            except FileNotFoundError:
                continue  # not marked
            except OSError as exc:
                log.debug("Could not unblock %s: %s", name, exc)
                continue
            cleared += 1
    return cleared


def unblock_bundle() -> None:
    """Unblock the PyInstaller install folder; does nothing outside a Windows build."""
    if sys.platform != "win32" or not getattr(sys, "frozen", False):
        return
    count = clear_download_marks(Path(sys.executable).parent)
    if count:
        log.info("Removed the internet-download mark from %d program files", count)
