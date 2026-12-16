"""File exports: calendar (.ics), report CSV and PDF, and the service letter PDF.

PDFs use ReportLab's own vector charts (reportlab.graphics), so no browser screenshot is
needed and the file looks the same on every computer.
"""

from __future__ import annotations

import csv
import io
from collections.abc import Iterable
from datetime import UTC, date, datetime
from typing import Any

from icalendar import Calendar, Event

from backend.db.models import Shift


def shifts_to_ics(shifts: Iterable[Shift]) -> str:
    """Build an iCalendar file with one event per shift (times in UTC)."""
    cal = Calendar()
    cal.add("prodid", "-//Rally Together//Volunteer Hub//EN")
    cal.add("version", "2.0")
    stamp = datetime.now(UTC)
    for shift in shifts:
        opp = shift.opportunity
        ev = Event()
        ev.add("uid", f"rally-shift-{shift.id}@rally.local")
        ev.add("dtstamp", stamp)
        ev.add("dtstart", shift.starts_at.astimezone(UTC))
        ev.add("dtend", shift.ends_at.astimezone(UTC))
        ev.add("summary", f"{opp.title} ({opp.org.name})")
        if opp.location_text:
            ev.add("location", opp.location_text)
        if shift.source_url:
            ev.add("url", shift.source_url)
        if opp.description:
            ev.add("description", opp.description)
        cal.add_component(ev)
    return cal.to_ical().decode()


# ----- Reports -----

ACCENT = "#163255"
SERIES = "#257de0"
# Validated categorical order (colorblind-safe adjacent pairs); the table carries exact values.
PIE_COLORS = (
    "#257de0",
    "#f47230",
    "#00b894",
    "#f2a600",
    "#ee7fac",
    "#008a17",
    "#6a4ce2",
    "#ec4647",
)


def report_csv(result: dict[str, Any]) -> bytes:
    """CSV with a header row. UTF-8 with a byte-order mark so Excel reads accents correctly."""
    from backend.services.reports import table

    header, body = table(result)
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\r\n")
    writer.writerow(header)
    writer.writerows(body)
    return buf.getvalue().encode("utf-8-sig")


def _chart(result: dict[str, Any], width: float, height: float) -> Any | None:  # noqa: ANN401
    """A ReportLab drawing for the spec's chart type, or None for table-only reports."""
    from reportlab.graphics.charts.barcharts import VerticalBarChart
    from reportlab.graphics.charts.legends import Legend
    from reportlab.graphics.charts.linecharts import HorizontalLineChart
    from reportlab.graphics.charts.piecharts import Pie
    from reportlab.graphics.shapes import Drawing
    from reportlab.lib import colors

    spec = result["spec"]
    metric = spec["metric"]
    rows = [r for r in result["rows"] if r["values"].get(metric) is not None]
    if spec["chart"] == "table" or not rows:
        return None
    if spec["chart"] == "pie" and len(rows) > len(PIE_COLORS):
        # Eight slices at most: the smallest fold into "Other" (pie metrics are always sums).
        keep = len(PIE_COLORS) - 1
        rest = sum(float(r["values"][metric]) for r in rows[keep:])
        rows = [*rows[:keep], {"label": "Other", "values": {metric: rest}}]
    elif spec["chart"] != "pie":
        rows = rows[:12]
    scale = 100 if metric in result["rates"] else 1
    values = [float(r["values"][metric]) * scale for r in rows]
    short = 28 if spec["chart"] == "pie" else 20
    labels = [
        r["label"] if len(r["label"]) <= short else r["label"][: short - 3].rstrip() + "..."
        for r in rows
    ]
    drawing = Drawing(width, height)
    if spec["chart"] == "pie":
        pie = Pie()
        pie.x, pie.y, pie.width, pie.height = 20, 15, height - 30, height - 30
        pie.data = values
        pie.simpleLabels = 1
        pie.slices.strokeColor = colors.white
        for i in range(len(values)):
            pie.slices[i].fillColor = colors.HexColor(PIE_COLORS[i % len(PIE_COLORS)])
        legend = Legend()
        legend.x, legend.y = height + 10, height - 15
        legend.fontName, legend.fontSize = "Helvetica", 8
        legend.alignment = "right"
        legend.colorNamePairs = [
            (colors.HexColor(PIE_COLORS[i % len(PIE_COLORS)]), f"{labels[i]} ({values[i]:g})")
            for i in range(len(values))
        ]
        drawing.add(pie)
        drawing.add(legend)
        return drawing
    chart = VerticalBarChart() if spec["chart"] == "bar" else HorizontalLineChart()
    chart.x, chart.y, chart.width, chart.height = 40, 45, width - 60, height - 60
    chart.data = [values]
    chart.categoryAxis.categoryNames = labels
    chart.categoryAxis.labels.angle = 30 if len(rows) > 4 else 0
    chart.categoryAxis.labels.boxAnchor = "ne" if len(rows) > 4 else "n"
    chart.categoryAxis.labels.fontName = "Helvetica"
    chart.categoryAxis.labels.fontSize = 7
    chart.valueAxis.valueMin = 0
    chart.valueAxis.labels.fontName = "Helvetica"
    chart.valueAxis.labels.fontSize = 7
    if scale == 100:
        chart.valueAxis.labelTextFormat = "%d%%"
    if spec["chart"] == "bar":
        chart.bars[0].fillColor = colors.HexColor(SERIES)
        chart.bars[0].strokeColor = None
    else:
        chart.lines[0].strokeColor = colors.HexColor(SERIES)
        chart.lines[0].strokeWidth = 2
    drawing.add(chart)
    return drawing


