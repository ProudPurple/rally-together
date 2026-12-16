"""M8 security and reliability: secrets, backup and restore, migrations, offline, diagnostics."""

import socket
from pathlib import Path

from sqlalchemy import func, select, text

from backend.api import Api
from backend.db import seed_demo
from backend.db.models import HoursEntry, Shift, Signup, Source, User
from backend.db.session import Database, backup_before_migration
from backend.events import EventBus
from backend.logging_setup import configure
from backend.scrapers.base import ConnectorError
from backend.scrapers.csv_import import preview
from backend.services import backup, diagnostics
from backend.services.secrets import MemorySecretStore
from backend.services.settings_store import SettingsStore

SECRET = "sg-test-key-7f3a9c1d5e"


def counts(db: Database) -> dict[str, int]:
    with db.session() as s:
        return {
            m.__name__: s.scalar(select(func.count()).select_from(m))
            for m in (User, Shift, Signup, HoursEntry, Source)
        }


def db_bytes(db: Database) -> bytes:
    db.dispose()  # flush the WAL into the main file
    data = b"".join(
        Path(f"{db.path}{suffix}").read_bytes()
        for suffix in ("", "-wal")
        if Path(f"{db.path}{suffix}").exists()
    )
    return data


def test_api_key_never_reaches_the_database_file(demo_db, tmp_path):
    secrets = MemorySecretStore()
    api = Api(demo_db, SettingsStore(tmp_path / "s.json"), EventBus(), secrets=secrets)
    added = api.add_source("signupgenius_api", {"label": "My SUG", "api_key": SECRET})
    assert added["ok"], added
    assert SECRET in secrets._data.values()  # it went to the keychain instead
    assert SECRET.encode() not in db_bytes(demo_db)


def test_backup_restores_into_a_fresh_install(demo_db, tmp_path):
    settings = SettingsStore(tmp_path / "a" / "settings.json")
    settings.update({"theme": "dark", "text_size": 120})
    data = backup.create(demo_db, settings, "correct horse")
    assert data.startswith(backup.MAGIC)
    assert b"SQLite format" not in data  # encrypted, not just zipped
    before = counts(demo_db)

    fresh_db = Database(tmp_path / "b" / "rally.db")
    fresh_settings = SettingsStore(tmp_path / "b" / "settings.json")
    assert counts(fresh_db)["User"] == 0
    result = backup.restore(fresh_db, fresh_settings, data, "correct horse")
    assert result["restored"] and Path(result["previous_copy"]).exists()
    assert counts(fresh_db) == before
    assert fresh_settings.get()["theme"] == "dark"
    assert fresh_settings.get()["text_size"] == 120
    with fresh_db.session() as s:  # the restored database is fully usable
        assert s.execute(text("PRAGMA integrity_check")).scalar() == "ok"
    fresh_db.dispose()


def test_wrong_password_and_bad_files_are_refused(demo_db, tmp_path):
    settings = SettingsStore(tmp_path / "s.json")
    data = backup.create(demo_db, settings, "right password")
    fresh = Database(tmp_path / "f" / "rally.db")
    for bad, code in [
        ((data, "wrong password"), "BACKUP_PASSWORD"),
        ((b"not a backup at all", "right password"), "BACKUP_INVALID"),
        ((data, ""), "REQUIRED"),
    ]:
        out = Api(fresh, settings, EventBus())
        path = tmp_path / "x.rallybackup"
        path.write_bytes(bad[0])
        env = out.restore_data(bad[1], str(path))
        assert env["error"]["code"] == code
    assert counts(fresh)["User"] == 0  # nothing was replaced
    fresh.dispose()


def test_backup_password_rules(demo_db, tmp_path):
    api = Api(demo_db, SettingsStore(tmp_path / "s.json"), EventBus())
    assert api.backup_data("")["error"]["code"] == "REQUIRED"
    assert api.backup_data("short")["error"]["code"] == "PASSWORD_LENGTH"


