"""Encrypted backup and restore: everything in one file you can move between computers.

File layout: the magic bytes ``RALLYBK1``, a 16-byte random salt, then a Fernet token
(AES-128 in CBC mode with an HMAC-SHA256 check) of a zip holding ``rally.db`` and
``settings.json``. The Fernet key comes from the user's password through scrypt, so the
password itself is never stored and a wrong password fails the HMAC check cleanly.

API keys stay in the operating system's keychain and are deliberately not included: a
backup file that leaves the computer never carries a secret. After restoring on a new
computer, re-enter any API keys in Sources.
"""

from __future__ import annotations

import base64
import io
import json
import os
import sqlite3
import tempfile
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

from backend.db.session import Database
from backend.errors import AppError
from backend.services import validation as v
from backend.services.settings_store import SettingsStore

MAGIC = b"RALLYBK1"
SALT_BYTES = 16
MIN_PASSWORD = 8
# scrypt cost: about a tenth of a second on a laptop, slow enough to make guessing expensive.
SCRYPT_N, SCRYPT_R, SCRYPT_P = 2**15, 8, 1


def derive_key(password: str, salt: bytes) -> bytes:
    """Turn a password into a Fernet key with scrypt."""
    kdf = Scrypt(salt=salt, length=32, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P)
    return base64.urlsafe_b64encode(kdf.derive(password.encode("utf-8")))


def check_password(password: str) -> str:
    """Backup passwords need at least 8 characters (format check, mirrored in the UI)."""
    if not password:
        v.fail(v.Rule.REQUIRED, "Enter a password for the backup.", "password")
    if len(password) < MIN_PASSWORD:
        v.fail(
            v.Rule.PASSWORD_LENGTH,
            f"Use at least {MIN_PASSWORD} characters so the backup is hard to guess.",
            "password",
        )
    return password


def create(db: Database, settings: SettingsStore, password: str) -> bytes:
    """Build the encrypted backup bytes."""
    check_password(password)
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "rally.db"
        db.snapshot_to(copy)
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.write(copy, "rally.db")
            zf.writestr("settings.json", json.dumps(settings.get(), indent=2))
            zf.writestr(
                "manifest.json",
                json.dumps({"format": 1, "created_at": datetime.now(UTC).isoformat()}),
            )
    salt = os.urandom(SALT_BYTES)
    token = Fernet(derive_key(password, salt)).encrypt(buf.getvalue())
    return MAGIC + salt + token


def _open(data: bytes, password: str) -> zipfile.ZipFile:
    if not data.startswith(MAGIC) or len(data) <= len(MAGIC) + SALT_BYTES:
        v.fail(v.Rule.BACKUP_INVALID, "That file isn't a Rally Together backup.", "path")
    salt = data[len(MAGIC) : len(MAGIC) + SALT_BYTES]
    try:
        plain = Fernet(derive_key(password, salt)).decrypt(data[len(MAGIC) + SALT_BYTES :])
    except InvalidToken:
        v.fail(
            v.Rule.BACKUP_PASSWORD,
            "That password doesn't open this backup. Check it and try again.",
            "password",
        )
        raise AssertionError from None
    zf = zipfile.ZipFile(io.BytesIO(plain))
    if "rally.db" not in zf.namelist():
        v.fail(v.Rule.BACKUP_INVALID, "The backup is missing its database.", "path")
    return zf


def restore(db: Database, settings: SettingsStore, data: bytes, password: str) -> dict[str, Any]:
    """Decrypt, check and swap in a backup. The current database is kept as a copy first."""
    if not password:
        v.fail(v.Rule.REQUIRED, "Enter the backup's password.", "password")
    zf = _open(data, password)
    with tempfile.TemporaryDirectory() as tmp:
        restored = Path(tmp) / "rally.db"
        restored.write_bytes(zf.read("rally.db"))
        with sqlite3.connect(restored) as conn:
            ok = conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        conn.close()
        if not ok:
            raise AppError(v.Rule.BACKUP_INVALID, "The backup's database is damaged.", "path")
        kept = db.replace_with(restored)
    if "settings.json" in zf.namelist():
        saved = json.loads(zf.read("settings.json"))
        known = {k: saved[k] for k in settings.get() if k in saved}
        try:
            settings.update(known)
        except AppError:
            pass  # a setting from a newer version; keep this computer's value
    return {"restored": True, "previous_copy": str(kept)}
