"""Synthetic passive frames only. No serial device, clock scheduling or output."""

from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from core import ProtocolError, TransportTimeout
from drivers.readbacks import freezone_monitor as m

MODELS = tuple(m.ROUTES)
_BASE = b"B<T= -27 V= 43   SF = 999 C=999 PG=9 >"
_REFERENCE = dict(reference_collector_c=-27, reference_vacuum_microbar=43)


def mirror(data=_BASE):
    return SimpleNamespace(port="receiver", is_open=True, in_waiting=0, timeout=0.3,
                           xonxoff=False, dsrdtr=False, rtscts=False, bytesize=8, parity="N",
                           baudrate=2400, stopbits=1, read=Mock(return_value=data))


def monitor(stream, **changes):
    args = dict(host_confirmed_hall_id=m.MODEL, product_code="7752021",
                isolated_mirror=True, expected_port="receiver", expected_suffix=b"")
    return m.BaseMonitor(stream, **dict(args, **changes))


def fixture(key, fault=False):
    if key != m.MODEL:
        raise ValueError("unknown model")
    return monitor(mirror(_BASE + b"x" if fault else _BASE)), dict(_REFERENCE)


def read(tap, **kwargs):
    return m.compare_base(tap, hall_id=m.MODEL, **dict(_REFERENCE, **kwargs))


class LegacyBase(unittest.TestCase):
    def test_one_way_single_window(self):
        for product in sorted(m._TYPES):
            for suffix in (b"", b"\r", b"\n", b"\r\n"):
                stream = mirror(_BASE + suffix)
                tap = monitor(stream, product_code=product, expected_suffix=suffix)
                report = read(tap)
                self.assertEqual(report, dict(hall_id=m.MODEL, hardware_verified=False, identity_source="host",
                                              base_display_match=True, freshness_verified=False))
                with self.assertRaises(ProtocolError):
                    read(tap)
                stream.read.assert_called_once_with(97)
                self.assertFalse(hasattr(stream, "write"))

    def test_require_exact_independent_values(self):
        for change in (dict(reference_collector_c=-26), dict(reference_vacuum_microbar=44)):
            with self.assertRaises(ProtocolError):
                read(monitor(mirror()), **change)
        for change in (dict(reference_collector_c=False), dict(reference_vacuum_microbar=999),
                       dict(reference_collector_c=-27.0), dict(reference_vacuum_microbar="43")):
            stream = mirror()
            with self.assertRaises(ValueError):
                read(monitor(stream), **change)
            stream.read.assert_not_called()

    def test_no_guessing_or_merging(self):
        for wrong in (_BASE[:-1], _BASE + b"\n", b"!" + _BASE, _BASE * 2, _BASE + b"Z",
                      _BASE.replace(b"999", b"899"), _BASE.replace(b"43", b"999"),
                      _BASE.replace(b"PG=9", b"PG=1"), _BASE.replace(b"-27", b"-027"),
                      _BASE.replace(b" ", b"\t"), _BASE.replace(b"V=", b"V=" + b" " * 97),
                      bytearray(_BASE), _BASE.decode("ascii")):
            with self.assertRaises(ProtocolError):
                read(monitor(mirror(wrong)))

    def test_no_probing_ambiguous_hosts(self):
        stream = mirror()
        for changes in (dict(host_confirmed_hall_id="unlisted"), dict(isolated_mirror=1),
                        dict(product_code="7752022"), dict(product_code=7752021),
                        dict(expected_port=" receiver"), dict(expected_suffix=b" >")):
            with self.assertRaises(ValueError):
                monitor(stream, **changes)
        for key, value in dict(baudrate=9600, parity="E", port="different", is_open=False,
                               in_waiting=2, xonxoff=True, timeout=None, stopbits=True).items():
            stream = mirror()
            setattr(stream, key, value)
            with self.assertRaises(ProtocolError):
                read(monitor(stream))
            stream.read.assert_not_called()

    def test_tainted_and_slow_streams(self):
        stream = mirror()
        def mixed(size):
            stream.in_waiting = 1
            return _BASE
        stream.read.side_effect = mixed
        with self.assertRaises(ProtocolError):
            read(monitor(stream))
        with patch.object(m, "monotonic", side_effect=[1.0, 3.1]), self.assertRaises(TransportTimeout):
            read(monitor(mirror()))
        tap = monitor(mirror(b""))
        with self.assertRaises(TransportTimeout):
            read(tap)
        with self.assertRaises(ProtocolError):
            read(tap)
        stream = mirror()
        stream.read.side_effect = OSError("private")
        with self.assertRaises(ProtocolError) as failure:
            read(monitor(stream))
        self.assertNotIn("private", str(failure.exception))
