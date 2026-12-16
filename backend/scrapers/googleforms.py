"""Google Forms: reads a public form's structure from ``FB_PUBLIC_LOAD_DATA_``.

This gives the questions and options only, never responses or remaining spots. Shift
choices are options that parse as a date and time range. The array indices are Google's
internal layout and can change, so they are named constants covered by fixture tests.
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from typing import Any

from backend.scrapers import timeparse
from backend.scrapers.base import Connector, ConnectorError, RawSnapshot, ShiftRecord, stable_id
from backend.scrapers.polite import DEFAULT_FETCHER
from backend.scrapers.registry import register
from backend.services import validation as v

DATA_RE = re.compile(r"FB_PUBLIC_LOAD_DATA_\s*=\s*(.*?);\s*</script>", re.S)
SPOTS_RE = re.compile(r"\((\d+)\s+(?:spots?|slots?)\s+(?:left|remaining|open)\)", re.I)
# Known positions inside FB_PUBLIC_LOAD_DATA_ (brittle by nature; see fixture tests).
IDX_FORM = 1
IDX_DESCRIPTION = 0
IDX_ITEMS = 1
IDX_TITLE = 8
ITEM_ID, ITEM_TITLE, ITEM_TYPE, ITEM_ANSWERS = 0, 1, 3, 4
CHOICE_TYPES = {2, 3, 4}  # multiple choice, dropdown, checkboxes


@register
class GoogleFormsConnector(Connector):
    """Turns date/time options in a public signup form into shifts."""

    source_type = "googleforms"
    label = "Google Form"
    fixture_name = "googleform_bookdrive.html"

    @classmethod
    def validate_config(cls, config: dict[str, Any]) -> dict[str, Any]:
        """Require an https link on docs.google.com/forms or forms.gle."""
        url = v.https_url(config.get("url"))
        v.source_url_matches(cls.source_type, url)
        return {"url": url, "org_name": config.get("org_name") or None}

    def fetch(self) -> RawSnapshot:
        """Download the public form page."""
        url = self.config["url"]
        resp = DEFAULT_FETCHER.get(url)
        return RawSnapshot(resp.content, "text/html", datetime.now().astimezone(), resp.url)

    def normalize(self, snapshot: RawSnapshot) -> list[ShiftRecord]:
        """Find the form data, then each choice option that reads as a shift time."""
        m = DATA_RE.search(snapshot.content.decode("utf-8", errors="replace"))
        if not m:
            raise ConnectorError("This page has no form data (is the form public?).", True)
        try:
            data = json.loads(m.group(1))
            form = data[IDX_FORM]
            items = form[IDX_ITEMS] or []
            form_title = form[IDX_TITLE] or "Google Form"
            description = form[IDX_DESCRIPTION]
        except (json.JSONDecodeError, IndexError, TypeError) as exc:
            raise ConnectorError(f"Form data layout changed: {exc}", needs_repair=True) from exc
        org = self.config.get("org_name") or form_title
        reference = snapshot.fetched_at.date()
        records = []
        for item in items:
            if len(item) <= ITEM_ANSWERS or item[ITEM_TYPE] not in CHOICE_TYPES:
                continue
            for answer in item[ITEM_ANSWERS] or []:
                for option in answer[1] or []:
                    text = str(option[0])
                    try:
                        date_text, range_text = timeparse.split_date_and_range(
                            SPOTS_RE.sub("", text)
                        )
                        start, end = timeparse.parse_range(date_text, range_text, reference)
                    except ValueError:
                        continue
                    spots = SPOTS_RE.search(text)
                    records.append(
                        ShiftRecord(
                            external_id=stable_id(item[ITEM_ID], text),
                            title=form_title,
                            starts_at=start,
                            ends_at=end,
                            org_name=org,
                            description=description,
                            source_url=self.config.get("url"),
                            # "(3 spots left)" gives open spots only: model as capacity 3, 0 filled.
                            capacity=int(spots.group(1)) if spots else None,
                            filled=0 if spots else None,
                        )
                    )
        return records
