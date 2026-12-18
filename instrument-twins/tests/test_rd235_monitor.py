"""Fictional ten-digit test labels on receive-only doubles."""

from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from core import ProtocolError, TransportTimeout
from drivers.readbacks import rd235_monitor as m

MODELS = m.ROUTES
LABEL = "0012056804"
NAMES = ("side-request-copy", "side-reply-copy")


def streams():
    return tuple(SimpleNamespace(port=name, is_open=True, timeout=0.1, in_waiting=0, xonxoff=False,
                                 rtscts=False, dsrdtr=False, baudrate=9600, bytesize=7, parity="E", stopbits=1,
                                 read=Mock(return_value=raw))
                 for name, raw in zip(NAMES, (b"<t>\r\n", b"0012056804\r")))


def bind(ports, **changes):
    args = dict(host_confirmed_hall_id=m.MODEL, expected_ports=NAMES, isolated_pair=True, single_test_window=True)
    return m.SideReader(*ports, **dict(args, **changes))


def fixture(key, fault=False):
    if key != m.MODEL:
        raise ValueError("wrong fixture")
    ports = streams()
    if fault:
        ports[1].read.return_value = b"0012056805\r"
    return bind(ports), dict(expected_test_label=LABEL)


def read(reader, value=LABEL):
    return m.compare_label(reader, hall_id=m.MODEL, expected_test_label=value)


class SideLabel(unittest.TestCase):
    def test_one_match_preserves_leading_zeroes(self):
        ports = streams()
        reader = bind(ports)
        report = read(reader)
        self.assertTrue(report["test_label_match"])
        self.assertNotIn(LABEL, str(report))
        self.assertFalse(report["hardware_verified"])
        self.assertFalse(report["freshness_verified"])
        with self.assertRaises(ProtocolError):
            read(reader)
        ports[0].read.assert_called_once_with(5)
        ports[1].read.assert_called_once_with(12)
        self.assertTrue(all(not hasattr(s, "write") for s in ports))

    def test_never_extract_a_substring(self):
        for bad in (b"NOREAD\r", b"0012056804", b"0012056804\r\n", b"X0012056804\r",
                    b"0012056804\r3", b"0012056804\r0012056804\r", b"12056804\r", b"0012056805\r",
                    bytearray(b"0012056804\r")):
            ports = streams()
            ports[1].read.return_value = bad
            with self.assertRaises(ProtocolError):
                read(bind(ports))

    def test_independent_binding_and_preconditions(self):
        ports = streams()
        for change in (dict(host_confirmed_hall_id="micronic-dr710"), dict(single_test_window=1),
                       dict(isolated_pair=False), dict(expected_ports=("port", "PORT"))):
            with self.assertRaises(ValueError):
                bind(ports, **change)
        for invalid in (12056804, "0000000000", "1234", "1234567890\r", "123456789O", "１２３４５６７８９０"):
            with self.assertRaises(ValueError):
                read(bind(ports), invalid)
        ports[0].read.assert_not_called()

    def test_mixed_and_stale_frames(self):
        for side in (0, 1):
            for name, bad in (("in_waiting", 1), ("bytesize", 8), ("baudrate", 4800),
                              ("parity", "N"), ("stopbits", True), ("is_open", False)):
                ports = streams()
                setattr(ports[side], name, bad)
                with self.assertRaises(ProtocolError):
                    read(bind(ports))
                ports[0].read.assert_not_called()
            ports = streams()
            ports[side].read.return_value = b""
            reader = bind(ports)
            with self.assertRaises(TransportTimeout):
                read(reader)
            with self.assertRaises(ProtocolError):
                read(reader)
            ports[side].read.assert_called_once()
        with patch.object(m, "monotonic", side_effect=(0.0, 4.2)), self.assertRaises(TransportTimeout):
            read(bind(streams()))
        ports = streams()
        ports[0].read.return_value = b"wrong"
        with self.assertRaises(ProtocolError):
            read(bind(ports))
        ports[1].read.assert_not_called()
