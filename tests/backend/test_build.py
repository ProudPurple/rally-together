"""M10: the packaging script and the bundled-browser switch (no PyInstaller run here)."""

from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import pytest

from backend import config

ROOT = Path(__file__).resolve().parents[2]


def _load_build():
    spec = importlib.util.spec_from_file_location("rally_build", ROOT / "scripts" / "build.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_build_bundles_every_folder_the_backend_opens_by_path(tmp_path):
    build = _load_build()
    dests = {dest for _, dest in build.DATA_DIRS}
    # Each of these is read at run time through a path, so PyInstaller can't find it alone.
    assert "frontend/src/help/articles" in dests  # help center and help assistant
    assert "backend/db/migrations" in dests  # Alembic upgrade on startup
    assert "backend/scrapers/selectors" in dests  # CSS selectors kept in JSON
    assert "backend/scrapers/fixtures" in dests  # connector self-tests at startup
    assert "frontend/dist" in dests
    for src, _ in build.DATA_DIRS:
        if src != "frontend/dist":  # built by npm, may be absent in a fresh checkout
            assert (ROOT / src).is_dir(), src
    assert "backend" in build.COLLECT_SUBMODULES  # connectors load by name in the worker


def test_build_arguments_make_a_windowed_one_folder_app(tmp_path, monkeypatch):
    build = _load_build()
    monkeypatch.setattr(build, "DATA_DIRS", [("backend/scrapers/selectors", "sel")])
    args = build.pyinstaller_args(tmp_path / "rally.ico")
    assert args[0].endswith("main.py")
    assert "--onedir" in args and "--windowed" in args and "--onefile" not in args
    assert args[args.index("--name") + 1] == "RallyTogether"
    data = args[args.index("--add-data") + 1]
    assert data.endswith(f"{os.pathsep}sel")


def test_build_draws_a_multi_size_icon(tmp_path):
    from PIL import Image

    icon = _load_build().draw_icon(tmp_path / "rally.ico")
    with Image.open(icon) as img:
        assert (256, 256) in img.info["sizes"] and (16, 16) in img.info["sizes"]
        img.size = (256, 256)
        rgba = img.convert("RGBA")
        assert rgba.getpixel((0, 0))[3] == 0  # rounded corner is transparent
        assert rgba.getpixel((128, 20))[:3] == (0x2F, 0x7B, 0xEA)  # logo tile blue


@pytest.fixture
def frozen_exe(tmp_path, monkeypatch):
    exe = tmp_path / "RallyTogether.exe"
    exe.write_bytes(b"")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(exe))
    monkeypatch.delenv("PLAYWRIGHT_BROWSERS_PATH", raising=False)
    return tmp_path


def test_bundled_chromium_is_used_only_when_shipped(frozen_exe):
    assert config.use_bundled_browsers() is None
    assert "PLAYWRIGHT_BROWSERS_PATH" not in os.environ
    (frozen_exe / "ms-playwright").mkdir()
    assert config.use_bundled_browsers() == (frozen_exe / "ms-playwright").resolve()
    assert os.environ["PLAYWRIGHT_BROWSERS_PATH"] == str((frozen_exe / "ms-playwright").resolve())


def test_users_own_browser_path_wins(frozen_exe, monkeypatch):
    (frozen_exe / "ms-playwright").mkdir()
    monkeypatch.setenv("PLAYWRIGHT_BROWSERS_PATH", "C:/mine")
    assert config.use_bundled_browsers() is None
    assert os.environ["PLAYWRIGHT_BROWSERS_PATH"] == "C:/mine"


def test_source_runs_never_touch_the_browser_path(monkeypatch):
    monkeypatch.delattr(sys, "frozen", raising=False)
    monkeypatch.delenv("PLAYWRIGHT_BROWSERS_PATH", raising=False)
    assert config.use_bundled_browsers() is None
