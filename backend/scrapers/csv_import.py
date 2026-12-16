"""CSV import: a spreadsheet export mapped column-by-column to shift fields.

The user picks a file and maps its columns once; the mapping is saved in the source config
so later syncs (re-reading the same file) need no questions.
"""

from __future__ import annotations

import csv
import io
from datetime import datetime
from pathlib import Path
from typing import Any

from backend.errors import AppError
from backend.scrapers import timeparse
from backend.scrapers.base import Connector, ConnectorError, RawSnapshot, ShiftRecord, stable_id
from backend.scrapers.registry import register
from backend.services.validation import Rule

FIELDS = (
    "title",
    "date",
    "start_time",
    "end_time",
    "time_range",
    "starts_at",
    "ends_at",
    "org_name",
    "location_text",
    "description",
    "category",
    "capacity",
    "filled",
    "min_age",
    "external_id",
)
# Header words that suggest each field, for the auto-suggested mapping.
HINTS: dict[str, tuple[str, ...]] = {
    "title": ("title", "role", "task", "activity", "item", "shift name", "opportunity"),
    "date": ("date", "day"),
    "start_time": ("start", "begin", "from"),
    "end_time": ("end", "finish", "until"),
    "time_range": ("time", "hours", "slot"),
    "org_name": ("organization", "org", "nonprofit", "group"),
    "location_text": ("location", "where", "address", "place"),
    "description": ("description", "details", "notes"),
    "category": ("category", "type"),
    "capacity": ("capacity", "needed", "spots", "slots", "max"),
    "filled": ("filled", "signed up", "taken", "registered"),
    "min_age": ("min age", "minimum age", "age"),
    "external_id": ("id",),
}


def _decode(content: bytes) -> str:
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return content.decode(enc)
        except UnicodeDecodeError:
            continue
    raise ConnectorError("The CSV file is not UTF-8 or Windows text.")


def suggest_mapping(headers: list[str]) -> dict[str, str]:
    """Guess which column holds each field from the header names."""
    mapping: dict[str, str] = {}
    used: set[str] = set()
    for field_name in FIELDS:
        for header in headers:
            h = header.strip().lower()
            if header in used:
                continue
            if any(h == hint or hint in h for hint in HINTS.get(field_name, ())):
                mapping[field_name] = header
                used.add(header)
                break
    if "start_time" in mapping and "end_time" in mapping:
        mapping.pop("time_range", None)
    return mapping


def preview(path: str, rows: int = 5) -> dict[str, Any]:
    """Return headers, a few rows and a suggested mapping for the column-mapping step."""
    p = Path(path)
    if not p.is_file() or p.suffix.lower() != ".csv":
        raise AppError(Rule.REQUIRED, "Choose a .csv file.", "path")
    reader = csv.DictReader(io.StringIO(_decode(p.read_bytes())))
    headers = list(reader.fieldnames or [])
    sample = [row for _, row in zip(range(rows), reader, strict=False)]
    return {"headers": headers, "rows": sample, "suggested": suggest_mapping(headers)}


def _int(value: str | None) -> int | None:
    value = (value or "").strip()
    return int(float(value)) if value else None


@register
class CsvConnector(Connector):
    """Reads a CSV export using the saved column mapping."""

    source_type = "csv"
    label = "Spreadsheet (CSV)"
    fixture_name = "riverbend_shifts.csv"

    @classmethod
    def validate_config(cls, config: dict[str, Any]) -> dict[str, Any]:
        """Require a CSV file and a mapping that covers a title and both times."""
        path = str(config.get("path") or "")
        if not Path(path).is_file() or not path.lower().endswith(".csv"):
            raise AppError(Rule.REQUIRED, "Choose a .csv file.", "path")
        mapping = config.get("mapping") or {}
        has_times = ("starts_at" in mapping and "ends_at" in mapping) or (
            "date" in mapping
            and (("start_time" in mapping and "end_time" in mapping) or "time_range" in mapping)
        )
        if "title" not in mapping or not has_times:
            raise AppError(
                Rule.CSV_COLUMN_UNMAPPED,
                "Map a column for the title, the date, and the start and end times.",
                "mapping",
            )
        if "org_name" not in mapping and not str(config.get("org_name") or "").strip():
            raise AppError(Rule.REQUIRED, "Enter the organization name.", "org_name")
        return {"path": path, "mapping": mapping, "org_name": config.get("org_name") or None}

    def fetch(self) -> RawSnapshot:
        """Read the file as it is now."""
        path = Path(self.config["path"])
        try:
            content = path.read_bytes()
        except OSError as exc:
            raise ConnectorError(f"Could not read {path.name}: {exc}") from exc
        return RawSnapshot(content, "text/csv", datetime.now().astimezone(), str(path))

    def normalize(self, snapshot: RawSnapshot) -> list[ShiftRecord]:
        """Map each row to a shift; rows that can't be parsed are reported, not skipped silently."""
        mapping: dict[str, str] = self.config.get("mapping") or {
            "title": "Role",
            "date": "Date",
            "start_time": "Start",
            "end_time": "End",
            "location_text": "Location",
            "capacity": "Volunteers Needed",
            "filled": "Signed Up",
        }
        default_org = self.config.get("org_name") or "Riverbend Animal Rescue"
        reader = csv.DictReader(io.StringIO(_decode(snapshot.content)))
        missing = [col for col in mapping.values() if col not in (reader.fieldnames or [])]
        if missing:
            raise ConnectorError(f"Columns not found in the file: {missing}", needs_repair=True)
        reference = snapshot.fetched_at.date()
        records = []
        for line, row in enumerate(reader, start=2):

            def col(name: str, row: dict[str, str] = row) -> str | None:
                return (row.get(mapping[name]) or "").strip() or None if name in mapping else None

            title = col("title")
            if not title:
                continue
            try:
                if col("starts_at") and col("ends_at"):
                    start = _parse_dt(col("starts_at") or "", reference)
                    end = _parse_dt(col("ends_at") or "", reference)
                else:
                    times = col("time_range") or f"{col('start_time')} - {col('end_time')}"
                    start, end = timeparse.parse_range(col("date") or "", times, reference)
                records.append(
                    ShiftRecord(
                        external_id=col("external_id") or stable_id(title, start.isoformat()),
                        title=title,
                        starts_at=start,
                        ends_at=end,
                        org_name=col("org_name") or default_org,
                        location_text=col("location_text"),
                        description=col("description"),
                        category=col("category"),
                        capacity=_int(col("capacity")),
                        filled=_int(col("filled")),
                        min_age=_int(col("min_age")),
                    )
                )
            except ValueError as exc:
                raise ConnectorError(f"Row {line}: {exc}") from exc
        return records


def _parse_dt(text: str, reference: Any) -> datetime:  # noqa: ANN401
    try:
        dt = datetime.fromisoformat(text)
        return dt if dt.tzinfo else dt.astimezone()
    except ValueError:
        date_part, time_part = text.rsplit(" ", 1) if " " in text else (text, "")
        day = timeparse.parse_date(date_part, reference)
        return datetime.combine(day, timeparse.parse_time(time_part)).astimezone()
