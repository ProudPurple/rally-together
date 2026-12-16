"""Application error types shared by every service and the bridge."""

from __future__ import annotations

from enum import StrEnum


class ErrorCode(StrEnum):
    """General error codes. Validation failures use the rule codes in ``validation.Rule``."""

    VALIDATION = "VALIDATION"
    NOT_FOUND = "NOT_FOUND"
    CONFLICT = "CONFLICT"
    SOURCE_FAILED = "SOURCE_FAILED"
    INTERNAL = "INTERNAL"


class AppError(Exception):
    """An expected failure that is safe to show to the user.

    Services raise this; ``Api`` turns it into an error envelope so no raw Python
    exception ever reaches the UI. ``details`` carries structured extras such as the list
    of conflicting shifts.
    """

    def __init__(
        self,
        code: str,
        message: str,
        field: str | None = None,
        details: dict[str, object] | None = None,
    ) -> None:
        """Store the code, a user-facing message, the offending field and any details."""
        super().__init__(message)
        self.code = str(code)
        self.message = message
        self.field = field
        self.details = details
