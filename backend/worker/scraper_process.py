"""Run a connector's ``fetch`` in its own process with a timeout.

Playwright can hang on a slow or broken page; running it in a child process means the
window never freezes and a stuck fetch can simply be killed. The child never touches the
database, so killing it mid-fetch cannot leave the database half-written.
"""

from __future__ import annotations

import importlib
import multiprocessing as mp
from datetime import datetime
from multiprocessing.connection import Connection
from typing import Any

from backend.scrapers.base import Connector, ConnectorError, RawSnapshot

DEFAULT_TIMEOUT_S = 90.0


def class_path(cls: type[Connector]) -> str:
    """Return ``module:ClassName`` so the child process can import the connector."""
    return f"{cls.__module__}:{cls.__qualname__}"


def _child(conn: Connection, path: str, config: dict[str, Any]) -> None:
    from backend.services.secrets import KeyringSecretStore

    try:
        module_name, cls_name = path.split(":")
        cls = getattr(importlib.import_module(module_name), cls_name)
        snap: RawSnapshot = cls(config, KeyringSecretStore()).fetch()
        conn.send(("ok", snap.content, snap.content_type, snap.fetched_at.isoformat(), snap.url))
    except ConnectorError as exc:
        conn.send(("error", str(exc), exc.needs_repair))
    except Exception as exc:  # noqa: BLE001 - anything else is reported, not raised, across processes
        conn.send(("error", f"{type(exc).__name__}: {exc}", False))
    finally:
        conn.close()


def fetch_in_worker(
    cls: type[Connector], config: dict[str, Any], timeout: float = DEFAULT_TIMEOUT_S
) -> RawSnapshot:
    """Run ``cls(config).fetch()`` in a child process; kill it after ``timeout`` seconds."""
    ctx = mp.get_context("spawn")
    recv, send = ctx.Pipe(duplex=False)
    proc = ctx.Process(target=_child, args=(send, class_path(cls), config), daemon=True)
    proc.start()
    send.close()
    try:
        if not recv.poll(timeout):
            raise ConnectorError(f"The page took longer than {timeout:.0f} seconds to load.")
        try:
            msg = recv.recv()
        except EOFError:
            raise ConnectorError("The scraper process stopped unexpectedly.") from None
    finally:
        if proc.is_alive():
            proc.kill()
        proc.join(5)
        recv.close()
    if msg[0] == "error":
        raise ConnectorError(msg[1], needs_repair=msg[2])
    _, content, content_type, fetched_at, url = msg
    return RawSnapshot(content, content_type, datetime.fromisoformat(fetched_at), url)
