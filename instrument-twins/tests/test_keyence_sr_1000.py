"""SR-1000 manual-based frames and synthetic wire faults."""

import unittest
from unittest.mock import Mock

from core import DeviceError, LoopbackTransport, ProtocolError, TransportTimeout, VirtualClock
from drivers.keyence_sr_1000 import Backend
from twins.keyence_sr_1000 import TWIN


class SR1000Tests(unittest.TestCase):
    def test_documented_framings(self):
        # Version strings are fixtures. Command and reply layouts follow §§12-1 and 12-2.
        cases = (
            ("cr", b"KEYENCE\r", b"OK,KEYENCE,SR-1000,2.01\r", b"\r"),
            ("crlf", b"KEYENCE\r\n", b"OK,KEYENCE,SR-1000,2.01\r", b"\r"),
            ("stx_etx", b"\x02KEYENCE\x03", b"\x02OK,KEYENCE,SR-1000,2.01\x03", b"\x03"),
        )
        for framing, request, reply, terminator in cases:
            with self.subTest(framing=framing):
                transport = Mock()
                transport.read_until.return_value = reply
                self.assertEqual(Backend(transport, framing=framing).firmware_version(), "2.01")
                transport.reset_input.assert_called_once_with()
                transport.write.assert_called_once_with(request)
                transport.read_until.assert_called_once_with(terminator, 1.0)
                twin = TWIN()
                twin.reset({"framing": framing, "version": "2.01"}, 0)
                self.assertEqual(Backend(LoopbackTransport(twin, VirtualClock()),
                                         framing=framing).firmware_version(), "2.01")

    def test_rejection_preserves_device_error_code(self):
        twin = TWIN()
        twin.reset({"fault": "rejected"}, 0)
        driver = Backend(LoopbackTransport(twin, VirtualClock()))
        for _ in range(2):
            with self.assertRaises(DeviceError) as error:
                driver.firmware_version()
            self.assertEqual(error.exception.code, "20")

    def test_bad_reply_fails_closed(self):
        for reply in (
            b"OK,KEYENCE,SR-2000,2.01\r", b"OK,SOMETHING,SR-1000,2.01\r",
            b"OK,KEYENCE,SR-1000,\r", b"OK,KEYENCE,SR-1000, \r",
            b"OK,KEYENCE,SR-1000,2.01,extra\r", b"OK,KEYENCE,SR-1000,\xff\r",
            b"ER,OTHER,20\r", b"OK,KEYENCE,SR-1000,2.01\n",
        ):
            with self.subTest(reply=reply):
                transport = Mock()
                transport.read_until.return_value = reply
                driver = Backend(transport)
                with self.assertRaises(ProtocolError):
                    driver.firmware_version()
                with self.assertRaises(ProtocolError):
                    driver.firmware_version()
                transport.write.assert_called_once_with(b"KEYENCE\r")

    def test_silence_and_late_reply_require_fresh_connection(self):
        for fault in ("silent", "late"):
            with self.subTest(fault=fault):
                twin = TWIN()
                twin.reset({"fault": fault}, 0)
                transport = LoopbackTransport(twin, VirtualClock())
                driver = Backend(transport)
                with self.assertRaises(TransportTimeout):
                    driver.firmware_version()
                transport.elapse(2)
                with self.assertRaises(ProtocolError):
                    driver.firmware_version()

    def test_twin_accepts_fragmented_query_and_ignores_other_requests(self):
        twin = TWIN()
        twin.reset({}, 0)
        self.assertEqual(twin.feed(b"KEY"), [])
        self.assertEqual(twin.feed(b"ENCE"), [])
        self.assertEqual(twin.feed(b"\r"), [(0.0, b"OK,KEYENCE,SR-1000,1.23.00\r")])
        self.assertEqual(twin.feed(b"UNRECOGNIZED\r"), [])
