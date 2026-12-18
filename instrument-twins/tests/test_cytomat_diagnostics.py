"""Synthetic diagnostic frames. The double cannot send, reconfigure or acknowledge."""
from unittest import TestCase
from unittest.mock import Mock

from core import ProtocolError, TransportTimeout
from drivers.readbacks.cytomat_diagnostics import DiagnosticMirror, HALL, read_diagnostic

MODELS = (HALL,)
WORDS = (0x0405, 0x0203, 0xabcd, 0, 0x1981)
# Includes embedded delimiter bytes in the fixed-width payload.
BODY = b"\x02\x9a\x04\x05\x02\x03\xab\xcd\x00\x00\x19\x81"
FRAME = BODY + bytes([0xff ^ 0x9a ^ 4 ^ 5 ^ 2 ^ 3 ^ 0xab ^ 0xcd ^ 0x19 ^ 0x81, 3])


def fixture(key, fault=False):
    port = Mock(spec_set=["in_waiting", "is_open", "timeout", "read", "xonxoff", "rtscts", "dsrdtr"])
    port.timeout = 0.1
    port.is_open = True
    port.in_waiting = 0
    port.xonxoff = port.dsrdtr = port.rtscts = False
    port.read.return_value = FRAME[:-2] + b"\x10\x03" if fault else FRAME
    return DiagnosticMirror(port, host_confirmed_hall_id=key, isolated_receive_only=True,
                            diagnostic_window=True), dict(expected_words=WORDS)


class Diagnostics(TestCase):
    def test_report_is_consumed_once(self):
        handle, args = fixture(HALL)
        port = handle._port
        self.assertEqual(read_diagnostic(handle, hall_id=HALL, **args), dict(
            hall_id=HALL, identity_source="host", hardware_verified=False,
            freshness_verified=False, error_frame_match=True))
        with self.assertRaises(ProtocolError):
            read_diagnostic(handle, hall_id=HALL, **args)
        port.read.assert_called_once_with(15)

    def test_incomplete_or_ambiguous(self):
        corrupt = [FRAME[:i] + bytes([v ^ 1]) + FRAME[i + 1:] for i, v in enumerate(FRAME)]
        for raw in corrupt + [None, b"\x15", FRAME[:-1], FRAME + b"\x02", FRAME * 2, bytearray(FRAME)]:
            handle, args = fixture(HALL)
            handle._port.read.return_value = raw
            with self.assertRaises(ProtocolError):
                read_diagnostic(handle, hall_id=HALL, **args)
        for raw in (b"", TimeoutError("private")):
            handle, args = fixture(HALL)
            handle._port.read.side_effect = [raw]
            with self.assertRaises(TransportTimeout):
                read_diagnostic(handle, hall_id=HALL, **args)

    def test_invalid_pin_or_dirty_stream(self):
        for words in (WORDS[:-1], WORDS + (1,), (True,) + WORDS[1:], (65536,) + WORDS[1:]):
            handle, _ = fixture(HALL)
            with self.assertRaises(ValueError):
                read_diagnostic(handle, hall_id=HALL, expected_words=words)
            handle._port.read.assert_not_called()
        for key, value in (("timeout", None), ("in_waiting", 1), ("is_open", False), ("xonxoff", True)):
            handle, args = fixture(HALL)
            port = handle._port
            setattr(port, key, value)
            with self.assertRaises(ProtocolError):
                read_diagnostic(handle, hall_id=HALL, **args)
            port.read.assert_not_called()
        handle, _ = fixture(HALL)
        with self.assertRaises(ProtocolError):
            read_diagnostic(handle, hall_id=HALL, expected_words=WORDS[::-1])
