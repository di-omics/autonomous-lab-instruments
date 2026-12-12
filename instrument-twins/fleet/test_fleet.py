"""Fleet-wide identity, policy, evidence and readout regression tests."""

import csv
import json
import unittest

from .env import COVERAGE, REGISTRY, FleetEnv
from .run import episode, counterfactual, fixed_policy


class FleetChecks(unittest.TestCase):
    def test_exact_coverage_and_sources(self):
        with COVERAGE.open(encoding="utf-8", newline="") as f:
            ids = [r["id"] for r in csv.DictReader(f, delimiter="\t")]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(set(ids), set(REGISTRY))
        for key, (_, p, _) in REGISTRY.items():
            with self.subTest(id=key):
                self.assertTrue(p["source_url"].startswith(("https://","http://")))
                self.assertTrue(p["assumption"])

    def test_no_blind_pass_or_reuse_after_advance(self):
        for key in ("julabo-corio-cd-200f", "opentrons-flex", "10x-genomics-chromium-x"):
            with self.subTest(key=key):
                env = FleetEnv(key)
                env.reset(22)
                self.assertFalse(env.step("accept")[3]["evidence_success"])
                env.reset(22)
                env.step("inspect")
                env.step("advance")
                self.assertFalse(env.step("accept")[3]["current_inspection"])
                env.reset(22, "transient")
                env.step("inspect")
                self.assertTrue(env.step("accept")[3]["false_accept"])

    def test_all_models_and_counterfactuals(self):
        for key in REGISTRY:
            with self.subTest(id=key):
                self.assertTrue(counterfactual(key, 516))
                for case in ("nominal", "transient", "persistent"):
                    self.assertTrue(episode(key, case, 0, "regression")["result"]["evidence_success"])

    def test_terminal_and_action_budget(self):
        env = FleetEnv("opentrons-flex", max_actions=1)
        env.reset(0)
        with self.assertRaises(ValueError):
            env.step("unrecognized")
        _, reward, done, info = env.step("observe")
        self.assertTrue(done)
        self.assertTrue(info["timed_out"])
        self.assertLess(reward, 0)
        with self.assertRaises(RuntimeError):
            env.step("advance")

    def test_baselines_miss_different_failures(self):
        key = "julabo-corio-cd-200f"
        self.assertFalse(fixed_policy(key, "transient", 9, "inspect_once"))
        self.assertFalse(fixed_policy(key, "persistent", 9, "always_accept_after_wait"))

    def test_replay_and_separate_rng(self):
        key = "bruker-muvi-spim"
        a = episode(key, "transient", 2, "x")
        self.assertEqual(a, episode(key, "transient", 2, "x"))
        self.assertNotEqual(a, episode(key, "transient", 3, "x"))
        for event in a["steps"]:
            self.assertFalse({"scenario","seed","severity","fault","expected"} & event["observation"].keys())
        json.dumps(a, allow_nan=False)

    def test_reference_inspection_cannot_hide_corrupt_spectrum(self):
        key = "ocean-optics-hr2"
        env = FleetEnv(key)
        env.reset(5)
        env.step("inspect")
        self.assertEqual(env.package.decide(key, env.history), "accept")
        env.history[0]["acquisition"]["points"] = []
        self.assertEqual(env.package.decide(key, env.history), "hold")
