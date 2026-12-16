"""M6 reports: every type and group-by, presets, CSV and PDF exports, service letter."""

import csv
import io

import pytest
from sqlalchemy import select

from backend.db.models import HoursEntry, User
from backend.errors import AppError
from backend.services import exports, hours, reports


def code_of(fn, *args, **kwargs):
    with pytest.raises(AppError) as exc:
        fn(*args, **kwargs)
    return exc.value.code


ALL_CASES = [
    (t.key, group, metric)
    for t in reports.TYPES.values()
    for group in t.groupers
    for metric in t.metrics
]


@pytest.mark.parametrize(("kind", "group", "metric"), ALL_CASES)
def test_every_type_group_and_metric_runs(demo_db, kind, group, metric):
    with demo_db.session() as s:
        result = reports.run(s, {"type": kind, "group_by": group, "metric": metric, "scope": "all"})
    assert result["spec"]["group_by"] == group
    assert result["rows"], f"{kind} by {group} returned no rows on demo data"
    for row in result["rows"]:
        assert set(row["values"]) == set(reports.TYPES[kind].metrics)
        assert row["label"]


def test_hours_summary_matches_hours_totals(demo_db):
    with demo_db.session() as s:
        me = s.scalars(select(User).where(User.is_local_profile)).one()
        expected = hours.totals(
            list(s.scalars(select(HoursEntry).where(HoursEntry.user_id == me.id)))
        )
        result = reports.run(s, {"type": "hours_summary", "group_by": "organization"})
    assert result["totals"]["total_hours"] == expected["total"]
    assert result["totals"]["verified_hours"] == expected["verified"]
    assert sum(r["values"]["total_hours"] for r in result["rows"]) == pytest.approx(
        expected["total"]
    )


def test_date_and_org_filters_narrow_results(demo_db):
    with demo_db.session() as s:
        everything = reports.run(s, {"type": "fill_rate", "group_by": "event"})
        first_org = s.scalars(
            select(HoursEntry.org_id).where(HoursEntry.org_id.is_not(None))
        ).first()
        narrowed = reports.run(
            s,
            {
                "type": "hours_summary",
                "group_by": "organization",
                "scope": "all",
                "filters": {"org_ids": [first_org]},
            },
        )
        empty = reports.run(
            s,
            {"type": "fill_rate", "filters": {"date_from": "2001-01-01", "date_to": "2001-01-02"}},
        )
    assert len(narrowed["rows"]) == 1
    assert everything["rows"] and not empty["rows"]
    assert empty["totals"]["fill_rate"] is None


def test_spec_validation(demo_db):
    with demo_db.session() as s:
        assert code_of(reports.run, s, {"type": "nope"}) == "INVALID_CHOICE"
        assert (
            code_of(reports.run, s, {"type": "fill_rate", "group_by": "person"}) == "INVALID_CHOICE"
        )
        assert (
            code_of(reports.run, s, {"type": "fill_rate", "metric": "entries"}) == "INVALID_CHOICE"
        )
        assert code_of(reports.run, s, {"type": "fill_rate", "chart": "radar"}) == "INVALID_CHOICE"
        pie_rate = {"type": "fill_rate", "metric": "fill_rate", "chart": "pie"}
        assert code_of(reports.run, s, pie_rate) == "INVALID_CHOICE"
        bad_range = {
            "type": "fill_rate",
            "filters": {"date_from": "2026-05-02", "date_to": "2026-05-01"},
        }
        assert code_of(reports.run, s, bad_range) == "RANGE_START_AFTER_END"
        assert (
            code_of(reports.run, s, {"type": "fill_rate", "filters": {"date_from": "May"}})
            == "DATE_FORMAT"
        )


def test_preset_reruns_identically(demo_db):
    spec = {
        "type": "participation",
        "group_by": "person",
        "metric": "attendance_rate",
        "chart": "line",
        "filters": {"date_to": "2027-01-31"},
    }
    with demo_db.session() as s:
        saved = reports.save_preset(s, "Attendance by person", spec)
        first = reports.run(s, spec)
    with demo_db.session() as s:
        preset = next(p for p in reports.list_presets(s) if p["id"] == saved["id"])
        again = reports.run(
            s, preset["spec"], now=reports.datetime.fromisoformat(first["generated_at"])
        )
    assert again["rows"] == first["rows"]
    assert again["spec"] == first["spec"]


def test_preset_name_required_and_same_name_replaces(demo_db):
    with demo_db.session() as s:
        assert code_of(reports.save_preset, s, " ", {"type": "fill_rate"}) == "REQUIRED"
        a = reports.save_preset(s, "Mine", {"type": "fill_rate"})
        b = reports.save_preset(s, "Mine", {"type": "fill_rate", "chart": "line"})
        assert a["id"] == b["id"] and b["spec"]["chart"] == "line"
        reports.delete_preset(s, a["id"])
        assert all(p["name"] != "Mine" for p in reports.list_presets(s))


def test_demo_data_has_journey_presets(demo_db):
    with demo_db.session() as s:
        names = {p["name"] for p in reports.list_presets(s)}
    assert {"Fall hours by organization", "No-show rate by event"} <= names


def test_csv_has_bom_and_headers_excel_reads(demo_db):
    with demo_db.session() as s:
        result = reports.run(s, {"type": "fill_rate", "group_by": "weekday"})
    data = exports.report_csv(result)
    assert data.startswith(b"\xef\xbb\xbf")
    rows = list(csv.reader(io.StringIO(data.decode("utf-8-sig"))))
    assert rows[0] == ["Weekday", "Capacity", "Filled", "Fill rate"]
    assert rows[-1][0] == "Total"
    assert all(r[3].endswith("%") or r[3] == "-" for r in rows[1:])


@pytest.mark.parametrize("chart", ["bar", "line", "pie", "table"])
def test_pdf_has_chart_and_filters(demo_db, chart):
    metric = "signups" if chart == "pie" else "no_show_rate"
    with demo_db.session() as s:
        result = reports.run(
            s,
            {
                "type": "participation",
                "group_by": "event",
                "metric": metric,
                "chart": chart,
                "filters": {"date_from": "2026-01-01"},
            },
        )
    drawing = exports._chart(result, 400, 200)
    assert (drawing is None) == (chart == "table")
    pdf = exports.report_pdf(result)
    assert pdf.startswith(b"%PDF") and len(pdf) > 1500
    assert any("2026-01-01" in line for line in result["filters_text"])


def test_service_letter_pdf(demo_db):
    with demo_db.session() as s:
        pdf = reports.service_letter(s, {"date_from": "2026-08-01"})
        assert pdf.startswith(b"%PDF")
        assert code_of(
            reports.service_letter, s, {"date_from": "2026-08-02", "date_to": "2026-08-01"}
        ) == ("RANGE_START_AFTER_END")


def test_pie_folds_small_slices_into_other(demo_db):
    with demo_db.session() as s:
        result = reports.run(
            s, {"type": "participation", "group_by": "event", "metric": "signups", "chart": "pie"}
        )
    assert len(result["rows"]) > 8
    drawing = exports._chart(result, 400, 200)
    pie = next(c for c in drawing.contents if c.__class__.__name__ == "Pie")
    assert len(pie.data) == 8
    assert sum(pie.data) == result["totals"]["signups"]
