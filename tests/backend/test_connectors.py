from datetime import date, datetime

import pytest

from backend.errors import AppError
from backend.scrapers import registry, timeparse
from backend.scrapers.base import ConnectorError, RawSnapshot
from backend.scrapers.csv_import import CsvConnector, preview, suggest_mapping
from backend.scrapers.googleforms import GoogleFormsConnector
from backend.scrapers.ical_feed import IcalConnector
from backend.scrapers.signupgenius_api import SignUpGeniusApiConnector
from backend.scrapers.signupgenius_web import SignUpGeniusWebConnector, parse_slots
from backend.services import health

FIX = "backend/scrapers/fixtures/"
REF = datetime(2027, 1, 1, 12).astimezone()


def snap(name):
    with open(FIX + name, "rb") as f:
        return RawSnapshot(f.read(), "fixture", REF)


def test_every_connector_self_test_passes_offline():
    results = health.run_self_tests()
    assert set(results) >= {"csv", "ical_feed", "googleforms", "signupgenius_web"}
    assert all(r["ok"] for r in results.values()), results


def test_csv_normalize():
    records = CsvConnector({}).normalize(snap("riverbend_shifts.csv"))
    assert len(records) == 4
    walk = records[0]
    assert walk.title == "Dog Walking" and walk.capacity == 6 and walk.filled == 4
    assert walk.starts_at.hour == 9 and walk.ends_at.hour == 11
    assert walk.starts_at.date() == date(2027, 1, 9)


def test_csv_missing_column_needs_repair():
    conn = CsvConnector({"mapping": {"title": "Nope", "date": "Date", "time_range": "x"}})
    with pytest.raises(ConnectorError) as exc:
        conn.normalize(snap("riverbend_shifts.csv"))
    assert exc.value.needs_repair


def test_csv_preview_suggests_mapping():
    result = preview(FIX + "riverbend_shifts.csv")
    assert result["headers"][0] == "Role"
    assert result["suggested"]["title"] == "Role"
    assert result["suggested"]["date"] == "Date"
    assert suggest_mapping(["Start", "End"]) == {"start_time": "Start", "end_time": "End"}


def test_csv_config_requires_mapping():
    with pytest.raises(AppError) as exc:
        CsvConnector.validate_config({"path": FIX + "riverbend_shifts.csv", "mapping": {}})
    assert exc.value.code == "CSV_COLUMN_UNMAPPED"


def test_ical_skips_all_day_events():
    records = IcalConnector({}).normalize(snap("lakeside_calendar.ics"))
    assert [r.title for r in records] == ["Reading Buddies", "Book Sort"]
    assert records[0].org_name == "Lakeside Literacy Project"
    assert "literacy" in records[0].tags
    assert (records[0].ends_at - records[0].starts_at).seconds == 90 * 60


def test_googleforms_finds_shift_options_only():
    records = GoogleFormsConnector({}).normalize(snap("googleform_bookdrive.html"))
    assert len(records) == 3
    assert records[0].capacity == 3 and records[0].filled == 0
    assert records[1].capacity is None
    assert records[0].starts_at.date() == date(2027, 1, 9)
    assert records[0].title == "Lakeside Book Drive Volunteers"


def test_googleforms_without_data_needs_repair():
    bad = RawSnapshot(b"<html>sign in</html>", "text/html", REF)
    with pytest.raises(ConnectorError) as exc:
        GoogleFormsConnector({}).normalize(bad)
    assert exc.value.needs_repair


def test_signupgenius_carries_date_and_time_forward():
    records = SignUpGeniusWebConnector({}).normalize(snap("signupgenius_winterdrive.json"))
    assert len(records) == 4
    checkin = records[1]
    assert checkin.title.endswith("Food check-in table")
    assert checkin.starts_at == records[0].starts_at
    assert (checkin.capacity, checkin.filled) == (2, 2)
    assert records[2].starts_at.hour == 12 and records[2].starts_at.minute == 30
    assert records[3].starts_at.date() == date(2027, 1, 17)


def test_signupgenius_empty_page_needs_repair():
    bad = RawSnapshot(b'{"rows": []}', "application/json", REF)
    with pytest.raises(ConnectorError) as exc:
        SignUpGeniusWebConnector({}).normalize(bad)
    assert exc.value.needs_repair


@pytest.mark.parametrize(
    "text,expected",
    [
        ("2 of 6 slots filled", (6, 2)),
        ("All 3 slots filled", (3, 3)),
        ("4 slots", (4, 0)),
        (None, (None, None)),
    ],
)
def test_parse_slots(text, expected):
    assert parse_slots(text) == expected


def test_source_url_must_match_connector():
    with pytest.raises(AppError) as exc:
        SignUpGeniusWebConnector.validate_config({"url": "https://example.org/go/x"})
    assert exc.value.code == "SOURCE_URL_MISMATCH"
    with pytest.raises(AppError) as exc:
        SignUpGeniusWebConnector.validate_config({"url": "http://www.signupgenius.com/go/x"})
    assert exc.value.code == "URL_SCHEME"
    ok = SignUpGeniusWebConnector.validate_config({"url": "https://www.signupgenius.com/go/x"})
    assert ok["url"].startswith("https://www.signupgenius.com")


def test_api_connector_skips_cleanly_without_key():
    with pytest.raises(ConnectorError, match="No SignUpGenius API key"):
        SignUpGeniusApiConnector({}, None).fetch()


def test_registry_knows_all_types():
    assert registry.get("csv") is CsvConnector


@pytest.mark.parametrize(
    "date_text,time_text,start,end",
    [
        ("Sat, Jan 9", "9:00am - 12:00pm", (2027, 1, 9, 9, 0), (12, 0)),
        ("01/16/2027 (Sat.)", "12:30 PM to 3 PM", (2027, 1, 16, 12, 30), (15, 0)),
        ("January 23rd", "7pm-1am", (2027, 1, 23, 19, 0), (1, 0)),
    ],
)
def test_timeparse(date_text, time_text, start, end):
    s, e = timeparse.parse_range(date_text, time_text, date(2027, 1, 1))
    assert (s.year, s.month, s.day, s.hour, s.minute) == start
    assert (e.hour, e.minute) == end and e > s
