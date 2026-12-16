from sqlalchemy import select, text

from backend.db import seed_demo
from backend.db.models import (
    EventOrg,
    HoursEntry,
    Organization,
    Shift,
    Signup,
    User,
)
from backend.db.repositories import Repo, UserRepo
from backend.db.session import Database
from backend.services import demo, ledger


def counts(db):
    with db.session() as s:
        r = Repo(s)
        return {m.__name__: r.count(m) for m in (User, Organization, EventOrg, Shift, Signup)}


def test_wal_and_foreign_keys_enabled(db):
    with db.engine.connect() as c:
        assert c.execute(text("PRAGMA journal_mode")).scalar() == "wal"
        assert c.execute(text("PRAGMA foreign_keys")).scalar() == 1


def test_seed_counts(demo_db):
    c = counts(demo_db)
    assert c["User"] == 41
    assert c["Organization"] == 3
    assert c["EventOrg"] == 13
    assert c["Shift"] == 62  # includes the community-calendar copy that dedupe merges
    assert c["Signup"] > 100


def test_demo_profile_has_23_verified_hours_toward_40(demo_db):
    with demo_db.session() as s:
        me = UserRepo(s).local_profile()
        assert me is not None and me.goal_hours == 40
        rows = s.scalars(select(HoursEntry).where(HoursEntry.user_id == me.id)).all()
        verified = sum(h.hours for h in rows if h.verification_method != "self")
        assert verified == 23


def test_reset_restores_same_seed(demo_db):
    before = counts(demo_db)
    with demo_db.session() as s:
        names_before = sorted(u.display_name for u in s.scalars(select(User)))
        s.add(Organization(name="Extra Org"))
    with demo_db.session() as s:
        demo.reset(s)
    assert counts(demo_db) == before
    with demo_db.session() as s:
        assert sorted(u.display_name for u in s.scalars(select(User))) == names_before


def test_load_refuses_when_data_exists(demo_db):
    import pytest

    from backend.errors import AppError

    with pytest.raises(AppError), demo_db.session() as s:
        demo.load(s)


def test_data_survives_restart(tmp_path):
    path = tmp_path / "rally.db"
    first = Database(path)
    with first.session() as s:
        seed_demo.seed(s)
    first.dispose()
    second = Database(path)
    assert counts(second)["Shift"] == 62
    second.dispose()


def test_seeded_ledger_verifies(demo_db):
    with demo_db.session() as s:
        report = ledger.verify(s)
    assert report.ok and report.checked > 50
