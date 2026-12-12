"""Check MICROSTAR query framing, parser, and synthetic outcomes."""

import json
from pathlib import Path
import unittest
from unittest.mock import Mock

from core import LoopbackTransport, ProtocolError, TransportTimeout, VirtualClock, make_scenario, play_episode
from drivers.ika_microstar_75_control import Backend, SPEED_QUERY
from envs.ika_microstar_75_control import ENV
from expansion.circulators.driver import VirtualComTransport
from twins.ika_microstar_75_control import TWIN


class MicrostarTests(unittest.TestCase):
    def test_documented_command_with_virtual_com_port(self):
        evidence_file = Path(__file__).resolve().parents[1] / "evidence" / "ika_microstar_75_control.json"
        expected = json.loads(evidence_file.read_text(encoding="utf-8"))[0]["command"].encode("ascii")
        port = Mock(write_timeout=0.5, timeout=5, in_waiting=0)
        port.write.side_effect = len
        port.read_until.return_value = b"412.0 4\r\n"
        self.assertEqual(Backend(VirtualComTransport(port)).speed(), {"rpm": 412})
        port.write.assert_called_once_with(expected)
        self.assertEqual(port.timeout, 5)

    def test_rejects_malformed_frames_and_invalidates_the_exchange(self):
        for frame in (b"7 1\r\n", b"300 rpm\r\n", b"-1\r\n", b"2500\r\n", b"0\n", b"0\r\n5\r\n", b"NaN\r\n"):
            with self.subTest(frame=frame):
                wire = Mock()
                wire.read_until.return_value = frame
                driver = Backend(wire)
                for _ in range(2):
                    with self.assertRaises(ProtocolError):
                        driver.speed()
                wire.write.assert_called_once_with(SPEED_QUERY)

    def test_late_numeric_reply_cannot_be_used_on_a_retry(self):
        twin = TWIN()
        twin.reset({"fault": "late"}, 0)
        wire = LoopbackTransport(twin, VirtualClock())
        driver = Backend(wire)
        with self.assertRaises(TransportTimeout):
            driver.speed()
        wire.elapse(1)
        with self.assertRaises(ProtocolError):
            driver.speed()

    def test_twin_fragmented_queries_and_read_only_scope(self):
        twin = TWIN()
        twin.reset({"rpm": 512}, 0)
        self.assertEqual(twin.feed(b"IN_PV_"), [])
        self.assertEqual(twin.feed(b"4 \r \nSTART_4 \r \n"), [(0.0, b"512 \r \n")])

    def test_scripted_policy_reports_or_holds_on_observed_reply(self):
        env = ENV()
        policy = env.make_policies()["scripted"]
        for split, families in env.families.items():
            for family in families:
                with self.subTest(split=split, family=family):
                    scenario = make_scenario(env, split, family, 0)
                    expected = "pass" if scenario.resolvable else "justified_hold"
                    self.assertEqual(play_episode(env, policy, scenario)["outcome"], expected)
