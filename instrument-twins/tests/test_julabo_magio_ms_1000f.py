"""Synthetic command and receipt checks for MAGIO MS-1000F."""

import json
from pathlib import Path
import unittest
from unittest.mock import Mock, call

from core import LoopbackTransport, ProtocolError, TransportTimeout, VirtualClock, make_scenario, play_episode
from drivers.julabo_magio_ms_1000f import Backend
from envs.julabo_magio_ms_1000f import ENV
from expansion.circulators.driver import VirtualComTransport
from twins.julabo_magio_ms_1000f import TWIN


class MagioTests(unittest.TestCase):
    def test_commands_and_crlf_framing_on_serial_transport(self):
        path = Path(__file__).resolve().parents[1] / "evidence" / "julabo_magio_ms_1000f.json"
        evidence = {row["id"]: row for row in json.loads(path.read_text(encoding="utf-8"))}
        port = Mock(write_timeout=0.5, timeout=10, in_waiting=0)
        port.write.side_effect = len
        port.read_until.side_effect = [b"1\r\n", b" 72.6 \r\n"]
        reading = Backend(VirtualComTransport(port)).temperature()
        self.assertEqual(reading, {"value": 72.6, "unit": "F"})
        queries = ("configured_temperature_unit_query", "actual_temperature_query")
        self.assertEqual(port.write.call_args_list, [call(evidence[key]["command"].encode("ascii")) for key in queries])
        self.assertEqual(port.read_until.call_args_list, [call(expected=b"\r\n", size=32)] * 2)
        self.assertEqual(port.timeout, 10)

    def test_invalid_unit_never_starts_temperature_query(self):
        link = Mock()
        link.read_until.return_value = b"2\r\n"
        backend = Backend(link)
        with self.assertRaises(ProtocolError):
            backend.temperature()
        with self.assertRaises(ProtocolError):
            backend.temperature()
        link.write.assert_called_once_with(b"IN_SP_11\r")

    def test_numeric_and_frame_validation(self):
        for value in (b"NaN\r\n", b"20.1\n", b"20.1C\r\n", b"20.1\r\n1\r\n", b"\xff\r\n"):
            with self.subTest(value=value):
                link = Mock()
                link.read_until.side_effect = [b"0\r\n", value]
                with self.assertRaises(ProtocolError):
                    Backend(link).temperature()

    def test_twin_accepts_fragments_and_has_no_control_commands(self):
        twin = TWIN()
        twin.reset({"unit": "C", "temperature_centi": 2155}, 0)
        self.assertEqual(twin.feed(b"IN_SP_"), [])
        self.assertEqual(twin.feed(b"11\rIN_PV_00\r"), [(0.0, b"0\r\n"), (0.0, b"21.55\r\n")])
        self.assertEqual(twin.feed(b"OUT_SP_00 20\r"), [])

    def test_late_reply_is_never_reused_as_the_other_query(self):
        for fault in ("late_unit", "late_temp"):
            with self.subTest(fault=fault):
                twin = TWIN()
                twin.reset({"fault": fault}, 0)
                wire = LoopbackTransport(twin, VirtualClock())
                driver = Backend(wire)
                with self.assertRaises(TransportTimeout):
                    driver.temperature()
                wire.elapse(1)
                with self.assertRaises(ProtocolError):
                    driver.temperature()

    def test_success_and_hold_follow_observed_wire_data(self):
        env = ENV()
        for family in env.families["ordinary"]:
            with self.subTest(family=family):
                case = make_scenario(env, "ordinary", family, 0)
                policies = env.make_policies()
                record = play_episode(env, policies["scripted"], case)
                self.assertEqual(record["outcome"], "pass" if case.resolvable else "justified_hold")
                self.assertFalse(play_episode(env, policies["always_hold"], case)["resolved_correctly"])
