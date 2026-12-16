"""Input validation: format checks and meaning checks (BUILD_PLAN section 6).

Every rule has a stable code. The UI mirrors the format checks in
``frontend/src/lib/validation.ts`` with the same messages (``errors.<CODE>`` in en.json),
and the backend runs both levels again because the UI can never be trusted alone.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from datetime import date, datetime, timedelta
from enum import StrEnum
from typing import Any
from urllib.parse import urlparse

from backend.errors import AppError


class Rule(StrEnum):
    """Validation rule codes, shared with the frontend."""

    REQUIRED = "REQUIRED"
    TOO_LONG = "TOO_LONG"
    EMAIL_FORMAT = "EMAIL_FORMAT"
    URL_FORMAT = "URL_FORMAT"
    URL_SCHEME = "URL_SCHEME"
    DATE_FORMAT = "DATE_FORMAT"
    NUMBER_FORMAT = "NUMBER_FORMAT"
    HOURS_RANGE = "HOURS_RANGE"
    CAPACITY_RANGE = "CAPACITY_RANGE"
    YEAR_RANGE = "YEAR_RANGE"
    GOAL_RANGE = "GOAL_RANGE"
    SHIFT_END_BEFORE_START = "SHIFT_END_BEFORE_START"
    SHIFT_TOO_LONG = "SHIFT_TOO_LONG"
    HOURS_IN_FUTURE = "HOURS_IN_FUTURE"
    HOURS_EXCEED_SHIFT = "HOURS_EXCEED_SHIFT"
    SHIFT_CONFLICT = "SHIFT_CONFLICT"
    UNDER_MIN_AGE = "UNDER_MIN_AGE"
    CAPACITY_BELOW_SIGNUPS = "CAPACITY_BELOW_SIGNUPS"
    SOURCE_URL_MISMATCH = "SOURCE_URL_MISMATCH"
    GOAL_DATE_PAST = "GOAL_DATE_PAST"
    GOAL_BELOW_EARNED = "GOAL_BELOW_EARNED"
    RANGE_START_AFTER_END = "RANGE_START_AFTER_END"
    CSV_COLUMN_UNMAPPED = "CSV_COLUMN_UNMAPPED"
    ALREADY_SIGNED_UP = "ALREADY_SIGNED_UP"
    SHIFT_UNAVAILABLE = "SHIFT_UNAVAILABLE"
    AGE_RANGE = "AGE_RANGE"
    INVALID_CHOICE = "INVALID_CHOICE"
    PASSWORD_LENGTH = "PASSWORD_LENGTH"
    BACKUP_PASSWORD = "BACKUP_PASSWORD"
    BACKUP_INVALID = "BACKUP_INVALID"


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# Hosts each URL-based connector accepts (meaning check: URL matches connector type).
CONNECTOR_HOSTS: dict[str, tuple[str, ...]] = {
    "signupgenius_web": ("signupgenius.com",),
    "googleforms": ("docs.google.com", "forms.gle"),
    "signupcom": ("signup.com",),
}


def fail(rule: Rule, message: str, field: str | None = None, **details: Any) -> None:  # noqa: ANN401
    """Raise a validation error for ``rule``."""
    raise AppError(rule, message, field, details or None)


# ---------- format checks ----------


def required_text(data: Mapping[str, Any], field: str, label: str, max_len: int) -> str:
    """Return a trimmed, non-empty string no longer than ``max_len``."""
    value = str(data.get(field) or "").strip()
    if not value:
        fail(Rule.REQUIRED, f"{label} is required.", field)
    return text_len(value, field, label, max_len)


def optional_text(data: Mapping[str, Any], field: str, label: str, max_len: int) -> str | None:
    """Return a trimmed string or ``None``, enforcing the length limit."""
    value = str(data.get(field) or "").strip()
    return text_len(value, field, label, max_len) if value else None


def text_len(value: str, field: str, label: str, max_len: int) -> str:
    """Enforce a maximum length."""
    if len(value) > max_len:
        fail(Rule.TOO_LONG, f"{label} must be {max_len} characters or fewer.", field)
    return value


def email(value: str | None, field: str = "email") -> str | None:
    """Accept an empty value or a plausible email address."""
    if not value:
        return None
    if not EMAIL_RE.match(value):
        fail(Rule.EMAIL_FORMAT, "Enter an email address like name@example.org.", field)
    return value


def https_url(value: str | None, field: str = "url") -> str:
    """Require a well-formed https URL."""
    parsed = urlparse((value or "").strip())
    if not parsed.scheme or not parsed.netloc:
        fail(Rule.URL_FORMAT, "Enter a full web address starting with https://.", field)
    if parsed.scheme != "https":
        fail(Rule.URL_SCHEME, "Only secure https:// links are allowed.", field)
    return parsed.geturl()


def parse_date(value: Any, field: str, label: str = "Date") -> date:  # noqa: ANN401
    """Parse an ISO ``YYYY-MM-DD`` date."""
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        fail(Rule.DATE_FORMAT, f"{label} must be a valid date.", field)
    raise AssertionError  # unreachable, keeps type checkers happy


def parse_datetime(value: Any, field: str, label: str = "Time") -> datetime:  # noqa: ANN401
    """Parse an ISO datetime with a timezone offset."""
    try:
        dt = datetime.fromisoformat(str(value))
    except ValueError:
        fail(Rule.DATE_FORMAT, f"{label} must be a valid date and time.", field)
        raise AssertionError from None
    if dt.tzinfo is None:
        dt = dt.astimezone()  # treat naive input as local time
    return dt


def number(value: Any, field: str, label: str) -> float:  # noqa: ANN401
    """Parse a number."""
    try:
        return float(value)
    except (TypeError, ValueError):
        fail(Rule.NUMBER_FORMAT, f"{label} must be a number.", field)
        raise AssertionError from None


def hours_value(value: Any, field: str = "hours") -> float:  # noqa: ANN401
    """Hours must be between 0.25 and 24."""
    h = number(value, field, "Hours")
    if not 0.25 <= h <= 24:
        fail(Rule.HOURS_RANGE, "Hours must be between 0.25 and 24.", field)
    return round(h, 2)


def capacity_value(value: Any, field: str = "capacity") -> int:  # noqa: ANN401
    """Capacity must be a whole number from 1 to 500."""
    c = number(value, field, "Capacity")
    if c != int(c) or not 1 <= c <= 500:
        fail(Rule.CAPACITY_RANGE, "Capacity must be a whole number from 1 to 500.", field)
    return int(c)


def birth_year(value: Any, today: date, field: str = "birth_year") -> int | None:  # noqa: ANN401
    """Accept an empty value or a year that gives an age of 5 to 110."""
    if value in (None, ""):
        return None
    y = number(value, field, "Birth year")
    if y != int(y) or not today.year - 110 <= y <= today.year - 5:
        fail(
            Rule.YEAR_RANGE,
            f"Birth year must be between {today.year - 110} and {today.year - 5}.",
            field,
        )
    return int(y)


def goal_hours(value: Any, field: str = "target_hours") -> float:  # noqa: ANN401
    """A goal is 1 to 2000 hours."""
    g = number(value, field, "Goal")
    if not 1 <= g <= 2000:
        fail(Rule.GOAL_RANGE, "Goal must be between 1 and 2000 hours.", field)
    return round(g, 2)


# ---------- meaning checks ----------


def shift_times(starts_at: datetime, ends_at: datetime) -> None:
    """A shift ends after it starts and lasts no more than 24 hours."""
    if ends_at <= starts_at:
        fail(Rule.SHIFT_END_BEFORE_START, "A shift must end after it starts.", "ends_at")
    if ends_at - starts_at > timedelta(hours=24):
        fail(Rule.SHIFT_TOO_LONG, "A shift can't be longer than 24 hours.", "ends_at")


def manual_hours(day: date, hours: float, today: date, shift_hours: float | None) -> None:
    """Manual hours are not in the future and not longer than the linked shift."""
    if day > today:
        fail(Rule.HOURS_IN_FUTURE, "You can't log hours for a future date.", "date")
    if shift_hours is not None and hours > shift_hours + 1e-9:
        fail(
            Rule.HOURS_EXCEED_SHIFT,
            f"That shift was only {shift_hours:g} hours long.",
            "hours",
        )


def min_age(birth: int | None, required: int | None, today: date) -> None:
    """A volunteer's age meets the shift's minimum age (age counted at the end of this year)."""
    if required is None or birth is None:
        return
    if today.year - birth < required:
        fail(Rule.UNDER_MIN_AGE, f"This shift is for volunteers {required} and older.", "shift_id")


def capacity_not_below(capacity: int, signed_up: int) -> None:
    """Capacity can't drop below the number already signed up."""
    if capacity < signed_up:
        fail(
            Rule.CAPACITY_BELOW_SIGNUPS,
            f"{signed_up} people are already signed up, so capacity can't be lower than that.",
            "capacity",
        )


def source_url_matches(source_type: str, url: str) -> None:
    """A source URL must belong to its connector's site."""
    hosts = CONNECTOR_HOSTS.get(source_type)
    if not hosts:
        return
    host = (urlparse(url).hostname or "").lower()
    if not any(host == h or host.endswith("." + h) for h in hosts):
        fail(
            Rule.SOURCE_URL_MISMATCH,
            f"This connector only accepts links from {', '.join(hosts)}.",
            "url",
        )


def goal(target: float, due: date | None, earned: float, today: date) -> None:
    """A goal date is in the future and the goal is above hours already earned."""
    if due is not None and due <= today:
        fail(Rule.GOAL_DATE_PAST, "Pick a goal date in the future.", "due_date")
    if target <= earned:
        fail(
            Rule.GOAL_BELOW_EARNED,
            f"You already have {earned:g} hours. Set a goal above that.",
            "target_hours",
        )


def date_range(start: date | None, end: date | None) -> None:
    """A date range has its start before its end."""
    if start and end and start > end:
        fail(Rule.RANGE_START_AFTER_END, "The start date must be before the end date.", "date_to")
