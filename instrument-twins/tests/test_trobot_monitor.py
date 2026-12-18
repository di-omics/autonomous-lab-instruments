"""Synthetic, receive-only TRobot observations. The fake port has no write function."""
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock
import unittest

from core import ProtocolError, TransportTimeout
from drivers.readbacks import trobot_monitor as tr

MODELS = (tr.MODEL,)
OLD = ("02.01tr", "01.00.00.02")
NEW = ("02.02tr", "01.00.00.03")


class Tap:
    is_open = True
    xonxoff = rtscts = dsrdtr = False
    in_waiting = 0
    timeout = 0.5

    def __init__(self, raw):
        self.read = Mock(return_value=raw)


def record(version=OLD, fault=False):
    serial = "7654321" if fault else "0012345"
    return (f"A 'Biometra'\rB 'TRobot'\rC '{version[0]}'\rD '{serial}'\rE '{version[1]}'\r").encode()


def fixture(key, fault=False, version=OLD, pinned=OLD):
    handle = tr.Mirror(Tap(record(version, fault)), host_confirmed_hall_id=key,
                       receive_only=True, info_window_confirmed=True)
    return handle, dict(expected_software=pinned[0], expected_protocol=pinned[1],
                        expected_software_serial="0012345")


def observe(handle, args):
    return tr.read_identity(handle, hall_id=tr.MODEL, **args)


class ReceiveOnly(unittest.TestCase):
    def test_profiles_and_padding(self):
        for version in (OLD, NEW):
            for spaces in (b"", b"    "):
                h, args = fixture(tr.MODEL, version=version, pinned=version)
                port = h._port
                port.read.return_value = record(version).replace(b"TRobot", b"TRobot" + spaces)
                info = observe(h, args)
                self.assertEqual((info["software_version"], info["api_version"]), version)
                self.assertTrue(info["software_serial_match"])
                self.assertFalse(info["hardware_verified"])
                self.assertNotIn("0012345", str(info))
                with self.assertRaises(ProtocolError):
                    observe(h, args)
                port.read.assert_called_once_with(96)

    def test_no_guessing_between_menus_or_profiles(self):
        good = record()
        for raw in (good[13:], good[:-1], good + good, b"x" + good, good + b"x",
                    good.replace(b"TRobot", b"TRobot II"), good.replace(b"Biometra", b"Different"),
                    good.replace(b"D ", b"A "), good.replace(b"\r", b"\n"),
                    good.replace(b"0012345", b"12345"), good.replace(b"tr'", b"Tr'"),
                    good.replace(b"\rC ", b"\r!001\rC "), bytearray(good), None,
                    record(NEW), record((OLD[0], NEW[1])), record((NEW[0], OLD[1])), record(fault=True)):
            h, args = fixture(tr.MODEL)
            h._port.read.return_value = raw
            with self.subTest(raw=raw), self.assertRaises(ProtocolError):
                observe(h, args)

    def test_invalid_setup_never_reads(self):
        for field, bad in (("expected_software", "00.00tr"), ("expected_software_serial", "0000000"),
                           ("expected_protocol", "1.2.3.4"), ("expected_software", "01.02")):
            h, args = fixture(tr.MODEL)
            args[field] = bad
            with self.assertRaises(ValueError):
                observe(h, args)
            h._port.read.assert_not_called()
        for key, mirror, window in (("other", True, True), (tr.MODEL, 1, True), (tr.MODEL, True, False)):
            with self.assertRaises(ValueError):
                tr.Mirror(Tap(record()), host_confirmed_hall_id=key,
                          receive_only=mirror, info_window_confirmed=window)

    def test_blocked_and_ambiguous_streams(self):
        for field, val in (("is_open", False), ("in_waiting", 1), ("timeout", float("inf")),
                           ("timeout", 0), ("xonxoff", True), ("rtscts", True), ("dsrdtr", True)):
            h, args = fixture(tr.MODEL)
            port = h._port
            setattr(port, field, val)
            with self.assertRaises(ProtocolError):
                observe(h, args)
            port.read.assert_not_called()
        h, args = fixture(tr.MODEL)
        port = h._port

        def trailing(size):
            port.in_waiting = 1
            return record()

        port.read.side_effect = trailing
        with self.assertRaises(ProtocolError):
            observe(h, args)

    def test_timeout_consumes_window(self):
        for response in (b"", TimeoutError(), TransportTimeout(), OSError("private")):
            h, args = fixture(tr.MODEL)
            port = h._port
            port.read.side_effect = [response]
            with self.assertRaises(ProtocolError if type(response) is OSError else TransportTimeout):
                observe(h, args)
            with self.assertRaises(ProtocolError):
                observe(h, args)
            port.read.assert_called_once()

    def test_two_consumers_cannot_share_one_receipt(self):
        h, args = fixture(tr.MODEL)
        port = h._port
        with ThreadPoolExecutor(max_workers=2) as pool:
            attempts = [pool.submit(observe, h, args) for _ in range(2)]
        self.assertEqual(sum(a.exception() is None for a in attempts), 1)
        self.assertEqual(sum(isinstance(a.exception(), ProtocolError) for a in attempts), 1)
        port.read.assert_called_once()
