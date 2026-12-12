"""KEYENCE BL-1300 manual framing and failure controls."""

import unittest
from unittest.mock import Mock

from core import LoopbackTransport, ProtocolError, TransportTimeout, VirtualClock
from drivers.keyence_bl_1300 import Backend
from twins.keyence_bl_1300 import TWIN


class BL1300Tests(unittest.TestCase):
    def test_documented_history_requests_and_replies(self):
        counts = {"verification_ok": 0, "verification_ng": 2, "read_errors": 1, "trigger_inputs": 65_535}
        cases = (
            ("cr", b"NUM\r", b"OK/NG/ERR/TIMING = 0/2/1/65535\r", b"\r"),
            ("crlf", b"NUM\r\n", b"OK/NG/ERR/TIMING = 0/2/1/65535\r", b"\r"),
            ("stx_etx", b"\x02NUM\x03", b"\x02OK/NG/ERR/TIMING = 0/2/1/65535\x03", b"\x03"),
        )
        for framing, request, reply, terminator in cases:
            with self.subTest(framing=framing):
                transport = Mock()
                transport.read_until.return_value = reply
                self.assertEqual(Backend(transport, framing=framing).history(), counts)
                transport.reset_input.assert_called_once_with()
                transport.write.assert_called_once_with(request)
                transport.read_until.assert_called_once_with(terminator, 1.0)
                twin = TWIN()
                twin.reset({"framing": framing, "counts": [0, 2, 1, 65_535]}, 0)
                backend = Backend(LoopbackTransport(twin, VirtualClock()), framing=framing)
                self.assertEqual(backend.history(), counts)
                self.assertEqual(backend.history(), counts)
                self.assertEqual(twin.hidden(), counts)

    def test_unexpected_frames_fail_without_retry(self):
        for reply in (
            b"OK/NG/ERR/TIMING = 1/2/3/65536\r",
            b"OK/NG/ERR/TIMING = 1/2/3\r",
            b"OK/NG/ERR/TIMING = 1/2/3/4/5\r",
            b"OK/NG/ERR/TIMING = 1/-2/3/4\r",
            b"OK/NG/ERR/TIMING = 1/2/\xb3/4\r",
            b"UNRELATED = 1/2/3/4\r",
            b"OK/NG/ERR/TIMING = 1/2/3/4\n",
            b"\x02OK/NG/ERR/TIMING = 1/2/3/4\x03",
        ):
            with self.subTest(reply=reply):
                transport = Mock()
                transport.read_until.return_value = reply
                backend = Backend(transport)
                with self.assertRaises(ProtocolError):
                    backend.history()
                with self.assertRaises(ProtocolError):
                    backend.history()
                transport.write.assert_called_once_with(b"NUM\r")

    def test_missing_and_late_frames_require_resynchronization(self):
        for fault in ("silent", "late"):
            with self.subTest(fault=fault):
                twin = TWIN()
                twin.reset({"fault": fault}, 0)
                line = LoopbackTransport(twin, VirtualClock())
                backend = Backend(line)
                with self.assertRaises(TransportTimeout):
                    backend.history()
                line.elapse(2)
                with self.assertRaises(ProtocolError):
                    backend.history()

    def test_wire_twin_waits_for_complete_command(self):
        twin = TWIN()
        twin.reset({}, 0)
        self.assertEqual(twin.feed(b"NU"), [])
        self.assertEqual(twin.feed(b"M"), [])
        self.assertEqual(twin.feed(b"\r"), [(0.0, b"OK/NG/ERR/TIMING = 12/3/1/16\r")])
        self.assertEqual(twin.feed(b"UNKNOWN\r"), [])
