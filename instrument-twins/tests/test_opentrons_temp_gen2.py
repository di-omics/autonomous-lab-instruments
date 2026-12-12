"""Check Gen2 framing, readback and faults without using a physical module."""

import json
from pathlib import Path
import unittest
from unittest.mock import Mock

from core import LoopbackTransport, ProtocolError, TransportTimeout, VirtualClock, make_scenario, play_episode
from drivers.opentrons_temp_gen2 import ACK, Backend, QUERY
from envs.opentrons_temp_gen2 import ENV
from expansion.circulators.driver import VirtualComTransport
from twins.opentrons_temp_gen2 import TWIN


class TempDeckTests(unittest.TestCase):
    def test_usb_command_and_firmware_shaped_frame(self):
        evidence_file = Path(__file__).resolve().parents[1] / "evidence" / "opentrons_temp_gen2.json"
        expected = json.loads(evidence_file.read_text(encoding="utf-8"))[0]["command"].encode("ascii")
        port = Mock(write_timeout=0.4, timeout=7, in_waiting=0)
        port.write.side_effect = len
        port.read_until.side_effect = [b"T:none C:21.378\r\n" + ACK, b"T:25.000 C:23.320\r\n" + ACK]
        driver = Backend(VirtualComTransport(port))
        self.assertEqual(driver.temperature(), {"current_c": 21.378, "target_c": None})
        self.assertEqual(driver.temperature(), {"current_c": 23.320, "target_c": 25.0})
        self.assertEqual([call.args for call in port.write.call_args_list], [(expected,), (expected,)])
        port.read_until.assert_called_with(expected=ACK, size=32)
        self.assertEqual(port.timeout, 7)

    def test_invalid_reply_poisoning_prevents_a_stale_retry(self):
        for line in (
            b"T:none C:nan\r\n", b"C:23.0\r\n", b"T:none C:24.0 C:25.0\r\n",
            b"WARNING\r\nT:none C:24.0\r\n", b"T:none C:-999.0\r\n",
        ):
            with self.subTest(line=line):
                transport = Mock()
                transport.read_until.return_value = line + ACK
                driver = Backend(transport)
                for _ in range(2):
                    with self.assertRaises(ProtocolError):
                        driver.temperature()
                transport.write.assert_called_once_with(QUERY)

    def test_unsolicited_data_stops_before_writing(self):
        port = Mock(write_timeout=0.4, timeout=7, in_waiting=2)
        driver = Backend(VirtualComTransport(port))
        with self.assertRaises(ProtocolError):
            driver.temperature()
        port.write.assert_not_called()

    def test_late_and_incomplete_replies_never_complete_a_retry(self):
        for fault in ("late", "incomplete_ack"):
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

    def test_fragmented_query_and_read_only_scope(self):
        twin = TWIN()
        twin.reset({"current_mc": 21425}, 0)
        self.assertEqual(twin.feed(b"M105 \r\n"), [])
        self.assertEqual(twin.feed(b"\r\nM18\r\n\r\n"), [(0.0, b"T:none C:21.425\r\n" + ACK)])

    def test_scripted_reference_reports_or_holds(self):
        env = ENV()
        for split, families in env.families.items():
            for family in families:
                with self.subTest(split=split, family=family):
                    scenario = make_scenario(env, split, family, 0)
                    expected = "pass" if scenario.resolvable else "justified_hold"
                    record = play_episode(env, env.make_policies()["scripted"], scenario)
                    self.assertEqual(record["outcome"], expected)
