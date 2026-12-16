"""Runs the real extraction script on the HTML fixture in a headless browser.

Skipped when no browser is available (CI), so the main suite never needs one.
"""

import json
from pathlib import Path

import pytest

from backend.scrapers.signupgenius_web import EXTRACT_JS, launch_browser, load_selectors

HTML = Path("backend/scrapers/fixtures/signupgenius_winterdrive.html").read_text(encoding="utf-8")
EXPECTED = json.loads(
    Path("backend/scrapers/fixtures/signupgenius_winterdrive.json").read_text(encoding="utf-8")
)


def test_selectors_extract_fixture_page():
    sync_api = pytest.importorskip("playwright.sync_api")
    with sync_api.sync_playwright() as p:
        try:
            browser = launch_browser(p)
        except Exception as exc:  # no Edge/Chrome/Chromium installed
            pytest.skip(f"no browser: {exc}")
        page = browser.new_page()
        page.set_content(HTML)
        data = page.evaluate(EXTRACT_JS, load_selectors())
        browser.close()
    assert data["title"] == EXPECTED["title"]
    assert data["org_name"] == EXPECTED["org_name"]
    got = [(r["item"], r["slots"]) for r in data["rows"]]
    want = [(r["item"], r["slots"]) for r in EXPECTED["rows"]]
    assert got == want
