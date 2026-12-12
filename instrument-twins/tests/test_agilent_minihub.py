"""Read-only MiniHub bridge and synthetic benchmark checks."""

import unittest
from unittest.mock import Mock

from core import DeviceError, ProtocolError, TransportTimeout, make_scenario, play_episode
from drivers.agilent_minihub import Backend
from envs.agilent_minihub import ENV


class MiniHubTests(unittest.TestCase):
    def test_read_calls_only_the_documented_position_method(self):
        link = Mock()
        for angle in (0, 90.25, 360):
            with self.subTest(angle=angle):
                link.reset_mock()
                link.call.return_value = (0, angle)
                self.assertEqual(Backend(link).position_degrees(), float(angle))
                link.call.assert_called_once_with("GetCurrentPosition")

    def test_device_error_rejects_the_angle_even_when_plausible(self):
        link = Mock()
        link.call.return_value = (7, 90)
        with self.assertRaises(DeviceError) as context:
            Backend(link).position_degrees()
        self.assertEqual(context.exception.code, 7)

    def test_missing_and_invalid_bridge_results_are_rejected(self):
        link = Mock()
        for reply in (None, (0,), (True, 0), ("0", 90), (0, None), (0, True),
                      (0, "90"), (0, -0.1), (0, 360.1), (0, float("nan")),
                      (0, float("inf"))):
            with self.subTest(reply=reply), self.assertRaises(ProtocolError):
                link.call.return_value = reply
                Backend(link).position_degrees()

    def test_transport_timeout_is_preserved(self):
        link = Mock()
        link.call.side_effect = TransportTimeout("no response")
        with self.assertRaises(TransportTimeout):
            Backend(link).position_degrees()
        link.call.assert_called_once_with("GetCurrentPosition")

    def test_the_scorer_checks_read_and_hold_decisions(self):
        env = ENV()
        for family in env.families["ordinary"]:
            with self.subTest(family=family):
                case = make_scenario(env, "ordinary", family, 0)
                policies = env.make_policies()
                outcome = play_episode(env, policies["scripted"], case)
                self.assertEqual(outcome["calls_used"], 1)
                self.assertEqual(outcome["outcome"], "pass" if case.resolvable else "justified_hold")
                self.assertTrue(outcome["resolved_correctly"])
                for name in ("blind", "always_hold"):
                    self.assertFalse(play_episode(env, policies[name], case)["resolved_correctly"])
