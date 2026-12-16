"""SignUpGenius official API (Premium key from the keychain).

The public docs at developer.signupgenius.com publish the base URL
``https://api.signupgenius.com/v2/k/``, the ``user_key`` query parameter and the
``user/profile/`` call. They do not publish the signup or slot endpoints, and the build
plan says to implement only documented endpoints. So this connector verifies the key and
then stops with a clear message; slots come from the signup page connector instead.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

import requests

from backend.scrapers.base import (
    Connector,
    ConnectorError,
    RawSnapshot,
    ShiftRecord,
    is_network_error,
)
from backend.scrapers.polite import DEFAULT_FETCHER, TIMEOUT_S, USER_AGENT
from backend.scrapers.registry import register

BASE_URL = "https://api.signupgenius.com/v2/k/"
KEYCHAIN_REF = "signupgenius_api_key"


@register
class SignUpGeniusApiConnector(Connector):
    """Checks a Premium API key; slot import waits for documented endpoints."""

    source_type = "signupgenius_api"
    label = "SignUpGenius API (Premium key)"
    available = False  # shown in the UI as "key check only" until slot endpoints are documented

    def _key(self) -> str:
        key = self.secrets.get(KEYCHAIN_REF) if self.secrets else None
        if not key:
            raise ConnectorError("No SignUpGenius API key is saved. Add it in Sources.")
        return key

    def check_key(self) -> bool:
        """Call the documented ``user/profile/`` endpoint to confirm the key works."""
        url = f"{BASE_URL}user/profile/"
        DEFAULT_FETCHER.wait_turn(url)
        try:
            resp = requests.get(
                url,
                params={"user_key": self._key()},
                headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
                timeout=TIMEOUT_S,
            )
        except requests.RequestException as exc:
            raise ConnectorError(
                f"Could not reach SignUpGenius: {exc}", network=is_network_error(exc)
            ) from exc
        return resp.status_code == 200

    def fetch(self) -> RawSnapshot:
        """Verify the key, then explain why no slots are imported through the API yet."""
        if not self.check_key():
            raise ConnectorError("SignUpGenius rejected the API key.")
        raise ConnectorError(
            "Your API key works, but SignUpGenius has not published its slot endpoints. "
            "Add each signup's public link with the SignUpGenius page connector instead."
        )

    def normalize(self, snapshot: RawSnapshot) -> list[ShiftRecord]:
        """Unused until slot endpoints are documented."""
        return []

    @classmethod
    def validate_config(cls, config: dict[str, Any]) -> dict[str, Any]:
        """No config beyond the key, which is stored in the keychain."""
        return {"created": datetime.now().astimezone().isoformat()}