def test_pre_migration_copy_only_when_an_upgrade_is_pending(tmp_path):
    path = tmp_path / "rally.db"
    db = Database(path)
    with db.session() as s:
        seed_demo.seed(s)
    assert backup_before_migration(path, db.engine) is None  # already at head
    with db.engine.begin() as conn:  # pretend an older version wrote this file
        conn.execute(text("UPDATE alembic_version SET version_num = '0001_initial'"))
    copy = backup_before_migration(path, db.engine)
    assert copy is not None and copy.exists() and copy.parent.name == "pre-migration"
    db.dispose()


def test_app_works_with_the_network_disabled(demo_db, tmp_path, monkeypatch):
    def no_network(*_args, **_kwargs):
        raise OSError("network disabled for this test")

    monkeypatch.setattr(socket.socket, "connect", no_network)
    monkeypatch.setattr(socket, "create_connection", no_network)
    bus = EventBus()
    seen: list[tuple[str, dict]] = []
    bus.subscribe(lambda name, payload: seen.append((name, payload)))
    api = Api(demo_db, SettingsStore(tmp_path / "s.json"), bus)
    for call in (
        api.get_app_state,
        api.get_dashboard,
        lambda: api.search_opportunities({}),
        api.list_hours,
        api.get_org_dashboard,
        lambda: api.run_report({"type": "fill_rate"}),
        lambda: api.kiosk_search(""),
        lambda: api.ask_help("how do I verify hours"),
    ):
        env = call()
        assert env["ok"], env

    # A real (non-demo) web source fails to connect: Rally flags offline but keeps working.
    added = api.add_source(
        "googleforms",
        {"url": "https://docs.google.com/forms/d/e/abc/viewform", "label": "Club form"},
    )
    assert added["ok"], added
    result = api.sync_source(added["data"]["id"])["data"]
    assert result["skipped"] == "failed"
    assert api.get_app_state()["data"]["offline"] is True
    assert ("network.status", {"offline": True}) in seen
    assert api.get_dashboard()["ok"]


def test_offline_flag_clears_after_a_successful_sync(api, monkeypatch):
    fix = "backend/scrapers/fixtures/riverbend_shifts.csv"
    config = {
        "path": fix,
        "mapping": preview(fix)["suggested"],
        "org_name": "Riverbend",
        "label": "R",
    }
    sid = api.add_source("csv", config)["data"]["id"]
    sync = api._sync
    real_fetch = sync.fetch

    def offline_fetch(_connector):
        raise ConnectorError("Could not reach the site", network=True)

    monkeypatch.setattr(sync, "fetch", offline_fetch)
    sync.sync_source(sid)
    assert sync.offline is True
    monkeypatch.setattr(sync, "fetch", real_fetch)
    assert sync.sync_source(sid).skipped is None
    assert sync.offline is False


def test_diagnostics_mask_secrets_and_include_log_tail(demo_db, tmp_path):
    import logging

    log_path = configure(tmp_path)
    logging.getLogger("rally.test").warning("GET /signups?user_key=%s&x=1", SECRET)
    api = Api(demo_db, SettingsStore(tmp_path / "s.json"), EventBus(), log_path=log_path)
    report = api.get_diagnostics()["data"]["text"]
    assert "Rally Together diagnostics" in report and "Hours ledger: intact" in report
    assert "user_key=[hidden]" in report
    assert SECRET not in report
    assert diagnostics.redact('api_key: "abc123"') == 'api_key: "[hidden]"'
    for h in logging.getLogger().handlers[:]:
        if getattr(h, "baseFilename", "").startswith(str(tmp_path)):
            logging.getLogger().removeHandler(h)
            h.close()


def test_demo_mode_switch_only_removes_demo_data(db, tmp_path):
    api = Api(db, SettingsStore(tmp_path / "s.json"), EventBus())
    assert api.set_demo_mode(True)["data"] is True
    assert api.get_app_state()["data"]["demo"] is True
    assert api.set_demo_mode(False)["data"] is False
    assert counts(db)["User"] == 0
    api.complete_setup({"role": "volunteer", "display_name": "Sam Example", "interests": []})
    env = api.set_demo_mode(False)
    assert env["error"]["code"] == "CONFLICT"
    assert counts(db)["User"] == 1
