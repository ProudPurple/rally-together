"""iCalendar feed: any .ics URL or file (many signup tools offer a calendar export)."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from icalendar import Calendar

from backend.errors import AppError
from backend.scrapers.base import Connector, ConnectorError, RawSnapshot, ShiftRecord, stable_id
from backend.scrapers.polite import DEFAULT_FETCHER
from backend.scrapers.registry import register
from backend.services import validation as v


@register
class IcalConnector(Connector):
    """Reads VEVENTs with start and end times. All-day events are skipped (not shifts)."""

    source_type = "ical_feed"
    label = "Calendar feed (iCal)"
    fixture_name = "lakeside_calendar.ics"

    @classmethod
    def validate_config(cls, config: dict[str, Any]) -> dict[str, Any]:
        """Accept an https/webcal URL or an existing .ics file."""
        if config.get("path"):
            path = str(config["path"])
            if not Path(path).is_file() or not path.lower().endswith(".ics"):
                raise AppError(v.Rule.REQUIRED, "Choose an .ics file.", "path")
            return {"path": path, "org_name": config.get("org_name") or None}
        url = str(config.get("url") or "").strip()
        if url.lower().startswith("webcal://"):
            url = "https://" + url[len("webcal://") :]
        return {"url": v.https_url(url), "org_name": config.get("org_name") or None}

    def fetch(self) -> RawSnapshot:
        """Download the feed politely, or read the file."""
        now = datetime.now().astimezone()
        if self.config.get("path"):
            path = Path(self.config["path"])
            try:
                return RawSnapshot(path.read_bytes(), "text/calendar", now, str(path))
            except OSError as exc:
                raise ConnectorError(f"Could not read {path.name}: {exc}") from exc
        url = self.config["url"]
        return RawSnapshot(DEFAULT_FETCHER.get(url).content, "text/calendar", now, url)

    def normalize(self, snapshot: RawSnapshot) -> list[ShiftRecord]:
        """Turn timed VEVENTs into shifts."""
        try:
            cal = Calendar.from_ical(snapshot.content)
        except ValueError as exc:
            raise ConnectorError(f"Not a valid calendar file: {exc}") from exc
        org = self.config.get("org_name") or str(cal.get("X-WR-CALNAME") or "Calendar")
        records = []
        for ev in cal.walk("VEVENT"):
            start = ev.decoded("DTSTART", None)
            if start is None or (isinstance(start, date) and not isinstance(start, datetime)):
                continue
            end = ev.decoded("DTEND", None) or start + ev.decoded("DURATION", timedelta(hours=1))
            start = start if start.tzinfo else start.astimezone()
            end = end if end.tzinfo else end.astimezone()
            title = str(ev.get("SUMMARY") or "Untitled shift")
            cats = ev.get("CATEGORIES")
            tags = [str(c).lower() for c in cats.cats] if cats is not None else []
            records.append(
                ShiftRecord(
                    external_id=str(ev.get("UID") or stable_id(title, start.isoformat())),
                    title=title,
                    starts_at=start,
                    ends_at=end,
                    org_name=org,
                    location_text=str(ev.get("LOCATION")) if ev.get("LOCATION") else None,
                    description=str(ev.get("DESCRIPTION")) if ev.get("DESCRIPTION") else None,
                    source_url=str(ev.get("URL")) if ev.get("URL") else None,
                    tags=tags,
                )
            )
        return records
