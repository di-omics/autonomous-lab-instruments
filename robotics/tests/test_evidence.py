"""Fictional observations only. Comparisons cannot authorize robot use."""

import io
import json
import sys
import time
import unittest
from contextlib import redirect_stdout
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from robotics.bench import Cell
from robotics.core import Hold
from robotics.evidence import compare, digest, main, prediction


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        cell = Cell("pf400")
        cell.run()
        self.before = prediction(cell.transfer, elapsed_tolerance_us=100000)
        raw = b"offline-observer-fixture"
        self.refs = dict(pin=digest(self.before), original=raw, original_sha256=digest(raw))
        self.after = json.loads(self.before)
        self.after.update(
            source="external_observer", created_ns=time.time_ns(), original_sha256=digest(raw)
        )

    def result(self, record, **changes):
        return compare(self.before, json.dumps(record).encode(), **{**self.refs, **changes})

    def test_mock_agreement_and_separate_differences(self):
        self.assertEqual(self.result(self.after), {"result": "agreement", "fields": []})
        e = self.after["events"][0]
        e["pose"]["q"][0] += 0.0006
        e["pose"]["q"][2] += 0.004
        e["pose"]["gap"] -= 0.001
        e["retained_before"] = True
        e["elapsed_us"] += 100001
        self.assertEqual(
            self.result(self.after),
            {"result": "mismatch", "fields": ["custody", "jaw", "joints", "lift", "timing"]},
        )

    def test_replay_mutation_and_incomplete_observation(self):
        for k, v in (
            ("source", "synthetic"),
            ("version", True),
            ("plan", "0" * 64),
            ("model", "pf400s"),
            ("elapsed_tolerance_us", 250000),
            ("created_ns", 1),
            ("original_sha256", "a" * 64),
            ("events", []),
        ):
            self.assertEqual(self.result({**self.after, k: v})["result"], "inconclusive")
        for k, v in (("pin", "1" * 64), ("original", b"wrong"), ("original_sha256", "2" * 64)):
            self.assertEqual(self.result(self.after, **{k: v})["result"], "inconclusive")
        for bad in (b"x", b"{", b"[]", b"{}", b'{"v":1,"v":2}', b" " * 65537):
            self.assertEqual(compare(self.before, bad, **self.refs)["result"], "inconclusive")

    def test_strict_events_and_layout(self):
        for k, v in (("elapsed_us", 1), ("phase", "unknown"), ("supported_before", 1)):
            row = deepcopy(self.after)
            row["events"][1][k] = v
            self.assertEqual(self.result(row)["result"], "inconclusive")
        for k, v in (("q", [0] * 3), ("q", [True] * 4), ("rail", 0.01), ("gap", float("nan"))):
            row = deepcopy(self.after)
            row["events"][2]["pose"][k] = v
            self.assertEqual(self.result(row)["result"], "inconclusive")

    def test_held_transfer_cannot_supply_prediction(self):
        cell = Cell("yam")
        with self.assertRaises(Hold):
            prediction(cell.transfer, elapsed_tolerance_us=5)

    def test_private_files_cli_reports_no_paths_or_positions(self):
        with TemporaryDirectory() as tmp:
            before, after, raw = (Path(tmp) / name for name in ("pred.json", "obs.json", "capture"))
            before.write_bytes(self.before)
            raw.write_bytes(self.refs["original"])
            argv = [
                "robotics.evidence",
                str(before),
                str(after),
                "--pin",
                self.refs["pin"],
                "--original",
                str(raw),
                "--original-sha256",
                self.refs["original_sha256"],
            ]

            def run(status, result, fields):
                with patch.object(sys, "argv", argv), redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(main(), status)
                self.assertEqual(json.loads(out.getvalue()), {"result": result, "fields": fields})

            run(2, "inconclusive", [])
            after.write_text(json.dumps(self.after))
            run(0, "agreement", [])
            self.after["events"][1]["pose"]["gap"] += 0.005
            after.write_text(json.dumps(self.after))
            run(1, "mismatch", ["jaw"])
            raw.write_bytes(b"changed")
            run(2, "inconclusive", [])
