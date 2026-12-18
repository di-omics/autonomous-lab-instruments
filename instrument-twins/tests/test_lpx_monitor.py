"""One-way in-memory serial mirrors for the LPX 220. Never open a physical port."""

from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from core import ProtocolError, TransportTimeout
from drivers.readbacks import lpx_monitor as monitor


MODELS = monitor.ROUTES
PORTS = ("source-view", "return-view")


def channels():
    return tuple(SimpleNamespace(port=name, read=Mock(return_value=reply), is_open=True, in_waiting=0,
                                 xonxoff=False, rtscts=False, dsrdtr=False, timeout=0.25)
                 for name, reply in zip(PORTS, (b"RD 1915\r", b"1\r\n")))


def tap(streams, **change):
    params = dict(host_confirmed_hall_id=monitor.MODEL, variant="LPX 220", expected_ports=PORTS,
                  framing_verified=True, isolated_pair=True)
    return monitor.Tap(*streams, **dict(params, **change))


def fixture(key, fault=False):
    if key != monitor.MODEL:
        raise ValueError("wrong selection")
    pair = channels()
    if fault:
        pair[1].read.return_value = b"E1\r\n"
    return tap(pair), {}


def read(handle):
    return monitor.read_flag(handle, hall_id=monitor.MODEL)


class LPXTest(unittest.TestCase):
    def test_both_bits_without_a_readiness_or_motion_claim(self):
        for expected in (False, True):
            pair = channels()
            pair[1].read.return_value = b"1\r\n" if expected else b"0\r\n"
            handle = tap(pair)
            observed = read(handle)
            self.assertIs(observed["controller_bit"], expected)
            self.assertFalse(observed["hardware_verified"])
            self.assertNotIn("ready", observed)
            with self.assertRaises(ProtocolError):
                read(handle)
            pair[0].read.assert_called_once_with(8)
            pair[1].read.assert_called_once_with(4)

    def test_reject_other_variants_or_shared_handles(self):
        pair = channels()
        for item in (dict(variant="LPX 44"), dict(variant="LPX 440"), dict(isolated_pair=1),
                     dict(framing_verified=False), dict(expected_ports=("S", "s"))):
            with self.assertRaises(ValueError):
                tap(pair, **item)
        with self.assertRaises(ValueError):
            tap((pair[0], pair[0]))
        with self.assertRaises(ValueError):
            monitor.read_flag(tap(pair), hall_id="liconic-stx220")
        for stream in pair:
            stream.read.assert_not_called()

    def test_bad_request_error_reply_partial_and_extra_bytes(self):
        for side, raw in [(0, b"RD 1814\r"), (0, b"RD 1915"), (1, b"1"), (1, b"1\n"),
                          (1, b"1\r\n\r"), (1, b"E1\r\n"), (1, b"2\r\n"), (1, "1\r\n")]:
            pair = channels()
            pair[side].read.return_value = raw
            handle = tap(pair)
            for _ in range(2):
                with self.assertRaises(ProtocolError):
                    read(handle)
            self.assertEqual(pair[1].read.call_count, side)

    def test_queued_unbounded_or_changed_lines_are_rejected(self):
        for side in (0, 1):
            for field, value in (("in_waiting", 1), ("timeout", float("nan")), ("timeout", 3),
                                 ("port", "other"), ("is_open", False), ("xonxoff", True)):
                pair = channels()
                setattr(pair[side], field, value)
                with self.assertRaises(ProtocolError):
                    read(tap(pair))
                pair[0].read.assert_not_called()
            pair = channels()
            def extra(_):
                pair[side].in_waiting = 1
                return b"1\r\n"
            pair[1].read.side_effect = extra
            with self.assertRaises(ProtocolError):
                read(tap(pair))

    def test_timeout_and_disconnect_do_not_retry(self):
        for side in (0, 1):
            for exc, wanted in [(OSError(), ProtocolError), (TimeoutError(), TransportTimeout)]:
                pair = channels()
                pair[side].read.side_effect = exc
                handle = tap(pair)
                with self.assertRaises(wanted):
                    read(handle)
                with self.assertRaises(ProtocolError):
                    read(handle)
                self.assertEqual(pair[side].read.call_count, 1)
        with patch.object(monitor, "monotonic", side_effect=(0.0, 4.5)), self.assertRaises(TransportTimeout):
            read(tap(channels()))
