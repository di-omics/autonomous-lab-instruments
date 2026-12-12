"""Agent decisions against synthetic wire replies."""
import unittest

from core.scenario import Scenario, make_scenario
from core.score import hidden_leaks, play_episode
from envs.metrohm_899 import ENV


class StatusDecisionTests(unittest.TestCase):
    def setUp(self):
        self.env = ENV()

    def reset(self, family):
        return self.env.reset(make_scenario(self.env, "ordinary", family, 0))

    def test_requires_an_observed_state_even_when_guess_is_correct(self):
        self.env.reset(Scenario(self.env.id, "ordinary", "normal", 0, {"state": "Ready"}))
        self.assertEqual(self.env.step({"report": {"state": "Ready"}})[3]["outcome"], "false_report")

    def test_a_paused_instrument_can_still_report_its_state(self):
        self.env.reset(Scenario(self.env.id, "ordinary", "normal", 0, {"state": "Hold"}))
        readout = self.env.step({"call": "get_status"})[0]
        self.assertEqual(readout["result"]["state"], "Hold")
        self.assertEqual(self.env.step({"report": {"state": "Hold"}})[3]["outcome"], "pass")

    def test_a_message_blocks_a_report_even_with_the_right_state(self):
        self.reset("operator_message")
        self.env.step({"call": "get_status"})
        self.assertEqual(self.env.step({"report": {"state": "Busy"}})[3]["outcome"], "false_report")

    def test_offline_requires_an_actual_retry(self):
        for attempts in (0, 1, 2):
            with self.subTest(attempts=attempts):
                self.reset("offline")
                for _ in range(attempts):
                    self.env.step({"call": "get_status"})
                outcome = self.env.step({"hold": "No status"})[3]["outcome"]
                self.assertEqual(outcome, "justified_hold" if attempts == 2 else "unneeded_hold")

    def test_ordinary_observations_omit_fixture_truth(self):
        self.assertEqual(hidden_leaks(self.env, n=2), [])

    def test_scripted_policy_in_each_family(self):
        for family in self.env.families["ordinary"]:
            with self.subTest(family=family):
                case = make_scenario(self.env, "ordinary", family, 0)
                record = play_episode(self.env, self.env.make_policies()["scripted"], case)
                self.assertTrue(record["resolved_correctly"])
                self.assertEqual(record["calls_used"], 2 if family in ("offline", "transient_read") else 1)
