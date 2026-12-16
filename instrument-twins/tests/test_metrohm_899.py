"""Protocol conformance fixtures from 8.899.8001EN §§9.8 to 9.8.1 and synthetic faults."""

import json
from pathlib import Path
import unittest
from unittest.mock import Mock

from core import LoopbackTransport, ProtocolError, TransportTimeout, VirtualClock
from drivers.metrohm_899 import Backend, parse_status
from twins.metrohm_899 import TWIN


class StatusTests(unittest.TestCase):
    def test_manual_examples_on_an_independent_transport(self):
        evidence_path = Path(__file__).resolve().parents[1] / "evidence" / "metrohm_899.json"
        examples = json.loads(evidence_path.read_text())
        expected = [
            ("Ready", "0"), ("Busy", "0"), ("Hold", "0"), ("Cond", "0"), ("Busy", "012-111")
        ]
        self.assertEqual(len(examples), len(expected))
        for row, (state, message) in zip(examples, expected):
            with self.subTest(state=state, message=message):
                link = Mock()
                link.read_until.return_value = row["reply"].encode("ascii")
                self.assertEqual(Backend(link).get_status(), {"state": state, "message": message})
                link.write.assert_called_once_with(b"$D\r\n")
                link.read_until.assert_called_once_with(b"\r\n", 1.0)
                self.assertEqual(row["command"], "$D\r\n")

    def test_invalid_frames(self):
        for reply in (b"Ready;0\n", b"Ready;\r\n", b"Unknown;0\r\n", b"Busy;DA\r\n",
                      b"Busy;0;1\r\n", b"Ready;0\r\nBusy;0\r\n", b"\xff;0\r\n"):
            with self.subTest(reply=reply), self.assertRaises(ProtocolError):
                parse_status(reply)

    def test_twin_frames_and_fragments(self):
        twin = TWIN()
        twin.reset({"state": "Busy", "message": "012-111"}, 12)
        self.assertEqual(twin.feed(b"$D\r"), [])
        self.assertEqual(twin.feed(b"\n$D\r\n"), [(0.0, b"Busy;012-111\r\n")] * 2)
        self.assertEqual(twin.hidden()["status_queries"], 2)
        self.assertEqual(twin.feed(b"UNKNOWN\r\n"), [])
        self.assertEqual(twin.hidden()["status_queries"], 2)

    def test_read_only_loopback_and_synthetic_faults(self):
        twin = TWIN()
        twin.reset({"state": "Hold", "faults": ["timeout", "malformed", "ok"]}, 2)
        clock = VirtualClock()
        link = LoopbackTransport(twin, clock)
        backend = Backend(link)
        with self.assertRaises(TransportTimeout):
            backend.get_status()
        self.assertEqual(clock.now(), 1.0)
        with self.assertRaises(ProtocolError):
            backend.get_status()
        for _ in range(2):
            self.assertEqual(backend.get_status(), {"state": "Hold", "message": "0"})
        self.assertEqual(twin.hidden(), {"state": "Hold", "message": "0", "status_queries": 4})
        twin.reset({"offline": True}, 3)
        for _ in range(2):
            with self.assertRaises(TransportTimeout):
                backend.get_status()
        twin.reset({}, 4)
        self.assertEqual(backend.get_status(), {"state": "Ready", "message": "0"})

    def test_invalid_scenario_rejected(self):
        for params in ({"state": "Wrong"}, {"message": "42?"}, {"message": "-"},
                       {"faults": ["other"]}, {"offline": "false"}):
            with self.subTest(params=params), self.assertRaises(ValueError):
                TWIN().reset(params, 0)
