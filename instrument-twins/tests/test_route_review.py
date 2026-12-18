"""Prevent the initial review list from overstating current device support."""

import csv
from pathlib import Path
import re
import unittest

from fleet.backends import BackendRegistry
from tests.test_device_bindings import paired_ids

HERE = Path(__file__).resolve().parents[1] / "fleet" / "interfaces"


class RouteReview(unittest.TestCase):
    def test_review_matches_implementations(self):
        reg = BackendRegistry()
        paired = paired_ids(reg)
        with (HERE / "route_review.tsv").open(encoding="utf-8", newline="") as src:
            rows = list(csv.DictReader(src, delimiter="\t"))
        self.assertEqual([int(r["number"]) for r in rows], list(range(1, 93)))
        self.assertEqual(len({r["hall_id"] for r in rows}), len(rows))
        devices = set()
        for row in rows:
            key = row["hall_id"]
            with self.subTest(key=key):
                item = reg.describe(key)
                self.assertEqual(row["coverage"], item["coverage"])
                self.assertTrue(row["remaining_evidence"].strip())
                if item["coverage"] == "device_facing":
                    devices.add(key)
                    self.assertIn(key, paired)
                    self.assertEqual(row["source"], item["interface_source"])
                    self.assertEqual(row["remaining_evidence"], item["next_evidence"])
                    scope = " ".join(filter(None, (item["local_scope"], item["additional_readback"]["scope"])))
                    self.assertEqual(row["conditional_readback_scope"], scope)
                else:
                    self.assertFalse(row["conditional_readback_scope"])
        first = {r["hall_id"] for r in rows[:16]}
        original = {r["hall_id"] for r in rows[:85]}
        self.assertLessEqual(first, devices)
        text = (HERE / "README.md").read_text(encoding="utf-8")
        counts = re.search(r"(\d+) of the original 85 have new conditional readbacks, including (\d+) of the first 16", text)
        self.assertIsNotNone(counts)
        self.assertEqual(tuple(map(int, counts.groups())), (len(original & devices), len(first & devices)))
