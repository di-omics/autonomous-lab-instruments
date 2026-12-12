"""Source-framing, serial seam and scorer tests for Entris II."""

import json
from pathlib import Path
import unittest
from unittest.mock import Mock

from core import (
    DeviceError, LoopbackTransport, ProtocolError, TransportTimeout,
    VirtualClock, make_scenario, play_episode,
)
from drivers.sartorius_entris_ii import Backend
from envs.sartorius_entris_ii import ENV
from expansion.circulators.driver import VirtualComTransport
from twins.sartorius_entris_ii import TWIN


class EntrisIITests(unittest.TestCase):
    def test_vendor_example_and_print_command_via_serial_transport(self):
        path = Path(__file__).resolve().parents[1] / "evidence" / "sartorius_entris_ii.json"
        command = json.loads(path.read_text(encoding="utf-8"))[0]["command"].encode("ascii")
        port = Mock(in_waiting=0, timeout=10, write_timeout=0.5)
        port.write.side_effect = len
        port.read_until.return_value = b"+   123.56 g  \r\n"
        self.assertEqual(Backend(VirtualComTransport(port)).weight(), {"grams": 123.56})
        port.write.assert_called_once_with(command)
        port.read_until.assert_called_once_with(expected=b"\r\n", size=32)
        self.assertEqual(port.timeout, 10)

    def test_buffered_input_is_never_used_instead_of_a_fresh_reading(self):
        port = Mock(in_waiting=16, timeout=10, write_timeout=0.5)
        with self.assertRaises(ProtocolError):
            Backend(VirtualComTransport(port)).weight()
        port.write.assert_not_called()
        port.read_until.assert_not_called()

    def test_signed_identified_net_reading_and_device_status(self):
        link = Mock()
        link.read_until.side_effect = [b"N     -     0.10 g  \r\n", b"Stat       High     \r\n"]
        backend = Backend(link)
        self.assertEqual(backend.weight(), {"grams": -0.10})
        with self.assertRaises(DeviceError) as error:
            backend.weight()
        self.assertEqual(error.exception.code, "High")

    def test_incomplete_foreign_or_non_net_replies_fail(self):
        for frame in (
            b"+   123.56 mg \r\n", b"+   123.56    \r\n", b"+  NaN     g  \r\n",
            b"T     +   123.56 g  \r\n", b"+   123.56 g  \n", b"+   123.56 g  \r\n\r\n",
        ):
            with self.subTest(frame=frame):
                link = Mock()
                link.read_until.return_value = frame
                with self.assertRaises(ProtocolError):
                    Backend(link).weight()

    def test_late_reply_does_not_end_up_on_a_new_query(self):
        twin = TWIN()
        twin.reset({"fault": "late"}, 0)
        link = LoopbackTransport(twin, VirtualClock())
        backend = Backend(link)
        with self.assertRaises(TransportTimeout):
            backend.weight()
        link.elapse(1)
        with self.assertRaises(ProtocolError):
            backend.weight()

    def test_fragmented_read_request_and_unrecognized_command(self):
        twin = TWIN()
        twin.reset({"centigrams": 12356}, 0)
        self.assertEqual(twin.feed(b"\x1bP\r"), [])
        self.assertEqual(twin.feed(b"\n"), [(0.0, b"+   123.56 g  \r\n")])
        self.assertEqual(twin.feed(b"\x1bT\r\n"), [])

    def test_policy_reports_or_holds_based_on_the_observed_frame(self):
        env = ENV()
        for family in env.families["ordinary"]:
            with self.subTest(family=family):
                scenario = make_scenario(env, "ordinary", family, 0)
                policies = env.make_policies()
                result = play_episode(env, policies["scripted"], scenario)
                self.assertEqual(result["outcome"], "pass" if scenario.resolvable else "justified_hold")
                self.assertFalse(play_episode(env, policies["always_hold"], scenario)["resolved_correctly"])
