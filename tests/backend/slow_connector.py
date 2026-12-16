"""A connector that hangs, used to prove a stuck worker can be killed safely."""

import time

from backend.scrapers.base import Connector


class SlowConnector(Connector):
    source_type = "slow_test"
    label = "Slow test"

    def fetch(self):
        time.sleep(60)

    def normalize(self, snapshot):
        return []
