"""Start the Vite dev server, wait for it, then open the PyWebview window."""

from __future__ import annotations

import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
URL = "http://localhost:5173"


def wait_for(url: str, timeout: float = 30.0) -> None:
    """Poll the dev server until it answers or the timeout passes."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            urllib.request.urlopen(url, timeout=1)  # noqa: S310 - fixed localhost URL
            return
        except OSError:
            time.sleep(0.3)
    sys.exit(f"Vite did not start at {url} within {timeout:.0f}s")


def main() -> None:
    """Run Vite in the background and the desktop shell in the foreground."""
    npm = shutil.which("npm")
    if npm is None:
        sys.exit("npm was not found on PATH. Install Node.js 20 or newer.")
    vite = subprocess.Popen([npm, "run", "dev", "--", "--strictPort"], cwd=ROOT / "frontend")
    try:
        wait_for(URL)
        subprocess.run([sys.executable, str(ROOT / "main.py"), "--dev"], cwd=ROOT, check=False)
    finally:
        vite.terminate()


if __name__ == "__main__":
    main()