def _styles() -> dict[str, Any]:
    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet

    base = getSampleStyleSheet()
    ink = colors.HexColor("#172232")
    return {
        "title": ParagraphStyle(
            "t",
            parent=base["Title"],
            fontName="Times-Bold",
            textColor=ink,
            alignment=0,
            fontSize=24,
            leading=28,
        ),
        "h2": ParagraphStyle(
            "h", parent=base["Heading2"], fontName="Helvetica-Bold", textColor=ink, fontSize=12
        ),
        "body": ParagraphStyle(
            "b",
            parent=base["BodyText"],
            fontName="Helvetica",
            textColor=ink,
            fontSize=10,
            leading=14,
        ),
        "muted": ParagraphStyle(
            "m",
            parent=base["BodyText"],
            fontName="Helvetica",
            fontSize=9,
            textColor=colors.HexColor("#46536a"),
        ),
    }


def _table(header: list[str], body: list[list[str]], widths: list[float] | None = None) -> Any:  # noqa: ANN401
    from reportlab.lib import colors
    from reportlab.platypus import Table, TableStyle

    tbl = Table([header, *body], colWidths=widths, repeatRows=1, hAlign="LEFT")
    tbl.setStyle(
        TableStyle(
            [
                ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 9),
                ("FONT", (0, 1), (-1, -1), "Helvetica", 9),
                ("FONT", (0, -1), (-1, -1), "Helvetica-Bold", 9),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(ACCENT)),
                ("ROWBACKGROUNDS", (0, 1), (-1, -2), [colors.white, colors.HexColor("#f4efe6")]),
                ("LINEABOVE", (0, -1), (-1, -1), 0.8, colors.HexColor(ACCENT)),
                ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return tbl


def _local(iso: str) -> str:
    dt = datetime.fromisoformat(iso).astimezone()
    return f"{dt:%B} {dt.day}, {dt:%Y} at {dt:%I:%M %p}".replace(" 0", " ")


def report_pdf(result: dict[str, Any]) -> bytes:
    """Formatted PDF: title, generated time, filters used, the chart, then the full table."""
    from xml.sax.saxutils import escape

    from reportlab.lib.pagesizes import LETTER
    from reportlab.lib.units import inch
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    from backend.services.reports import LABELS, table

    st = _styles()
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=LETTER,
        title=f"Rally Together report: {result['title']}",
        leftMargin=0.8 * inch,
        rightMargin=0.8 * inch,
        topMargin=0.8 * inch,
        bottomMargin=0.8 * inch,
    )
    spec = result["spec"]
    story: list[Any] = [
        Paragraph(escape(result["title"]), st["title"]),
        Paragraph(
            escape(f"{LABELS[spec['metric']]} by {result['group_label'].lower()}"), st["body"]
        ),
        Paragraph(escape(f"Generated {_local(result['generated_at'])}"), st["muted"]),
        Spacer(1, 10),
        Paragraph("Filters used", st["h2"]),
        *(Paragraph(escape(line), st["body"]) for line in result["filters_text"]),
        Spacer(1, 10),
    ]
    chart = _chart(result, doc.width, 3.2 * inch)
    if chart is not None:
        story += [Paragraph("Chart", st["h2"]), chart, Spacer(1, 10)]
    header, body = table(result)
    story += [Paragraph("Data", st["h2"]), _table(header, body)]
    if not result["rows"]:
        story.append(Paragraph("No records match these filters.", st["muted"]))
    doc.build(story)
    return buf.getvalue()


