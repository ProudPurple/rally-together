"""Customizable reports (BUILD_PLAN.md section 7).

A report spec is plain JSON, so it can be saved as a preset and rerun later:

    {"type": "hours_summary", "filters": {"date_from": "2026-09-01", "date_to": null,
     "org_ids": [], "categories": [], "people": []}, "scope": "me",
     "group_by": "organization", "metric": "total_hours", "chart": "bar"}

Each report type is a small strategy object (`ReportType`) that knows its allowed group-bys
and metrics, collects the raw records that pass the filters, and turns one group of records
into metric values. `run()` validates the spec, groups, and returns rows ready for a table,
a chart, a CSV or a PDF.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.db.models import HoursEntry, Organization, ReportPreset, Shift, Signup, Source
from backend.db.repositories import UserRepo
from backend.services import profile
from backend.services import validation as v
from backend.services.hours import effective_entries
from backend.services.organizer import reliability

CHARTS = ("bar", "line", "pie", "table")
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
ACTIVE = ("planned", "confirmed", "attended", "no_show")

# English labels for files (CSV and PDF); the screen translates the same keys through i18n.
LABELS: dict[str, str] = {
    "month": "Month",
    "organization": "Organization",
    "category": "Category",
    "person": "Person",
    "event": "Event",
    "shift": "Shift",
    "weekday": "Weekday",
    "time_of_day": "Time of day",
    "source": "Source",
    "total_hours": "Total hours",
    "verified_hours": "Verified hours",
    "entries": "Entries",
    "signups": "Signups",
    "attended": "Attended",
    "no_shows": "No-shows",
    "attendance_rate": "Attendance rate",
    "no_show_rate": "No-show rate",
    "capacity": "Capacity",
    "filled": "Filled",
    "fill_rate": "Fill rate",
    "reliability": "Reliability score",
    "openings_found": "Openings found",
    "signed_up": "Signed up",
}
RATE_METRICS = {"attendance_rate", "no_show_rate", "fill_rate", "reliability"}


@dataclass(frozen=True)
class Filters:
    """Parsed, validated filters shared by every report type."""

    date_from: date | None = None
    date_to: date | None = None
    org_ids: frozenset[int] = frozenset()
    categories: frozenset[str] = frozenset()
    people: frozenset[int] = frozenset()

    def day_ok(self, day: date) -> bool:
        """True when ``day`` is inside the date range (open ends allowed)."""
        return (not self.date_from or day >= self.date_from) and (
            not self.date_to or day <= self.date_to
        )

    def shift_ok(self, shift: Shift) -> bool:
        """Date, organization and category filters for a shift."""
        opp = shift.opportunity
        return (
            self.day_ok(shift.starts_at.astimezone().date())
            and (not self.org_ids or opp.org_id in self.org_ids)
            and (not self.categories or (opp.category or "Other") in self.categories)
        )


def _rate(part: int, whole: int) -> float | None:
    return round(part / whole, 2) if whole else None


def _event_label(shift: Shift) -> str:
    opp = shift.opportunity
    return opp.title if opp.event_id is None else _event_title(shift)


def _event_title(shift: Shift) -> str:
    from backend.db.models import EventOrg

    session = Session.object_session(shift)
    event = session.get(EventOrg, shift.opportunity.event_id) if session else None
    return event.title if event else shift.opportunity.title


def _time_of_day(shift: Shift) -> tuple[str, str]:
    hour = shift.starts_at.astimezone().hour
    if hour < 12:
        return "1", "Morning"
    if hour < 17:
        return "2", "Afternoon"
    return "3", "Evening"


# A grouper maps one record to (sort key, display label).
Grouper = Callable[[Any], tuple[str, str]]


@dataclass(frozen=True)
class ReportType:
    """Strategy for one report type: what it groups by, what it measures, where data comes from."""

    key: str
    title: str
    modes: tuple[str, ...]
    groupers: dict[str, Grouper]
    metrics: tuple[str, ...]
    collect: Callable[[Session, Filters, int | None, datetime], list[Any]]
    measure: Callable[[list[Any], datetime], dict[str, float | int | None]]
    scoped: bool = False  # True when "me" vs "all" matters
    default_group: str = ""
    default_metric: str = ""


# ----- Hours summary -----


def _collect_hours(
    session: Session, f: Filters, user_id: int | None, _now: datetime
) -> list[HoursEntry]:
    query = select(HoursEntry).order_by(HoursEntry.id)
    if user_id is not None:
        query = query.where(HoursEntry.user_id == user_id)
    rows = effective_entries(list(session.scalars(query)))
    out = []
    for e in rows:
        if e.hours <= 0 or not f.day_ok(e.date):
            continue
        if f.org_ids and e.org_id not in f.org_ids:
            continue
        if f.people and e.user_id not in f.people:
            continue
        if f.categories and _entry_category(session, e) not in f.categories:
            continue
        out.append(e)
    return out


def _entry_category(session: Session, e: HoursEntry) -> str:
    if e.shift_id is None:
        return "Other"
    shift = session.get(Shift, e.shift_id)
    return (shift.opportunity.category if shift else None) or "Other"


def _entry_person(e: HoursEntry) -> tuple[str, str]:
    from backend.db.models import User

    session = Session.object_session(e)
    user = session.get(User, e.user_id) if session else None
    name = user.display_name if user else f"Person {e.user_id}"
    return name.lower(), name


def _measure_hours(rows: list[HoursEntry], _now: datetime) -> dict[str, float | int | None]:
    return {
        "total_hours": round(sum(e.hours for e in rows), 2),
        "verified_hours": round(sum(e.hours for e in rows if e.verification_method != "self"), 2),
        "entries": len(rows),
    }


def _month(e: HoursEntry) -> tuple[str, str]:
    return e.date.strftime("%Y-%m"), e.date.strftime("%b %Y")


def _entry_org(e: HoursEntry) -> tuple[str, str]:
    name = e.org.name if e.org else "No organization"
    return name.lower(), name


def _entry_cat(e: HoursEntry) -> tuple[str, str]:
    session = Session.object_session(e)
    name = _entry_category(session, e) if session else "Other"
    return name.lower(), name


# ----- Signup-based reports (participation, reliability, sources) -----


def _collect_signups(
    session: Session, f: Filters, user_id: int | None, _now: datetime
) -> list[Signup]:
    query = select(Signup).where(Signup.status.in_(ACTIVE)).order_by(Signup.id)
    if user_id is not None:
        query = query.where(Signup.user_id == user_id)
    return [
        su
        for su in session.scalars(query)
        if f.shift_ok(su.shift) and (not f.people or su.user_id in f.people)
    ]


def _measure_participation(rows: list[Signup], now: datetime) -> dict[str, float | int | None]:
    past = [su for su in rows if su.shift.ends_at < now]
    attended = sum(1 for su in past if su.status == "attended")
    no_shows = sum(1 for su in past if su.status == "no_show")
    return {
        "signups": len(rows),
        "attended": attended,
        "no_shows": no_shows,
        "attendance_rate": _rate(attended, attended + no_shows),
        "no_show_rate": _rate(no_shows, attended + no_shows),
    }


def _collect_all_signups(
    session: Session, f: Filters, user_id: int | None, _now: datetime
) -> list[Signup]:
    """Reliability counts late cancellations too, so it includes cancelled signups."""
    query = select(Signup).order_by(Signup.id)
    if user_id is not None:
        query = query.where(Signup.user_id == user_id)
    return [
        su
        for su in session.scalars(query)
        if f.shift_ok(su.shift) and (not f.people or su.user_id in f.people)
    ]


def _measure_reliability(rows: list[Signup], now: datetime) -> dict[str, float | int | None]:
    r = reliability(rows, now)
    return {
        "signups": sum(1 for su in rows if su.status != "cancelled"),
        "attended": r["attended"],
        "reliability": r["score"],
    }


def _signup_person(su: Signup) -> tuple[str, str]:
    return su.user.display_name.lower(), su.user.display_name


def _signup_event(su: Signup) -> tuple[str, str]:
    label = _event_label(su.shift)
    return label.lower(), label


def _signup_shift(su: Signup) -> tuple[str, str]:
    start = su.shift.starts_at.astimezone()
    label = f"{su.shift.opportunity.title}, {start:%b} {start.day} {start:%H:%M}"
    return start.isoformat(), label


# ----- Fill rate -----


def _collect_shifts(
    session: Session, f: Filters, _user_id: int | None, _now: datetime
) -> list[Shift]:
    query = (
        select(Shift)
        .where(Shift.removed_at.is_(None), Shift.merged_into_id.is_(None))
        .order_by(Shift.starts_at)
    )
    return [s for s in session.scalars(query) if s.capacity and f.shift_ok(s)]


def _measure_fill(rows: list[Shift], _now: datetime) -> dict[str, float | int | None]:
    capacity = sum(s.capacity or 0 for s in rows)
    filled = sum(min(s.filled or 0, s.capacity or 0) for s in rows)
    return {"capacity": capacity, "filled": filled, "fill_rate": _rate(filled, capacity)}


def _shift_event(s: Shift) -> tuple[str, str]:
    label = _event_label(s)
    return label.lower(), label


def _weekday(s: Shift) -> tuple[str, str]:
    day = s.starts_at.astimezone().weekday()
    return str(day), WEEKDAYS[day]


# ----- Opportunity sources -----


@dataclass
class _SourceRow:
    """One imported shift and whether the volunteer signed up for it."""

    shift: Shift
    signed_up: bool


def _collect_sources(
    session: Session, f: Filters, user_id: int | None, _now: datetime
) -> list[_SourceRow]:
    mine: set[int] = set()
    query = select(Signup.shift_id).where(Signup.status.in_(ACTIVE))
    if user_id is not None:
        query = query.where(Signup.user_id == user_id)
    mine = set(session.scalars(query))
    shifts = session.scalars(
        select(Shift).where(Shift.source_id.is_not(None), Shift.merged_into_id.is_(None))
    )
    return [_SourceRow(s, s.id in mine) for s in shifts if f.shift_ok(s)]


def _measure_sources(rows: list[_SourceRow], _now: datetime) -> dict[str, float | int | None]:
    return {"openings_found": len(rows), "signed_up": sum(1 for r in rows if r.signed_up)}


def _source_label(r: _SourceRow) -> tuple[str, str]:
    src: Source | None = r.shift.source
    label = src.label if src else "Unknown source"
    return label.lower(), label


def _source_category(r: _SourceRow) -> tuple[str, str]:
    name = r.shift.opportunity.category or "Other"
    return name.lower(), name


def _opp_category(su: Signup) -> tuple[str, str]:
    name = su.shift.opportunity.category or "Other"
    return name.lower(), name


TYPES: dict[str, ReportType] = {
    t.key: t
    for t in (
        ReportType(
            key="hours_summary",
            title="Hours summary",
            modes=("volunteer", "organizer"),
            groupers={
                "month": _month,
                "organization": _entry_org,
                "category": _entry_cat,
                "person": _entry_person,
            },
            metrics=("total_hours", "verified_hours", "entries"),
            collect=_collect_hours,
            measure=_measure_hours,
            scoped=True,
            default_group="month",
            default_metric="total_hours",
        ),
        ReportType(
            key="participation",
            title="Participation",
            modes=("organizer",),
            groupers={"event": _signup_event, "shift": _signup_shift, "person": _signup_person},
            metrics=("signups", "attended", "no_shows", "attendance_rate", "no_show_rate"),
            collect=_collect_signups,
            measure=_measure_participation,
            default_group="event",
            default_metric="attendance_rate",
        ),
        ReportType(
            key="fill_rate",
            title="Fill rate",
            modes=("organizer",),
            groupers={"event": _shift_event, "weekday": _weekday, "time_of_day": _time_of_day},
            metrics=("capacity", "filled", "fill_rate"),
            collect=_collect_shifts,
            measure=_measure_fill,
            default_group="event",
            default_metric="fill_rate",
        ),
        ReportType(
            key="reliability",
            title="Volunteer reliability",
            modes=("organizer",),
            groupers={"person": _signup_person},
            metrics=("signups", "attended", "reliability"),
            collect=_collect_all_signups,
            measure=_measure_reliability,
            default_group="person",
            default_metric="reliability",
        ),
        ReportType(
            key="sources",
            title="Opportunity sources",
            modes=("volunteer",),
            groupers={"source": _source_label, "category": _source_category},
            metrics=("openings_found", "signed_up"),
            collect=_collect_sources,
            measure=_measure_sources,
            scoped=True,
            default_group="source",
            default_metric="openings_found",
        ),
    )
}


def catalog() -> list[dict[str, Any]]:
    """Report types with their group-by options and metrics, for the builder UI."""
    return [
        {
            "type": t.key,
            "title": t.title,
            "modes": list(t.modes),
            "group_by": list(t.groupers),
            "metrics": list(t.metrics),
            "scoped": t.scoped,
            "default_group": t.default_group,
            "default_metric": t.default_metric,
        }
        for t in TYPES.values()
    ]


def _ids(value: Any, field_name: str) -> frozenset[int]:  # noqa: ANN401
    if not value:
        return frozenset()
    if not isinstance(value, list):
        v.fail(v.Rule.NUMBER_FORMAT, "Choose from the list.", field_name)
    try:
        return frozenset(int(x) for x in value)
    except (TypeError, ValueError):
        v.fail(v.Rule.NUMBER_FORMAT, "Choose from the list.", field_name)
    raise AssertionError


def normalize(spec: dict[str, Any]) -> dict[str, Any]:
    """Validate a spec and fill defaults. Returns the canonical spec that presets store."""
    kind = TYPES.get(str(spec.get("type") or ""))
    if kind is None:
        v.fail(v.Rule.INVALID_CHOICE, "Choose a report type.", "type")
        raise AssertionError
    group = spec.get("group_by") or kind.default_group
    if group not in kind.groupers:
        v.fail(v.Rule.INVALID_CHOICE, f"{kind.title} can't be grouped that way.", "group_by")
    metric = spec.get("metric") or kind.default_metric
    if metric not in kind.metrics:
        v.fail(v.Rule.INVALID_CHOICE, f"{kind.title} doesn't measure that.", "metric")
    chart = spec.get("chart") or "bar"
    if chart not in CHARTS:
        v.fail(v.Rule.INVALID_CHOICE, "Choose bar, line, pie or table.", "chart")
    if chart == "pie" and metric in RATE_METRICS:
        v.fail(v.Rule.INVALID_CHOICE, "A pie chart needs a count or total, not a rate.", "chart")
    raw = spec.get("filters") or {}
    start = (
        v.parse_date(raw["date_from"], "date_from", "Start date") if raw.get("date_from") else None
    )
    end = v.parse_date(raw["date_to"], "date_to", "End date") if raw.get("date_to") else None
    v.date_range(start, end)
    scope = spec.get("scope") or "me"
    if scope not in ("me", "all"):
        v.fail(v.Rule.INVALID_CHOICE, "Choose me or everyone.", "scope")
    categories = raw.get("categories") or []
    return {
        "type": kind.key,
        "group_by": group,
        "metric": metric,
        "chart": chart,
        "scope": scope if kind.scoped else "all",
        "filters": {
            "date_from": start.isoformat() if start else None,
            "date_to": end.isoformat() if end else None,
            "org_ids": sorted(_ids(raw.get("org_ids"), "org_ids")),
            "categories": sorted(str(c) for c in categories),
            "people": sorted(_ids(raw.get("people"), "people")),
        },
    }


def _filters(spec: dict[str, Any]) -> Filters:
    raw = spec["filters"]
    return Filters(
        date_from=date.fromisoformat(raw["date_from"]) if raw["date_from"] else None,
        date_to=date.fromisoformat(raw["date_to"]) if raw["date_to"] else None,
        org_ids=frozenset(raw["org_ids"]),
        categories=frozenset(raw["categories"]),
        people=frozenset(raw["people"]),
    )


def describe_filters(session: Session, spec: dict[str, Any]) -> list[str]:
    """Plain-English lines for the filters used, printed on PDFs and shown under charts."""
    raw = spec["filters"]
    lines: list[str] = []
    if raw["date_from"] or raw["date_to"]:
        lines.append(f"Dates: {raw['date_from'] or 'any'} to {raw['date_to'] or 'any'}")
    else:
        lines.append("Dates: all")
    if raw["org_ids"]:
        names = [o.name for o in session.scalars(select(Organization)) if o.id in raw["org_ids"]]
        lines.append("Organizations: " + ", ".join(sorted(names)))
    if raw["categories"]:
        lines.append("Categories: " + ", ".join(raw["categories"]))
    if raw["people"]:
        people = [u.display_name for u in UserRepo(session).roster() if u.id in raw["people"]]
        lines.append("People: " + ", ".join(sorted(people)))
    if TYPES[spec["type"]].scoped:
        lines.append("Scope: " + ("my records" if spec["scope"] == "me" else "everyone"))
    return lines


def _group(rows: Iterable[Any], grouper: Grouper) -> list[tuple[str, str, list[Any]]]:
    buckets: dict[str, tuple[str, list[Any]]] = {}
    for row in rows:
        key, label = grouper(row)
        buckets.setdefault(key, (label, []))[1].append(row)
    return [(k, label, items) for k, (label, items) in sorted(buckets.items())]


def run(session: Session, spec: dict[str, Any], now: datetime | None = None) -> dict[str, Any]:
    """Run a report spec and return its table rows, totals and a description of the filters."""
    now = now or datetime.now(UTC)
    clean = normalize(spec)
    kind = TYPES[clean["type"]]
    user_id: int | None = None
    if kind.scoped and clean["scope"] == "me":
        user_id = profile.require_profile(session).id
    records = kind.collect(session, _filters(clean), user_id, now)
    groups = _group(records, kind.groupers[clean["group_by"]])
    rows: list[dict[str, Any]] = [
        {"key": key, "label": label, "values": kind.measure(items, now)}
        for key, label, items in groups
    ]
    # Bar and pie charts read best biggest first; months, weekdays and times keep their order.
    if clean["group_by"] not in ("month", "weekday", "time_of_day", "shift"):
        rows.sort(key=lambda r: -(r["values"].get(clean["metric"]) or 0))
    return {
        "spec": clean,
        "title": kind.title,
        "group_label": LABELS[clean["group_by"]],
        "metrics": list(kind.metrics),
        "rates": [m for m in kind.metrics if m in RATE_METRICS],
        "rows": rows,
        "totals": kind.measure(records, now),
        "filters_text": describe_filters(session, clean),
        "generated_at": now.isoformat(),
    }


# ----- Presets -----


def _preset_dict(p: ReportPreset) -> dict[str, Any]:
    return {"id": p.id, "name": p.name, "spec": p.spec}


def list_presets(session: Session) -> list[dict[str, Any]]:
    """Saved presets, alphabetical."""
    rows = session.scalars(select(ReportPreset).order_by(ReportPreset.name)).all()
    return [_preset_dict(p) for p in rows]


def save_preset(
    session: Session, name: str, spec: dict[str, Any], preset_id: int | None = None
) -> dict[str, Any]:
    """Store the whole (validated) spec under a name. Saving an existing name replaces it."""
    clean_name = v.required_text({"name": name}, "name", "Preset name", 120)
    clean = normalize(spec)
    preset: ReportPreset | None = None
    if preset_id:
        preset = session.get(ReportPreset, int(preset_id))
    if preset is None:
        preset = session.scalars(
            select(ReportPreset).where(ReportPreset.name == clean_name)
        ).first()
    if preset is None:
        me = UserRepo(session).local_profile()
        preset = ReportPreset(owner_id=me.id if me else None, name=clean_name, spec=clean)
        session.add(preset)
    else:
        preset.name = clean_name
        preset.spec = clean
    session.flush()
    return _preset_dict(preset)


def delete_preset(session: Session, preset_id: int) -> None:
    """Remove a preset (it is only a saved spec, so no data is lost)."""
    preset = session.get(ReportPreset, int(preset_id))
    if preset is not None:
        session.delete(preset)


def default_presets() -> list[tuple[str, dict[str, Any]]]:
    """Starter presets seeded with demo data, matching the two journeys."""
    return [
        (
            "Fall hours by organization",
            {
                "type": "hours_summary",
                "group_by": "organization",
                "metric": "total_hours",
                "chart": "bar",
                "scope": "me",
                "filters": {"date_from": "2026-08-01", "date_to": "2026-12-31"},
            },
        ),
        (
            "No-show rate by event",
            {
                "type": "participation",
                "group_by": "event",
                "metric": "no_show_rate",
                "chart": "bar",
                "filters": {},
            },
        ),
    ]


def format_value(metric: str, value: float | None) -> str:
    """Display text for a metric value (rates as percentages, a dash for no data)."""
    if value is None:
        return "-"
    if metric in RATE_METRICS:
        return f"{round(value * 100)}%"
    return f"{value:g}"


def table(result: dict[str, Any]) -> tuple[list[str], list[list[str]]]:
    """Header and body cells for CSV and PDF exports."""
    metrics: list[str] = result["metrics"]
    header = [result["group_label"], *(LABELS[m] for m in metrics)]
    body = [
        [r["label"], *(format_value(m, r["values"].get(m)) for m in metrics)]
        for r in result["rows"]
    ]
    body.append(["Total", *(format_value(m, result["totals"].get(m)) for m in metrics)])
    return header, body


def service_letter(session: Session, filters: dict[str, Any], now: datetime | None = None) -> bytes:
    """Build the service letter PDF for the local profile's hours in a date range."""
    from backend.services import exports, ledger

    now = now or datetime.now(UTC)
    start = (
        v.parse_date(filters["date_from"], "date_from", "Start date")
        if filters.get("date_from")
        else None
    )
    end = (
        v.parse_date(filters["date_to"], "date_to", "End date") if filters.get("date_to") else None
    )
    v.date_range(start, end)
    me = profile.require_profile(session)
    entries = _collect_hours(session, Filters(date_from=start, date_to=end), me.id, now)
    by_org: dict[str, list[HoursEntry]] = {}
    for e in entries:
        by_org.setdefault(e.org.name if e.org else "No organization", []).append(e)
    rows = sorted(
        (
            (
                org,
                round(sum(e.hours for e in items), 2),
                round(sum(e.hours for e in items if e.verification_method != "self"), 2),
            )
            for org, items in by_org.items()
        ),
        key=lambda r: -r[1],
    )
    check = ledger.verify(session)
    return exports.service_letter_pdf(
        name=me.display_name,
        rows=rows,
        total=round(sum(r[1] for r in rows), 2),
        verified=round(sum(r[2] for r in rows), 2),
        date_from=start,
        date_to=end,
        ledger_ok=check.ok,
        entries_checked=check.checked,
        generated_at=now,
    )
