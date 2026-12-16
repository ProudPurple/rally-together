"""Parse the human date and time text signup pages use ("Sat, Mar 7  9:00am - 12:00pm").

Kept dependency-free on purpose; dates without a year take the next occurrence on or after
the reference date (signup pages list upcoming shifts).
"""

from __future__ import annotations

import re
from datetime import date, datetime, time, timedelta

TIME_RE = r"\d{1,2}(?::\d{2})?\s*[ap]\.?\s*m\.?"
RANGE_RE = re.compile(rf"(?P<start>{TIME_RE})\s*(?:-|\u2013|\u2014|to)\s*(?P<end>{TIME_RE})", re.I)
ORDINAL_RE = re.compile(r"(\d{1,2})(st|nd|rd|th)\b", re.I)
DATE_FORMATS_WITH_YEAR = ("%m/%d/%Y", "%m/%d/%y", "%b %d %Y", "%B %d %Y", "%Y-%m-%d")
DATE_FORMATS_NO_YEAR = ("%m/%d", "%b %d", "%B %d")
WEEKDAY_RE = re.compile(r"\b(mon|tue|tues|wed|thu|thur|thurs|fri|sat|sun)[a-z]*\.?,?\s*", re.I)


def parse_time(text: str) -> time:
    """Parse "9am", "9:30 PM", "12:00p.m." into a time."""
    t = re.sub(r"[\s.]", "", text.lower())
    m = re.fullmatch(r"(\d{1,2})(?::(\d{2}))?([ap])m", t)
    if not m:
        raise ValueError(f"Not a time: {text!r}")
    hour, minute = int(m.group(1)) % 12, int(m.group(2) or 0)
    if m.group(3) == "p":
        hour += 12
    return time(hour, minute)


def parse_date(text: str, reference: date) -> date:
    """Parse a date with or without a year (and with an optional weekday prefix)."""
    cleaned = ORDINAL_RE.sub(r"\1", WEEKDAY_RE.sub("", re.sub(r"[()]", " ", text)))
    cleaned = cleaned.replace(",", " ")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    for fmt in DATE_FORMATS_WITH_YEAR:
        try:
            return datetime.strptime(cleaned, fmt).date()
        except ValueError:
            pass
    for fmt in DATE_FORMATS_NO_YEAR:
        try:
            parsed = datetime.strptime(f"{cleaned} {reference.year}", f"{fmt} %Y").date()
        except ValueError:
            continue
        if parsed < reference - timedelta(days=1):
            parsed = parsed.replace(year=reference.year + 1)
        return parsed
    raise ValueError(f"Not a date: {text!r}")


def parse_range(date_text: str, time_text: str, reference: date) -> tuple[datetime, datetime]:
    """Combine a date and a "start - end" time range into local aware datetimes.

    An end time earlier than the start is taken to be after midnight.
    """
    day = parse_date(date_text, reference)
    m = RANGE_RE.search(time_text)
    if not m:
        raise ValueError(f"Not a time range: {time_text!r}")
    start = datetime.combine(day, parse_time(m.group("start"))).astimezone()
    end = datetime.combine(day, parse_time(m.group("end"))).astimezone()
    if end <= start:
        end += timedelta(days=1)
    return start, end


def split_date_and_range(text: str) -> tuple[str, str]:
    """Split "Sat, Mar 7, 9:00am - 12:00pm" into its date part and its time-range part."""
    m = RANGE_RE.search(text)
    if not m:
        raise ValueError(f"No time range in {text!r}")
    return text[: m.start()].strip(" ,-|"), m.group(0)
