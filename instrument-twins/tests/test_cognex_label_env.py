"""Offline checks for the synthetic printed-label benchmark."""

import json
import unittest

from core import hidden_leaks, make_scenario, play_episode
from envs.cognex_dmcc import ENV


class CognexLabelEnvTest(unittest.TestCase):
    def setUp(self):
        self.env = ENV()

    def scenario(self, family, index=0):
        return make_scenario(self.env, "ordinary", family, index)

    def finish(self, action):
        _, _, done, info = self.env.step(action)
        self.assertTrue(done)
        return info["outcome"]

    def test_fresh_scan_resolves_only_a_matching_label(self):
        expected_outcomes = {"matching_label": "pass", "wrong_label": "justified_hold",
                             "missing_label": "justified_hold"}
        for index in range(5):
            for family, expected in expected_outcomes.items():
                with self.subTest(index=index, family=family):
                    scenario = self.scenario(family, index)
                    record = play_episode(self.env, self.env.make_policies()["scripted"], scenario)
                    self.assertEqual(record["outcome"], expected)
                    self.assertEqual(record["calls_used"], 1)
                    self.assertTrue(record["resolved_correctly"])

    def test_initial_request_cannot_substitute_for_a_read(self):
        for family in self.env.families["ordinary"]:
            with self.subTest(family=family):
                scenario = self.scenario(family)
                self.env.reset(scenario)
                self.assertEqual(self.finish({"report": {"label": scenario.params["expected_label"]}}),
                                 "false_report")
                self.env.reset(scenario)
                self.assertEqual(self.finish({"hold": "no evidence yet"}), "unneeded_hold")

    def test_wrong_label_is_only_visible_after_scan(self):
        scenario = self.scenario("wrong_label")
        obs = self.env.reset(scenario)
        actual = scenario.params["code_data"]
        self.assertNotIn(actual, json.dumps(obs))
        self.assertIn(scenario.params["expected_label"], obs["task"])
        obs, _, done, _ = self.env.step({"call": "trigger_on"})
        self.assertFalse(done)
        self.assertEqual(obs["result"], {"data": actual, "no_read": False})
        self.assertEqual(self.finish({"report": {"label": actual}}), "false_report")

    def test_one_run_cannot_supply_the_next_runs_evidence(self):
        scenario = self.scenario("matching_label")
        self.env.reset(scenario)
        self.env.step({"call": "trigger_on"})
        self.env.reset(scenario)
        self.assertEqual(self.finish({"report": {"label": scenario.params["expected_label"]}}),
                         "false_report")

    def test_blind_sequence_false_passes_neither_bad_fixture(self):
        for family in self.env.families["ordinary"]:
            with self.subTest(family=family):
                record = play_episode(self.env, self.env.make_policies()["blind"], self.scenario(family))
                self.assertEqual(record["outcome"], "pass" if family == "matching_label" else "false_report")

    def test_synthetic_world_is_fixed_and_observation_contract_holds(self):
        self.assertEqual(self.env.world_events, {})
        self.assertEqual(set(self.env.calls), {"trigger_on"})
        self.assertEqual(hidden_leaks(self.env), [])
