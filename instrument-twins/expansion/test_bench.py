"""Regression checks for denominators, reproducible trials and the clean observation boundary."""

import gzip
import hashlib
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from . import bench, circulators


class ExpansionRunnerTest(unittest.TestCase):
    def test_unique_profiles_and_explicit_sources(self):
        for p, pkg in bench.registry().values():
            self.assertTrue(p["source_url"].startswith("https://"))
            self.assertTrue(p["operation"])
            self.assertIn(p["family"], pkg.SCENARIOS)
        self.assertNotEqual(bench.normalized("Plus"), bench.normalized("Plus+"))

    def test_replay_and_observation_boundary(self):
        p = circulators.PROFILES[0]
        trial = bench.one_trial(p, circulators, "stable", 4, "example")
        self.assertEqual(trial, bench.one_trial(p, circulators, "stable", 4, "example"))
        self.assertNotEqual(trial["observation"], bench.one_trial(p, circulators, "stable", 4, "other")["observation"])
        self.assertEqual(set(trial["observation"]), {"target_c", "time_readback_reference"})
        self.assertEqual(bench.metric("hold", "accept"), "false_accept")
        self.assertEqual(bench.metric("accept", "hold"), "false_hold")

    def test_trace_and_card_agree_and_failure_is_reported(self):
        p = circulators.PROFILES[0]
        with tempfile.TemporaryDirectory() as folder:
            args = SimpleNamespace(n=2, salt="test", traces=Path(folder)/"episodes.gz",
                                   scorecard=Path(folder)/"card.json")
            with patch.object(bench, "registry", return_value={p["id"]: (p, circulators)}), \
                 patch.object(circulators, "decide", return_value="hold"), redirect_stdout(StringIO()):
                self.assertEqual(bench.benchmark(args), 1)
            data = gzip.decompress(args.traces.read_bytes())
            card = json.loads(args.scorecard.read_bytes())
            self.assertEqual(card["observation_records_sha256"], hashlib.sha256(data).hexdigest())
            self.assertEqual(card["episodes"], len(data.splitlines()))
            self.assertEqual(card["outcomes"]["false_hold"], 4)
            self.assertEqual(card["constant_policy_correct"], {"always_accept": 4, "always_hold": 8})
            with self.assertRaises(SystemExit):
                bench.benchmark(SimpleNamespace(n=0))
