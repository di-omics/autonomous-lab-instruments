import unittest
from unittest.mock import Mock

from core import ProtocolError, TransportTimeout
from .driver import VirtualComTransport
from . import Bath, Backend, PROFILES, SCENARIOS, simulate, decide


class CirculatorTest(unittest.TestCase):
    def test_command_and_numeric_reply(self):
        link = Mock()
        link.read_until.return_value = b" -12.8 \r\n"
        self.assertEqual(Backend(link).temperature(), -12.8)
        link.write.assert_called_once_with(b"IN_PV_00\r")
        link.read_until.assert_called_once_with(b"\r\n", 1.0)

    def test_late_or_invalid_reply_cannot_be_reused(self):
        for frame in (b"NaN\r\n", b"2.0\r\n1\r\n", b"", b"1.2C\r\n", None):
            link = Mock()
            link.read_until.return_value = frame
            if frame is None:
                link.read_until.side_effect = TransportTimeout("late")
            backend = Backend(link)
            with self.assertRaises((ProtocolError, TransportTimeout)):
                backend.temperature()
            with self.assertRaises(ProtocolError):
                backend.temperature()
            self.assertEqual(link.write.call_count, 1)

    def test_twin_framing_and_time(self):
        bath = Bath()
        bath.reset({"offset": 3}, 17)
        self.assertEqual(bath.feed(b"IN_PV"), [])
        self.assertEqual(len(bath.feed(b"_00\rIN_PV_00\r")), 2)
        bath.advance(15)
        self.assertLess(bath.bath_temperature, 25)
        self.assertEqual(bath.feed(b"OUT_SP_00 50\r"), [])

    def test_probe_is_independent_of_reported_sensor_bias(self):
        p = PROFILES[0]
        nominal = simulate(p, "stable", 9)
        biased = simulate(p, "probe_bias", 9)
        self.assertEqual(decide(p, nominal), "accept")
        self.assertEqual(decide(p, biased), "hold")
        for fault, expected in SCENARIOS[p["family"]].items():
            self.assertEqual(decide(p, simulate(p, fault, 712)), expected)


    def test_virtual_com_mapping_partial_writes_and_deadlines(self):
        port = Mock(write_timeout=0.5, timeout=10, in_waiting=0)
        port.write.return_value = 9
        port.read_until.return_value = b"23.5\r\n"
        self.assertEqual(Backend(VirtualComTransport(port)).temperature(), 23.5)
        port.read_until.assert_called_once_with(expected=b"\r\n", size=32)
        self.assertEqual(port.timeout, 10)
        port.write.return_value = 2
        with self.assertRaises(ProtocolError):
            Backend(VirtualComTransport(port)).temperature()
        port.in_waiting = 1
        with self.assertRaises(ProtocolError):
            Backend(VirtualComTransport(port)).temperature()
        port.in_waiting = 0
        port.write.return_value = 9
        port.read_until.return_value = b"12.1"
        with self.assertRaises(TransportTimeout):
            Backend(VirtualComTransport(port)).temperature()
