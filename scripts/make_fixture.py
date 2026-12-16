"""Save a public page as a test fixture: ``python scripts/make_fixture.py <type> <url> <name>``.

Fetches through the real connector (robots.txt and rate limit respected; browser
connectors run in the worker), prints how many shifts the current normalizer finds, and
writes the snapshot to ``backend/scrapers/fixtures/<name>``. Replace any real names in
the saved file with fictional ones before committing it.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.scrapers import registry  # noqa: E402
from backend.scrapers.base import FIXTURES, ConnectorError  # noqa: E402
from backend.services.secrets import KeyringSecretStore  # noqa: E402
from backend.services.sync import default_fetch  # noqa: E402


def main() -> None:
    """Fetch, normalize as a check, and save."""
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    source_type, url, name = sys.argv[1:]
    cls = registry.get(source_type)
    config = cls.validate_config({"url": url})
    connector = cls(config, KeyringSecretStore())
    snapshot = default_fetch(connector)
    out = FIXTURES / name
    out.write_bytes(snapshot.content)
    print(f"Saved {len(snapshot.content):,} bytes to {out}")
    try:
        records = connector.normalize(snapshot)
        print(f"Normalizer found {len(records)} shifts. First: {records[0] if records else None}")
    except ConnectorError as exc:
        print(f"Normalizer failed (selectors may need repair): {exc}")


if __name__ == "__main__":
    main()
