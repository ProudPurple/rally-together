"""SignUp.com public volunteer pages, read with Playwright in the worker process.

Same plugin shape as the SignUpGenius page connector, which is the point of the strategy
design: a second JavaScript site is one subclass, one selector file and one fixture.
SignUp.com groups slots under a date heading, so the extraction script walks date groups
(driven by ``selectors/signupcom.json``) and the snapshot is that JSON. ``normalize`` needs
no browser, so it is tested on fixtures. Rally Together only reads public pages: it never
signs anyone up or submits anything.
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
from backend.scrapers.signupgenius_web import launch_browser
from backend.services import validation as v

SELECTORS_PATH = Path(__file__).resolve().parent / "selectors" / "signupcom.json"

EXTRACT_JS = """
(sel) => {
  const text = (root, s) => {
    const el = root.querySelector(s);
    return el ? el.textContent.replace(/\\s+/g, " ").trim() : null;
  };
  const groups = [...document.querySelectorAll(sel.group)].map((g) => ({
    date: text(g, sel.group_date),
    rows: [...g.querySelectorAll(sel.row)].map((r) => {
      const out = {};
      for (const [key, s] of Object.entries(sel.fields)) out[key] = text(r, s);
      return out;
    }),
  }));
  const title = text(document, sel.signup_title);
  return { title, org_name: text(document, sel.org_name), groups };
}
"""

FILLED = re.compile(r"(\d+)\s+of\s+(\d+)", re.I)
NEEDED = re.compile(r"(\d+)\s+needed", re.I)
HOSTED_BY = re.compile(r"^\s*(hosted|organized)\s+by\s+", re.I)


def load_selectors() -> dict[str, Any]:
    """Read the selector file (kept out of code so repairs don't need a code change)."""
    return json.loads(SELECTORS_PATH.read_text(encoding="utf-8"))


def parse_status(text: str | None) -> tuple[int | None, int | None]:
    """Return (capacity, filled) from "3 of 6 spots filled", "Full - 5 of 5" or "4 needed"."""
    if not text:
        return None, None
    if m := FILLED.search(text):
        return int(m.group(2)), int(m.group(1))
    if m := NEEDED.search(text):
        return int(m.group(1)), 0
    return None, None


@register
class SignUpComConnector(Connector):
    """Reads slots from a public SignUp.com volunteer page."""

    source_type = "signupcom"
    label = "SignUp.com page"
    requires_browser = True
    fixture_name = "signupcom_winterdrive.json"

    @classmethod
    def validate_config(cls, config: dict[str, Any]) -> dict[str, Any]:
        """Require an https signup.com link."""
        url = v.https_url(config.get("url"))
        v.source_url_matches(cls.source_type, url)
        return {"url": url, "org_name": config.get("org_name") or None}

    @property
    def target_url(self) -> str:
        """The page the worker will load (robots and rate limit are checked first)."""
        return self.config["url"]

    def fetch(self) -> RawSnapshot:
        """Load the page in a headless browser and extract the date groups as JSON."""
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
                        "The list of slots was not found; the page layout may have changed.",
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
        """Map each date group's rows to shifts."""
        data = json.loads(snapshot.content)
        groups = data.get("groups") or []
        if not any(g.get("rows") for g in groups):
            raise ConnectorError("No slots were found on the page.", needs_repair=True)
        org = self.config.get("org_name") or HOSTED_BY.sub("", data.get("org_name") or "")
        org = org or "SignUp.com"
        title = data.get("title") or "SignUp.com signup"
        reference = snapshot.fetched_at.date()
        records = []
        for group in groups:
            day = group.get("date")
            for row in group.get("rows") or []:
                item, when = row.get("item"), row.get("time")
                if not day or not item or not when:
                    continue
                try:
                    start, end = timeparse.parse_range(day, when, reference)
                except ValueError as exc:
                    raise ConnectorError(
                        f"Unreadable date or time: {exc}", needs_repair=True
                    ) from exc
                capacity, filled = parse_status(row.get("slots"))
                records.append(
                    ShiftRecord(
                        external_id=stable_id(day, when, item),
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
