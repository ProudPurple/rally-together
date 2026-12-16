"""Engine and session factory: SQLite in WAL mode with foreign keys on.

Also owns whole-file operations: consistent snapshots (for backups and the copy made before
each migration) and swapping in a restored database.
"""

from __future__ import annotations

import logging
import shutil
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"
KEEP_PRE_MIGRATION_COPIES = 3
log = logging.getLogger(__name__)


def make_engine(db_path: Path) -> Engine:
    """Create an engine for ``db_path`` with the WAL and foreign-key pragmas set per connection."""
    engine = create_engine(
        f"sqlite:///{db_path}", connect_args={"check_same_thread": False, "timeout": 15}
    )

    @event.listens_for(engine, "connect")
    def _set_pragmas(dbapi_conn: Any, _record: Any) -> None:  # noqa: ANN401
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA journal_mode=WAL")
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    return engine


def _alembic_config() -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", str(MIGRATIONS_DIR))
    return cfg


def snapshot(src: Path, dest: Path) -> None:
    """Copy a live SQLite file consistently (SQLite's backup API includes WAL contents)."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(src) as source, sqlite3.connect(dest) as target:
        source.backup(target)
    target.close()
    source.close()


def pending_migration(engine: Engine) -> tuple[str | None, str | None]:
    """(current revision, head revision) so callers can tell if an upgrade will run."""
    head = ScriptDirectory.from_config(_alembic_config()).get_current_head()
    with engine.connect() as conn:
        current = MigrationContext.configure(conn).get_current_revision()
    return current, head


def backup_before_migration(db_path: Path, engine: Engine) -> Path | None:
    """Save a dated copy of an existing database before a schema upgrade touches it.

    Only runs when there is real data and an upgrade is pending; keeps the newest three.
    """
    if not db_path.exists() or db_path.stat().st_size == 0:
        return None
    current, head = pending_migration(engine)
    if current is None or current == head:
        return None
    folder = db_path.parent / "pre-migration"
    dest = folder / f"{db_path.stem}-{current}-{datetime.now():%Y%m%d-%H%M%S}.db"
    snapshot(db_path, dest)
    for old in sorted(folder.glob(f"{db_path.stem}-*.db"))[:-KEEP_PRE_MIGRATION_COPIES]:
        old.unlink(missing_ok=True)
    log.info("Saved pre-migration copy %s", dest)
    return dest


class MigrationError(RuntimeError):
    """A schema upgrade would leave rows pointing at missing rows; nothing was changed."""


def migration_engine(url: str) -> Engine:
    """Engine for schema upgrades: one real SQLite transaction, foreign keys off.

    SQLite can only drop or change a column by copying the table and dropping the old one
    (Alembic's batch mode). With foreign keys on, dropping a table that other rows point at
    fails, so they are switched off for the upgrade and checked afterwards instead.

    Python's sqlite3 module normally starts transactions only before INSERT/UPDATE/DELETE and
    runs other statements outside them, so a failed upgrade could keep some schema changes
    and lose others. Turning that off (``isolation_level = None``) and emitting ``BEGIN``
    ourselves makes the whole upgrade one all-or-nothing transaction.
    """
    engine = create_engine(url, connect_args={"timeout": 15}, poolclass=NullPool)

    @event.listens_for(engine, "connect")
    def _connect(dbapi_conn: Any, _record: Any) -> None:  # noqa: ANN401
        dbapi_conn.isolation_level = None  # SQLAlchemy owns BEGIN/COMMIT from here
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA journal_mode=WAL")
        cur.execute("PRAGMA foreign_keys=OFF")  # only allowed outside a transaction
        cur.close()

    @event.listens_for(engine, "begin")
    def _begin(conn: Any) -> None:  # noqa: ANN401
        conn.exec_driver_sql("BEGIN")

    return engine


def run_migrations(engine: Engine) -> None:
    """Bring the database up to the latest Alembic revision, all or nothing.

    Runs on its own connection (see ``migration_engine``). Before committing it runs
    ``PRAGMA foreign_key_check``; if any row points at a missing row, the upgrade is rolled
    back and ``MigrationError`` is raised, so the database stays exactly as it was.
    """
    cfg = _alembic_config()
    migrator = migration_engine(engine.url.render_as_string(hide_password=False))
    try:
        with migrator.begin() as conn:
            cfg.attributes["connection"] = conn
            command.upgrade(cfg, "head")
            broken = conn.exec_driver_sql("PRAGMA foreign_key_check").fetchall()
            if broken:
                tables = sorted({row[0] for row in broken})
                raise MigrationError(
                    "The database update was undone because some rows would point at "
                    f"missing rows in: {', '.join(tables)}."
                )
    finally:
        migrator.dispose()


class Database:
    """Owns the engine and hands out sessions (one per bridge call or job)."""

    def __init__(self, db_path: Path, migrate: bool = True) -> None:
        """Open (and by default migrate) the database at ``db_path``."""
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self.path = db_path
        self.engine = make_engine(db_path)
        if migrate:
            backup_before_migration(db_path, self.engine)
            run_migrations(self.engine)
        self._factory = sessionmaker(self.engine, expire_on_commit=False)

    @contextmanager
    def session(self) -> Iterator[Session]:
        """Yield a session that commits on success and rolls back on error."""
        s = self._factory()
        try:
            yield s
            s.commit()
        except Exception:
            s.rollback()
            raise
        finally:
            s.close()

    def dispose(self) -> None:
        """Close all pooled connections."""
        self.engine.dispose()

    def snapshot_to(self, dest: Path) -> None:
        """Write a consistent copy of the live database to ``dest``."""
        snapshot(self.path, dest)

    def replace_with(self, new_file: Path) -> Path:
        """Swap in another database file (a restore), keeping the current one as a copy.

        Connections are closed first, stale WAL files removed, and the restored file is
        migrated so a backup from an older version opens in this one. Returns the copy's path.
        """
        keep = (
            self.path.parent / "pre-restore" / f"{self.path.stem}-{datetime.now():%Y%m%d-%H%M%S}.db"
        )
        snapshot(self.path, keep)
        self.engine.dispose()
        for suffix in ("-wal", "-shm"):
            Path(f"{self.path}{suffix}").unlink(missing_ok=True)
        shutil.copyfile(new_file, self.path)
        self.engine = make_engine(self.path)
        run_migrations(self.engine)
        self._factory = sessionmaker(self.engine, expire_on_commit=False)
        return keep
