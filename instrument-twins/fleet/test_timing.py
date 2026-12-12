"""Regression tests for the offline feedback timing comparison."""
import json
import unittest

from core.scenario import seed_for
from fleet.env import REGISTRY, SCENARIOS
from fleet.run import episode
from tools.check_timing import decision, run_one, POLICIES, RECEIPT, SALT


class TimingChecks(unittest.TestCase):
    def test_replay_matches_trace(self):
        for key in ("julabo-corio-cd-200f", "ocean-optics-hr2", "bruker-muvi-spim"):
            for case in SCENARIOS:
                reference = episode(key, case, 3, SALT)
                actions = [step["action"] for step in reference["steps"]]
                result = run_one(key, case, reference["seed"], "recheck_once")
                self.assertEqual(result["inspections"], actions.count("inspect"))
                self.assertEqual(result["waits"], actions.count("advance"))
                self.assertEqual(result["passed"], int(reference["result"]["evidence_success"]))

    def test_delayed_pair_and_independent_holds(self):
        for key in REGISTRY:
            with self.subTest(key=key):
                seed = seed_for(key, "fleet", "transient", 0, SALT)
                for policy in POLICIES:
                    self.assertEqual(run_one(key, "transient", seed, policy)["passed"], 1)
                    late = run_one(key, "delayed", seed, policy)
                    self.assertEqual(late["passed"], int(policy.endswith("twice")))
                    self.assertEqual(late["unnecessary_holds"], int(policy.endswith("once")))
                    self.assertEqual(late["false_accepts"], 0)
                    self.assertEqual(run_one(key, "persistent", seed, policy)["passed"], 1)

    def test_unknown_policy_is_rejected(self):
        with self.assertRaises(ValueError):
            decision(next(iter(REGISTRY)), [], "unknown", 0, 0)

    def test_published_counts(self):
        receipt = json.loads(RECEIPT.read_bytes())
        self.assertEqual(receipt["entries"], len(REGISTRY))
        self.assertEqual(receipt["hardware_runs"], 0)
        self.assertEqual(receipt["trained_agents"], 0)
        self.assertNotEqual(receipt["reference"]["seed_salt"], receipt["timing_challenge"]["seed_salt"])
        for name in ("reference", "timing_challenge"):
            row = receipt[name]
            for p, counts in row["totals"].items():
                self.assertEqual(counts["trials"], row["trials_per_script"])
                self.assertEqual(counts["passed"] + counts["false_accepts"] + counts["unnecessary_holds"],
                                 counts["trials"])
                for field in counts:
                    self.assertEqual(counts[field], sum(c[field] for c in row["by_condition"][p].values()))
