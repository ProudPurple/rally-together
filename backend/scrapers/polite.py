"""Polite HTTP: robots.txt check, at least 3 seconds between requests per host, one UA.

Every web connector goes through ``PoliteFetcher`` so the scraping rules in CONTRIBUTING.md are
enforced in one place.
"""

from __future__ import annotations

import threading
import time
import urllib.robotparser
from urllib.parse import urlparse

import requests

from backend.scrapers.base import ConnectorError, is_network_error

USER_AGENT = "RallyTogether/0.8 (+desktop app; reads public signup pages)"
MIN_INTERVAL_S = 3.0
TIMEOUT_S = 20


class PoliteFetcher:
    """Shared, thread-safe gatekeeper for outgoing requests."""

    def __init__(self, min_interval: float = MIN_INTERVAL_S) -> None:
        """Create a fetcher with its own robots cache and per-host clock."""
        self.min_interval = min_interval
        self._last: dict[str, float] = {}
        self._robots: dict[str, urllib.robotparser.RobotFileParser] = {}
        self._lock = threading.Lock()

    def allowed(self, url: str) -> bool:
        """Return whether robots.txt lets Rally's user agent read ``url``."""
        parts = urlparse(url)
        base = f"{parts.scheme}://{parts.netloc}"
        with self._lock:
            parser = self._robots.get(base)
        if parser is None:
            parser = urllib.robotparser.RobotFileParser()
            try:
                resp = requests.get(
                    f"{base}/robots.txt", headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT_S
                )
                parser.parse(resp.text.splitlines() if resp.status_code == 200 else [])
            except requests.RequestException:
                parser.parse([])  # robots unreachable: treat as no rules, like browsers do
            with self._lock:
                self._robots[base] = parser
        return parser.can_fetch(USER_AGENT, url)

    def wait_turn(self, url: str) -> None:
        """Sleep until ``min_interval`` has passed since the last request to this host."""
        host = urlparse(url).netloc
        with self._lock:
            now = time.monotonic()
            ready_at = self._last.get(host, 0.0) + self.min_interval
            self._last[host] = max(now, ready_at)
        delay = ready_at - now
        if delay > 0:
            time.sleep(delay)

    def check(self, url: str) -> None:
        """Enforce robots.txt and the rate limit before any request (including browser loads)."""
        if not self.allowed(url):
            raise ConnectorError(f"robots.txt does not allow reading {url}")
        self.wait_turn(url)

    def get(self, url: str) -> requests.Response:
        """GET ``url`` politely and raise ``ConnectorError`` on failure."""
        self.check(url)
        try:
            resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT_S)
            resp.raise_for_status()
        except requests.RequestException as exc:
            raise ConnectorError(
                f"Could not reach {urlparse(url).netloc}: {exc}", network=is_network_error(exc)
            ) from exc
        return resp


DEFAULT_FETCHER = PoliteFetcher()
