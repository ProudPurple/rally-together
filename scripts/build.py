"""Build the Rally Together desktop app with PyInstaller.

Makes a one-folder build (``dist/RallyTogether/``), which starts faster and is more reliable
with Playwright than a one-file build, then zips it for copying to another computer.

Steps:
1. ``npm run build`` makes ``frontend/dist`` (skip with ``--skip-ui``).
2. The app icon is drawn from the logo with Pillow (no SVG renderer needed).
3. PyInstaller bundles Python, the backend and the data files the backend reads at run time:
   the built UI, help articles, Alembic migrations, scraper selectors and the fixtures the
   connector self-tests use.
4. ``--bundle-chromium`` copies Playwright's Chromium next to the app as a last-resort
   browser; normally the app reads pages with the Edge or Chrome already on the computer.

Usage: ``python scripts/build.py [--skip-ui] [--bundle-chromium] [--no-zip]``
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAME = "RallyTogether"
BUILD = ROOT / "build"
DIST = ROOT / "dist"
APP_DIR = DIST / NAME

# Folders the backend opens by path at run time: (source, folder inside the bundle).
DATA_DIRS = [
    ("frontend/dist", "frontend/dist"),
    ("frontend/src/help/articles", "frontend/src/help/articles"),
    ("backend/db/migrations", "backend/db/migrations"),
    ("backend/scrapers/selectors", "backend/scrapers/selectors"),
    ("backend/scrapers/fixtures", "backend/scrapers/fixtures"),
]

# Packages PyInstaller can't fully trace: connectors are loaded by name in the worker
# process, and Alembic and desktop-notifier import parts of themselves dynamically.
COLLECT_SUBMODULES = ["backend", "alembic", "desktop_notifier"]
COLLECT_DATA = ["alembic", "desktop_notifier"]


def build_ui() -> None:
    """Build the React UI into ``frontend/dist``."""
    npm = shutil.which("npm")
    if npm is None:
        sys.exit("npm was not found. Install Node.js 20+ or pass --skip-ui with a built UI.")
    subprocess.run([npm, "run", "build"], cwd=ROOT / "frontend", check=True)


def draw_icon(path: Path) -> Path:
    """Draw the linked-rings logo (``frontend/public/favicon.svg``) as a Windows .ico file."""
    from PIL import Image, ImageDraw  # Pillow ships with ReportLab

    size, scale = 256, 256 / 48
    blue, navy, white = "#2F7BEA", "#163255", "#FFFFFF"

    def ring(draw: ImageDraw.ImageDraw, cx: float, color: str, width: float) -> None:
        # The SVG strokes centre on r=9.5; Pillow draws the outline inside the box.
        outer = (9.5 + width / 2) * scale
        c = (cx * scale, 24 * scale)
        box = (c[0] - outer, c[1] - outer, c[0] + outer, c[1] + outer)
        draw.ellipse(box, outline=color, width=round(width * scale))

    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((0, 0, size - 1, size - 1), radius=13 * scale, fill=blue)
    ring(draw, 19, white, 4.5)
    ring(draw, 29, blue, 8)
    ring(draw, 29, navy, 4.5)
    # Over the top half, the white ring passes in front of the navy one so they interlock.
    top = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    top_draw = ImageDraw.Draw(top)
    ring(top_draw, 19, blue, 8)
    ring(top_draw, 19, white, 4.5)
    half = top.crop((0, 0, size, size // 2))
    img.alpha_composite(half, (0, 0))
    # Corners outside the rounded square stay transparent.
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, size - 1, size - 1), radius=13 * scale, fill=255)
    img.putalpha(mask)

    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    return path


def pyinstaller_args(icon: Path) -> list[str]:
    """Return the PyInstaller command-line arguments for the one-folder build."""
    sep = os.pathsep  # PyInstaller's --add-data uses ';' on Windows and ':' elsewhere
    args = [
        str(ROOT / "main.py"),
        "--name",
        NAME,
        "--onedir",
        "--windowed",
        "--noconfirm",
        "--clean",
        "--icon",
        str(icon),
        "--distpath",
        str(DIST),
        "--workpath",
        str(BUILD / "pyinstaller"),
        "--specpath",
        str(BUILD),
    ]
    for src, dest in DATA_DIRS:
        source = ROOT / src
        if not source.exists():
            sys.exit(f"{src} is missing. Build the UI first or check the checkout.")
        args += ["--add-data", f"{source}{sep}{dest}"]
    for pkg in COLLECT_SUBMODULES:
        args += ["--collect-submodules", pkg]
    for pkg in COLLECT_DATA:
        args += ["--collect-data", pkg]
    return args


# Lets .NET Framework load Python.Runtime.dll (pywebview's bridge) even when Windows has
# marked the unzipped files as downloaded and the app can't clear the mark itself.
EXE_CONFIG = """<?xml version="1.0" encoding="utf-8"?>
<configuration>
  <runtime>
    <loadFromRemoteSources enabled="true"/>
  </runtime>
</configuration>
"""


def write_exe_config() -> None:
    """Write ``RallyTogether.exe.config`` next to the exe."""
    (APP_DIR / f"{NAME}.exe.config").write_text(EXE_CONFIG, encoding="utf-8")


def bundle_chromium() -> None:
    """Copy Playwright's Chromium into ``dist/RallyTogether/ms-playwright``.

    ``backend.config.use_bundled_browsers`` points Playwright there at startup, so the
    built app can still read signup pages on a computer with neither Edge nor Chrome.
    """
    target = APP_DIR / "ms-playwright"
    env = {**os.environ, "PLAYWRIGHT_BROWSERS_PATH": str(target)}
    subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"], env=env, check=True)


def main() -> None:
    """Build the UI, the icon and the PyInstaller folder, then zip it."""
    parser = argparse.ArgumentParser(description="Build the Rally Together desktop app")
    parser.add_argument("--skip-ui", action="store_true", help="reuse frontend/dist as is")
    parser.add_argument(
        "--bundle-chromium", action="store_true", help="ship Playwright's Chromium as a fallback"
    )
    parser.add_argument("--no-zip", action="store_true", help="skip the .zip of the build")
    args = parser.parse_args()

    try:
        import PyInstaller.__main__ as pyinstaller
    except ImportError:
        sys.exit("PyInstaller is missing. Run `pip install -r requirements-dev.txt`.")

    if not args.skip_ui:
        build_ui()
    icon = draw_icon(BUILD / "rally.ico")
    pyinstaller.run(pyinstaller_args(icon))
    write_exe_config()
    if args.bundle_chromium:
        bundle_chromium()
    print(f"Built {APP_DIR / (NAME + '.exe')}")
    if not args.no_zip:
        archive = shutil.make_archive(str(DIST / f"{NAME}-windows"), "zip", DIST, NAME)
        print(f"Zipped to {archive}")


if __name__ == "__main__":
    main()