def service_letter_pdf(
    *,
    name: str,
    rows: list[tuple[str, float, float]],
    total: float,
    verified: float,
    date_from: date | None,
    date_to: date | None,
    ledger_ok: bool,
    entries_checked: int,
    generated_at: datetime,
) -> bytes:
    """A one-page letter summarizing a volunteer's hours by organization, for school or awards.

    It separates verified hours (kiosk check-in or organizer) from self-reported ones and states
    that the hours ledger's hash chain was checked, so a reader knows the totals weren't edited.
    """
    from xml.sax.saxutils import escape

    from reportlab.lib.pagesizes import LETTER
    from reportlab.lib.units import inch
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    st = _styles()
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=LETTER,
        title=f"Service letter: {name}",
        leftMargin=inch,
        rightMargin=inch,
        topMargin=inch,
        bottomMargin=inch,
    )

    def day(d: date) -> str:
        return f"{d:%B} {d.day}, {d:%Y}"

    span = (
        f"from {day(date_from)} to {day(date_to)}"
        if date_from and date_to
        else f"since {day(date_from)}"
        if date_from
        else f"through {day(date_to)}"
        if date_to
        else "to date"
    )
    body = [[org, f"{v:g}", f"{t - v:g}", f"{t:g}"] for org, t, v in rows] + [
        ["Total", f"{verified:g}", f"{total - verified:g}", f"{total:g}"]
    ]
    story: list[Any] = [
        Paragraph("Volunteer Service Record", st["title"]),
        Paragraph(escape(f"Generated {_local(generated_at.isoformat())}"), st["muted"]),
        Spacer(1, 18),
        Paragraph("To whom it may concern,", st["body"]),
        Spacer(1, 8),
        Paragraph(
            escape(
                f"This letter confirms that {name} has completed {total:g} hours of community "
                f"service {span}. Of these, {verified:g} hours were verified by the host "
                f"organization through on-site check-in or organizer confirmation."
            ),
            st["body"],
        ),
        Spacer(1, 14),
        _table(
            ["Organization", "Verified", "Self-reported", "Total"],
            body,
            [3.0 * inch, 1.1 * inch, 1.2 * inch, 1.0 * inch],
        ),
        Spacer(1, 14),
        Paragraph(
            escape(
                f"Record integrity: {entries_checked} ledger entries were checked and the hash "
                "chain is intact."
                if ledger_ok
                else "Record integrity: the hours ledger failed its integrity check. Please ask "
                "the volunteer for a fresh copy."
            ),
            st["muted"],
        ),
        Spacer(1, 48),
        Paragraph("______________________________", st["body"]),
        Paragraph("Organizer signature and date", st["muted"]),
    ]
    doc.build(story)
    return buf.getvalue()
