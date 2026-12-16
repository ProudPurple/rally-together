import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.db import seed_demo  # noqa: E402
from backend.db.session import Database  # noqa: E402


@pytest.fixture
def db(tmp_path):
    database = Database(tmp_path / "rally.db")
    yield database
    database.dispose()


@pytest.fixture
def demo_db(db):
    with db.session() as s:
        seed_demo.seed(s)
    return db


@pytest.fixture
def api(demo_db, tmp_path):
    from backend.api import Api
    from backend.events import EventBus
    from backend.services.settings_store import SettingsStore

    return Api(demo_db, SettingsStore(tmp_path / "settings.json"), EventBus())
