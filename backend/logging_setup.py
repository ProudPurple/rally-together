"""Logging to a rotating file in the app data folder (plus the console in development)."""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

LOG_NAME = "rally.log"
MAX_BYTES = 1_000_000
BACKUPS = 3


def configure(data_dir: Path, level: int = logging.INFO) -> Path:
    """Send logs to ``<data_dir>/logs/rally.log`` (1 MB, 3 old files kept). Returns the path."""
    folder = data_dir / "logs"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / LOG_NAME
    handler = RotatingFileHandler(path, maxBytes=MAX_BYTES, backupCount=BACKUPS, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root = logging.getLogger()
    root.setLevel(level)
    root.addHandler(handler)
    if not any(isinstance(h, logging.StreamHandler) and h is not handler for h in root.handlers):
        root.addHandler(logging.StreamHandler())
    # urllib3 logs full request URLs at debug level, which can include API keys: keep it quiet.
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    return path
