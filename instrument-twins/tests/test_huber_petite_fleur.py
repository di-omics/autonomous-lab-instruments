"""Huber manual fixture, wire faults and observable grading."""

import json
from pathlib import Path
import unittest
from unittest.mock import Mock

from core import (DeviceError, LoopbackTransport, ProtocolError, TransportTimeout,
                  VirtualClock, make_scenario)
from core import play_episode
from drivers.huber_petite_fleur import Backend, parse_temperature
from envs.huber_petite_fleur import ENV
from twins.huber_petite_fleur import TWIN


class PetiteFleurTests(unittest.TestCase):
    def test_exact_manual_reply_and_query(self):
        data = Path(__file__).resolve().parents[1] / "evidence/huber_petite_fleur.json"
        sample, = json.loads(data.read_text(encoding="utf-8"))
        transport = Mock()
        transport.read.return_value = sample["reply"].encode("ascii")
        self.assertEqual(Backend(transport).temperature(), 41.12)
        transport.write.assert_called_once_with(sample["command"].encode("ascii"))
        transport.read.assert_called_once_with(10, 1.0)

    def test_signed_reply_and_unusable_values(self):
        self.assertEqual(parse_temperature(b"{S01FE70\r\n"), -4.0)
        for frame in (b"{S017FFF\r\n", b"{S01C504\r\n"):
            with self.subTest(frame=frame), self.assertRaises(DeviceError):
                parse_temperature(frame)
        for frame in (b"{S0209C4\r\n", b"{M0109C4\r\n", b"{S0109C4\n",
                      b"{S01BEEF\r\n", b"{S018000\r\n", b"{S0100GG\r\n"):
            with self.subTest(frame=frame), self.assertRaises(ProtocolError):
                parse_temperature(frame)

    def test_twin_accepts_fragmented_read_and_ignores_other_commands(self):
        twin = TWIN()
        twin.reset({"temperature_centi": -400}, 3)
        self.assertEqual(twin.feed(b"{M01**"), [])
        self.assertEqual(twin.feed(b"**\r"), [])
        self.assertEqual(twin.feed(b"\n"), [(0.0, b"{S01FE70\r\n")])
        self.assertEqual(twin.feed(b"{M01ABCD\r\n{M02****\r\n"), [])

    def test_late_reply_requires_new_connection(self):
        twin = TWIN()
        twin.reset({"fault": "late"}, 3)
        wire = LoopbackTransport(twin, VirtualClock())
        driver = Backend(wire)
        with self.assertRaises(TransportTimeout):
            driver.temperature()
        wire.elapse(1)
        with self.assertRaises(ProtocolError):
            driver.temperature()

    def test_grading_uses_the_observed_report_or_an_observed_error(self):
        env = ENV()
        for family in env.families["ordinary"]:
            with self.subTest(family=family):
                case = make_scenario(env, "ordinary", family, 0)
                records = {name: play_episode(env, policy, case)
                           for name, policy in env.make_policies().items()}
                self.assertTrue(records["scripted"]["resolved_correctly"])
                self.assertEqual(records["scripted"]["calls_used"], 1)
                self.assertFalse(records["always_hold"]["resolved_correctly"])
                expected = "pass" if case.resolvable else "justified_hold"
                self.assertEqual(records["scripted"]["outcome"], expected)
