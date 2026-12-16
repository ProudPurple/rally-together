"""SignUpGenius public signup pages, read with Playwright in the worker process.

``fetch`` loads the page in a real browser (the slots are drawn by JavaScript) and runs
one extraction script driven by ``selectors/signupgenius.json``; the snapshot is that JSON.
``normalize`` maps it to shifts without a browser, so it is fully testable on fixtures.
Rally only reads public pages: it never clicks Sign Up or submits anything.
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from backend.scrapers import timeparse
from backend.scrapers.base import (
    Connector,
    ConnectorError,
    RawSnapshot,
    ShiftRecord,
    is_network_error,
    stable_id,
)
from backend.scrapers.polite import USER_AGENT
from backend.scrapers.registry import register
from backend.services import validation as v

SELECTORS_PATH = Path(__file__).resolve().parent / "selectors" / "signupgenius.json"

EXTRACT_JS = """
(sel) => {
  const text = (root, s) => {
    const el = root.querySelector(s);
    return el ? el.textContent.replace(/\\s+/g, " ").trim() : null;
  };
  const rows = [...document.querySelectorAll(sel.row)].map((r) => {
    const out = {};
    for (const [key, s] of Object.entries(sel.fields)) out[key] = text(r, s);
    return out;
  });
  return { title: text(document, sel.signup_title), org_name: text(document, sel.org_name), rows };
}
"""

ALL_FILLED = re.compile(r"all\s+(\d+)\s+slots?\s+filled", re.I)
SOME_FILLED = re.compile(r"(\d+)\s+of\s+(\d+)\s+slots?\s+filled", re.I)
OPEN_ONLY = re.compile(r"(\d+)\s+slots?", re.I)


def load_selectors() -> dict[str, Any]:
    """Read the selector file (kept out of code so repairs don't need a code change)."""
    return json.loads(SELECTORS_PATH.read_text(encoding="utf-8"))


def parse_slots(text: str | None) -> tuple[int | None, int | None]:
    """Return (capacity, filled) from text like "2 of 5 slots filled" or "All 3 slots filled"."""
    if not text:
        return None, None
    if m := ALL_FILLED.search(text):
        return int(m.group(1)), int(m.group(1))
    if m := SOME_FILLED.search(text):
        return int(m.group(2)), int(m.group(1))
    if m := OPEN_ONLY.search(text):
        return int(m.group(1)), 0  # only open slots shown: treat as capacity with none taken
    return None, None


def launch_browser(playwright: Any) -> Any:  # noqa: ANN401 - Playwright types are optional here
    """Prefer an installed Edge or Chrome, then fall back to Playwright's bundled Chromium."""
    for channel in ("msedge", "chrome"):
        try:
            return playwright.chromium.launch(channel=channel, headless=True)
        except Exception:  # noqa: BLE001, S112 - try the next browser
            continue
    return playwright.chromium.launch(headless=True)


@register
class SignUpGeniusWebConnector(Connector):
    """Reads slots from a public SignUpGenius signup link."""

    source_type = "signupgenius_web"
    label = "SignUpGenius signup page"
    requires_browser = True
    fixture_name = "signupgenius_winterdrive.json"

    @classmethod
    def validate_config(cls, config: dict[str, Any]) -> dict[str, Any]:
        """Require an https signupgenius.com link."""
        url = v.https_url(config.get("url"))
        v.source_url_matches(cls.source_type, url)
        return {"url": url, "org_name": config.get("org_name") or None}

    @property
    def target_url(self) -> str:
        """The page the worker will load (robots and rate limit are checked first)."""
        return self.config["url"]

    def fetch(self) -> RawSnapshot:
        """Load the page in a headless browser and extract the slot table as JSON."""
        from playwright.sync_api import TimeoutError as PlaywrightTimeout
        from playwright.sync_api import sync_playwright

        sel = load_selectors()
        with sync_playwright() as p:
            browser = launch_browser(p)
            try:
                page = browser.new_page(user_agent=USER_AGENT)
                try:
                    page.goto(self.target_url, wait_until="domcontentloaded", timeout=30_000)
                except Exception as exc:  # Playwright raises its own Error type
                    raise ConnectorError(
                        f"Could not open the signup page: {exc}", network=is_network_error(exc)
                    ) from exc
                try:
                    page.wait_for_selector(sel["wait_for"], timeout=15_000)
                except PlaywrightTimeout as exc:
                    raise ConnectorError(
                        "The signup table was not found; the page layout may have changed.",
                        needs_repair=True,
                    ) from exc
                data = page.evaluate(EXTRACT_JS, sel)
            finally:
                browser.close()
        data["url"] = self.target_url
        return RawSnapshot(
            json.dumps(data).encode(),
            "application/json",
            datetime.now().astimezone(),
            self.target_url,
        )

    def normalize(self, snapshot: RawSnapshot) -> list[ShiftRecord]:
        """Map extracted rows to shifts. Date and time cells span rows, so carry them forward."""
        data = json.loads(snapshot.content)
        rows = data.get("rows") or []
        if not rows:
            raise ConnectorError("No slots were found on the page.", needs_repair=True)
        org = self.config.get("org_name") or data.get("org_name") or "SignUpGenius"
        title = data.get("title") or "SignUpGenius signup"
        reference = snapshot.fetched_at.date()
        current_date = current_time = None
        records = []
        for row in rows:
            current_date = row.get("date") or current_date
            current_time = row.get("time") or current_time
            item = row.get("item")
            if not item or not current_date or not current_time:
                continue
            try:
                start, end = timeparse.parse_range(current_date, current_time, reference)
            except ValueError as exc:
                raise ConnectorError(f"Unreadable date or time: {exc}", needs_repair=True) from exc
            capacity, filled = parse_slots(row.get("slots"))
            records.append(
                ShiftRecord(
                    external_id=stable_id(current_date, current_time, item),
                    title=f"{title}: {item}",
                    starts_at=start,
                    ends_at=end,
                    org_name=org,
                    location_text=row.get("location"),
                    source_url=data.get("url") or self.config.get("url"),
                    capacity=capacity,
                    filled=filled,
                )
            )
        if not records:
            raise ConnectorError("Slots were found but none could be read.", needs_repair=True)
        return records
