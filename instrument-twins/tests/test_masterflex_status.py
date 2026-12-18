"""Passive line simulations only. No port discovery or device access."""

import itertools
import unittest
from unittest.mock import Mock

from core import ProtocolError, TransportTimeout
from drivers.readbacks import binding_for, masterflex_status as m

MODELS = m.ROUTES
read = binding_for(m.PUMP).operation


class Mirror:
    timeout = 0.5
    is_open = True
    xonxoff = rtscts = dsrdtr = False
    in_waiting = 0

    def __init__(self, data):
        self.read = Mock(return_value=data)
        self.write = Mock(side_effect=AssertionError("unexpected write"))


def monitor(port, address=7):
    return m.Monitor(port, host_confirmed_hall_id=m.PUMP, address=address, receive_only_mirror=True)


def fixture(key, fault=False):
    return monitor(Mirror(b"\x02P08I10010\r" if fault else b"\x02P07I10010\r")), {}


class Masterflex(unittest.TestCase):
    def test_flags_states_and_addresses(self):
        for address, bits, code in itertools.product((1, 7, 89), itertools.product((0, 1), repeat=3), range(1, 8)):
            port = Mirror(b"\x02P%02dI%d%d%d%d0\r" % (address, *bits, code))
            report = read(monitor(port, address))
            self.assertEqual((report["remote"], report["auxiliary_output"], report["auxiliary_closed"]),
                             tuple(map(bool, bits)))
            self.assertEqual(report["reported_state"], ("awaiting_instruction", "awaiting_start", "running",
                             "local_stop", "feedback_missing", "overload", "excess_feedback")[code-1])
            self.assertTrue(report["potentially_latched"])
            self.assertFalse(report["hardware_verified"])
            port.read.assert_called_once_with(11)
            port.write.assert_not_called()

    def test_reject_other_profiles_or_unsafe_sources(self):
        port = Mirror(None)
        for value in (True, 0, 90, 99, 1.0, "01"):
            with self.assertRaises(ValueError):
                monitor(port, value)
        for key, flag in (("cole-parmer-masterflex-l-s-07522-20", True), (m.PUMP, 1), (m.PUMP, False)):
            with self.assertRaises(ValueError):
                m.Monitor(port, host_confirmed_hall_id=key, receive_only_mirror=flag, address=1)
        for field, bad in (("timeout", 0), ("timeout", None), ("timeout", float("inf")),
                           ("in_waiting", 1), ("xonxoff", True), ("rtscts", True), ("dsrdtr", True)):
            setattr(port, field, bad)
            with self.assertRaises(ProtocolError):
                read(monitor(port))
            delattr(port, field)
        port.read.assert_not_called()

    def test_corrupt_frames_and_communication_faults(self):
        cases = [None, b"\x02P07I10010", b"\x02P00I10010\r", b"\x02P07I10080\r", b"\x02P07I10000\r",
                 b"\x02P07I20010\r", b"\x02P07I10010\r\n", b"\x06", b"\x02P07I10010\r"*2]
        cases += [b"\x02P07I1001%d\r" % n for n in range(1, 10)]
        for data in cases:
            with self.subTest(data=data), self.assertRaises(ProtocolError):
                read(monitor(Mirror(data)))

    def test_timeout_and_reuse(self):
        for exc in (None, TimeoutError()):
            port = Mirror(b"")
            port.read.side_effect = exc
            session = monitor(port)
            with self.assertRaises(TransportTimeout):
                read(session)
            with self.assertRaises(ProtocolError):
                read(session)
            port.read.assert_called_once_with(11)
            port.write.assert_not_called()

    def test_second_frame_is_ambiguous(self):
        port = Mirror(None)

        def receive(size):
            port.in_waiting = 11
            return b"\x02P07I10010\r"
        port.read.side_effect = receive
        with self.assertRaises(ProtocolError):
            read(monitor(port))
