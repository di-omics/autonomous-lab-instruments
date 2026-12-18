import unittest
from unittest.mock import patch

from .backends import BackendRegistry
from .session import INITIAL, PATCH, HOST, HOST_PATCH, _status
from tools.check_sessions import RECEIPT, build


class SessionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registry = BackendRegistry()
        cls.key = "cephla-squid"

    def test_every_id(self):
        data, summary = build(self.registry)
        self.assertEqual(RECEIPT.read_bytes(), data.encode())
        self.assertEqual(summary["sessions"], 775)
        self.assertEqual(summary["classes"], 52)

    def test_held_and_cross_session(self):
        a, b = (self.registry.session(self.key) for _ in range(2))
        with self.assertRaises(RuntimeError):
            a.do("status")
        old = a.sample()
        b.sample()
        self.assertTrue(b.observe(old)["held"])
        self.assertFalse(a.observe(old)["held"])
        self.assertTrue(a.observe(old)["held"])
        self.assertFalse(a.refresh()["held"])
        with self.assertRaises(ValueError):
            self.registry.session("invalid-id")

    def test_passive(self):
        twin = self.registry.session("opentrons-magnetic-block-gen1")
        self.assertEqual(twin.active, HOST)
        self.assertTrue(twin.refresh(PATCH)["held"])
        self.assertFalse(twin.refresh(HOST_PATCH)["held"])
        self.assertEqual(twin.active.firmware, "")

    def test_reject_failed_regression(self):
        s = self.registry.session(self.key)
        with patch("fleet.session._regression", return_value=False):
            self.assertEqual(s.refresh(PATCH)["reason"], "regression_failed")
        self.assertEqual(s.active, INITIAL)
        self.assertTrue(s.held)

    def test_no_replay_or_profile_change_mid_episode(self):
        s = self.registry.session(self.key)
        s.refresh()
        s.do("bring")
        self.assertEqual(s.refresh(PATCH)["reason"], "episode_in_progress")
        self.assertFalse(s.refresh()["held"])
        self.assertTrue(s.do("return")["ok"])

    def test_corrupt_or_wrong_state(self):
        s = self.registry.session(self.key)
        for field, value in (("run", False), ("ok", 1), ("ready", False), ("running", "no")):
            reply = s.sample()
            reply["payload"][field] = value
            self.assertTrue(s.observe(reply)["held"])
        self.assertTrue(s.observe(dict(s.sample(), seq=True))["held"])

    def test_decoder_failure_after_start_cannot_activate_patch(self):
        twin = self.registry.session(self.key)

        def corrupt(profile, world):
            return {} if world.run else _status(profile, world)

        with patch("fleet.session._status", side_effect=corrupt):
            self.assertEqual(twin.refresh(PATCH)["reason"], "regression_failed")
        self.assertEqual(twin.active, INITIAL)
        self.assertTrue(twin.held)

    def test_runtime_error_stops_subsequent_steps(self):
        for fault in (ValueError, TimeoutError):
            twin = self.registry.session(self.key)
            twin.refresh()
            with patch("fleet.session._status", side_effect=fault):
                with self.assertRaises(fault):
                    twin.do("status")
            with self.assertRaises(RuntimeError):
                twin.do("bring")
            self.assertTrue(twin.events[-1]["held"])
