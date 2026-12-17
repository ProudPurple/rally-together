"""Tests for clearing the Windows download mark from the app's files."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

from backend.unblock import MARK, clear_download_marks

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="NTFS data streams")


def _mark(path: Path) -> None:
    with open(str(path) + MARK, "w", encoding="ascii") as f:
        f.write("[ZoneTransfer]\nZoneId=3\n")


def test_clears_mark_from_program_files_only(tmp_path: Path) -> None:
    dll = tmp_path / "runtime" / "Python.Runtime.dll"
    dll.parent.mkdir()
    dll.write_bytes(b"MZ")
    note = tmp_path / "readme.txt"
    note.write_text("hi")
    _mark(dll)
    _mark(note)

    assert clear_download_marks(tmp_path) == 1
    assert not os.path.exists(str(dll) + MARK)
    assert os.path.exists(str(note) + MARK)
    assert dll.read_bytes() == b"MZ"


def test_unmarked_files_are_left_alone(tmp_path: Path) -> None:
    (tmp_path / "a.dll").write_bytes(b"MZ")
    assert clear_download_marks(tmp_path) == 0
