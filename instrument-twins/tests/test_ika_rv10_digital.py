"""Offline tests for the RV 10 digital V-C speed readback."""

import json
from pathlib import Path
import unittest
from unittest.mock import Mock

from core import LoopbackTransport, ProtocolError, TransportTimeout, VirtualClock
from drivers.ika_rv10_digital import Backend, MODEL, SPEED_QUERY
from expansion.circulators.driver import VirtualComTransport
from twins.ika_rv10_digital import TWIN


class Rv10DigitalTests(unittest.TestCase):
    def loopback(self, **scenario):
        twin = TWIN()
        twin.reset(scenario, 0)
        return LoopbackTransport(twin, VirtualClock())

    def test_documented_query_and_pinned_parser_shapes(self):
        source = Path(__file__).resolve().parents[1] / "evidence" / "ika_rv10_digital.json"
        command = json.loads(source.read_text(encoding="utf-8"))[0]["command"].encode("ascii")
        port = Mock(write_timeout=0.5, timeout=5.0, in_waiting=0)
        port.write.side_effect = len
        port.read_until.return_value = b"280 4\r\n"

        self.assertEqual(Backend(VirtualComTransport(port), model=MODEL).speed(), {"rpm": 280})
        port.write.assert_called_once_with(command)
        port.read_until.assert_called_once_with(expected=b"\n", size=32)
        self.assertEqual(port.timeout, 5.0)

    def test_loopback_reports_stopped_and_running_values(self):
        for scenario, rpm in (({}, 0), ({"rpm": 5.5}, 5.5), ({"rpm": 120, "reply_style": "channel"}, 120)):
            with self.subTest(scenario=scenario):
                backend = Backend(self.loopback(**scenario), model=MODEL)
                self.assertEqual(backend.speed(), {"rpm": rpm})
                self.assertEqual(backend.speed(), {"rpm": rpm})

    def test_rejects_other_rv_10_models_before_touching_transport(self):
        for model in ("RV 10", "RV 10 control", "RV 10 basic", "RV 10 digital V"):
            with self.subTest(model=model):
                wire = Mock()
                with self.assertRaises(ValueError):
                    Backend(wire, model=model)
                self.assertEqual(wire.mock_calls, [])

    def test_malformed_replies_invalidate_the_exchange(self):
        frames = (b"120 2\r\n", b"281\r\n", b"-1\r\n", b"1e2\r\n", b"120 rpm\r\n",
                  b"120\n", b"120\r\n0\r\n", b"\xff\r\n", b" " * 80 + b"120\r\n")
        for frame in frames:
            with self.subTest(frame=frame):
                wire = Mock()
                wire.read_until.return_value = frame
                backend = Backend(wire, model=MODEL)
                with self.assertRaises(ProtocolError):
                    backend.speed()
                with self.assertRaises(ProtocolError):
                    backend.speed()
                wire.write.assert_called_once_with(SPEED_QUERY)

    def test_missing_and_truncated_replies_timeout(self):
        for fault in ("missing", "truncated"):
            with self.subTest(fault=fault):
                backend = Backend(self.loopback(fault=fault), model=MODEL)
                with self.assertRaises(TransportTimeout):
                    backend.speed()

    def test_late_reply_cannot_be_used_in_a_retry(self):
        wire = self.loopback(fault="late", rpm=120)
        backend = Backend(wire, model=MODEL)
        with self.assertRaises(TransportTimeout):
            backend.speed()
        wire.elapse(1.0)
        with self.assertRaises(ProtocolError):
            backend.speed()

    def test_twin_handles_fragmented_frames_and_stays_silent_on_other_commands(self):
        twin = TWIN()
        twin.reset({"rpm": 120}, 0)
        self.assertEqual(twin.feed(b"IN_PV_4 "), [])
        self.assertEqual(twin.feed(b"\r \nOUT_SP_4 7 \r \n"), [(0.0, b"120 \r \n")])
