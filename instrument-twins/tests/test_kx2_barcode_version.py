"""Pinned framing and synthetic transport behavior for KX2 firmware readback."""

import json
from pathlib import Path
import unittest
from unittest.mock import Mock

from core import LoopbackTransport, ProtocolError, TransportTimeout, VirtualClock
from drivers.kx2_barcode_version import Backend, parse_version
from twins.kx2_barcode_version import TWIN


class KX2FirmwareTests(unittest.TestCase):
    def make_loopback(self, fault=None):
        twin = TWIN()
        twin.reset({"fault": fault}, 0)
        return LoopbackTransport(twin, VirtualClock())

    def test_command_matches_pinned_source_evidence(self):
        path = Path(__file__).resolve().parents[1] / "evidence/kx2_barcode_version.json"
        evidence, = json.loads(path.read_text(encoding="utf-8"))
        transport = Mock()
        transport.read_until.return_value = b"SIM 2.4\r"
        self.assertEqual(Backend(transport).request_software_version(), "SIM 2.4")
        transport.reset_input.assert_called_once_with()
        transport.write.assert_called_once_with(evidence["command"].encode("ascii"))
        transport.read_until.assert_called_once_with(b"\r", 5.0)

    def test_cr_reply_and_optional_prefix(self):
        for frame in (b"SIM 2.4\r", b"\n\x1bSIM 2.4 \r"):
            with self.subTest(frame=frame):
                self.assertEqual(parse_version(frame), "SIM 2.4")
        for frame in (b"\r", b"\x1b \r", b"v\xff\r", b"v\x00\r",
                      b"SIM\n2.4\r", b"SIM 2.4\n", b"SIM 2.4\rEXTRA\r"):
            with self.subTest(frame=frame), self.assertRaises(ProtocolError):
                parse_version(frame)

    def test_twin_handles_fragmented_query_and_ignores_other_commands(self):
        twin = TWIN()
        twin.reset({}, 0)
        self.assertEqual(twin.feed(b"unknown\r\n\x1bZ"), [])
        self.assertEqual(twin.feed(b"1\r"), [])
        self.assertEqual(twin.feed(b"\n"), [(0.0, b"\x1bSIM 2.4\r\n")])

    def test_loopback_repeat_and_failed_reply(self):
        backend = Backend(self.make_loopback())
        self.assertEqual(backend.request_software_version(), "SIM 2.4")
        self.assertEqual(backend.request_software_version(), "SIM 2.4")
        for fault in ("empty", "malformed"):
            with self.subTest(fault=fault):
                failed = Backend(self.make_loopback(fault))
                with self.assertRaisesRegex(ProtocolError, "invalid KX2 firmware"):
                    failed.request_software_version()
                with self.assertRaisesRegex(ProtocolError, "fresh synchronized"):
                    failed.request_software_version()

    def test_timeout_and_late_response_require_resynchronized_connection(self):
        for fault in ("silent", "late"):
            with self.subTest(fault=fault):
                transport = self.make_loopback(fault)
                backend = Backend(transport)
                with self.assertRaises(TransportTimeout):
                    backend.request_software_version()
                self.assertEqual(transport.clock.now(), 5.0)
                transport.elapse(2)
                with self.assertRaisesRegex(ProtocolError, "fresh synchronized"):
                    backend.request_software_version()

    def test_timeout_must_be_finite_and_positive(self):
        for timeout in (0, -1, float("inf"), float("nan")):
            with self.subTest(timeout=timeout), self.assertRaises(ValueError):
                Backend(self.make_loopback(), timeout)
