import unittest
from unittest.mock import patch

from tools import firmware_replay as fw


class TestCompatibility(unittest.TestCase):
    def test_only_predeclared_transition_can_advance(self):
        events = fw.demo()["events"]
        self.assertEqual([r["reason"] for r in events],
                         ["profile_confirmed", "profile_updated", "unreviewed_change",
                          "unreviewed_change", "unreviewed_change", "identity_unconfirmed", "profile_confirmed"])
        self.assertEqual([r["held"] for r in events], [False, False, True, True, True, True, False])
        self.assertEqual([r["active"] for r in events], [vars(fw.START)] + 6 * [vars(fw.PATCH)])
        self.assertTrue(all(r["checks"] == list(fw.CONTROLS) for r in events if r["observed"]))

    def test_unknown_initial_version_is_never_accepted(self):
        twin = fw.CompatibilityTwin()
        for profile in (fw.PATCH, fw.Profile("1.2.10", "1.0.0"), fw.Profile("1.2.0", "1.0.1")):
            result = twin.observe(profile)
            self.assertEqual(result["reason"], "initial_pin_mismatch")
            self.assertTrue(result["held"])
            self.assertIsNone(twin.active)

    def test_bad_reply_cannot_change_the_pin(self):
        twin = fw.CompatibilityTwin()
        twin.observe(fw.START)
        for case in fw.CONTROLS[1:]:
            result = twin.observe(fw.PATCH, case)
            self.assertTrue(result["held"])
            self.assertEqual(result["checks"], [])
            self.assertIsNone(result["observed"])
            self.assertEqual(twin.active, fw.START)
        self.assertTrue(twin.observe(fw.Profile("1.2.1", "2.0.0"))["held"])

    def test_bad_parser_blocks_even_a_listed_upgrade(self):
        twin = fw.CompatibilityTwin()
        twin.observe(fw.START)
        original = fw.probe

        def accepts_wrong_unit(p, fault):
            return p if fault == "wrong_unit" else original(p, fault)

        with patch.object(fw, "probe", side_effect=accepts_wrong_unit):
            event = twin.observe(fw.PATCH)
        self.assertEqual(event["reason"], "regression_failed")
        self.assertNotIn("wrong_unit", event["checks"])
        self.assertTrue(twin.held)
        self.assertEqual(twin.active, fw.START)
