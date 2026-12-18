"""Fictitious high-speed accessory replies. No host or station access."""

from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from core import ProtocolError, TransportTimeout
from drivers.readbacks import bravo_monitor as b

MODELS = b.ROUTES
NAMES = ("aux-request-copy", "aux-response-copy")
TEST_ID = "03.14"
REV, NEW = "1.00", "1.01"


def packet(values):
    return bytes([*values, sum(values) & 255])


def pair(request=bytes.fromhex("61 23 00 00 00 84"), reply=None):
    if reply is None:
        reply = packet([0x61, 0x23, 0x20, 3, 14])
    return tuple(SimpleNamespace(port=name, is_open=True, timeout=0.1, in_waiting=0, xonxoff=False,
                                 rtscts=False, dsrdtr=False, baudrate=9600, bytesize=8, parity="N", stopbits=1,
                                 read=Mock(return_value=value))
                 for name, value in zip(NAMES, (request, reply)))


def bound(lines, **changes):
    args = dict(host_confirmed_hall_id=b.MODEL, article="G5431B", option="001",
                installed_component="Teleshake 1536", profile_confirmed=True,
                isolated_pair=True, expected_ports=NAMES)
    return b.StationMonitor(*lines, **dict(args, **changes))


def read(station, expected=TEST_ID):
    return b.read_component(station, hall_id=b.MODEL, expected_identifier=expected)


def equipment(lines, **changes):
    args = dict(host_confirmed_hall_id=b.VAC, station="G5432B", pump="G5498B #027",
                controller="CVC 3000", profile_confirmed=True, isolated_pair=True, expected_ports=NAMES)
    return b.ControllerMonitor(*lines, **dict(args, **changes))


def mirrors(raw):
    lines = pair(b"IN_VER\r\n", raw)
    for stream in lines:
        stream.baudrate = 19200
    return lines


def vacuum(fault=False, *, observed=REV, pinned=REV):
    prefix = b"CVC 2000 V" if fault else b"CVC 3000 V"
    return equipment(mirrors(prefix + observed.encode() + b"\r\n")), dict(expected_version=pinned)


def fixture(key, fault=False):
    if key == b.VAC:
        return vacuum(fault)
    if key != b.MODEL:
        raise ValueError("unknown accessory")
    frame = packet([0x61, 0x23, 0x20, 3, 24 if fault else 14])
    return bound(pair(reply=frame)), dict(expected_identifier=TEST_ID)


class BravoTests(unittest.TestCase):
    def test_version_from_the_existing_twin(self):
        from twins.vacuubrand_cvc3000 import TWIN
        twin = TWIN()
        twin.reset({"command_set": 3}, 1)
        (_, data), = twin.feed(b"IN_VER\r\n")
        lines = mirrors(data)
        result = b.read_controller(equipment(lines), hall_id=b.VAC, expected_version=REV)
        self.assertEqual(result["device_version"], REV)
        self.assertFalse(result["hardware_verified"])
        self.assertTrue(all(not hasattr(line, "write") for line in lines))
        lines[0].read.assert_called_once_with(8)
        lines[1].read.assert_called_once_with(17)
        twin.reset({}, 1)
        self.assertEqual(list(twin.feed(b"IN_VER\r\n")), [])

    def test_excludes_other_pumps_or_incomplete_evidence(self):
        for kw in (dict(station="G5432B #001"), dict(controller="VACUU SELECT"),
                   dict(pump="ME4C"), dict(profile_confirmed=False), dict(host_confirmed_hall_id=b.MODEL)):
            lines = mirrors(b"CVC 3000 V1.00\r\n")
            with self.assertRaises(ValueError):
                equipment(lines, **kw)
            lines[0].read.assert_not_called()
        for value in (b"CVC 3000 V1.01\r\n", b"CVC 3000 V1.00\n", b"CVC 3000 V1.00\r\n ",
                      b"CVC 2000 V1.00\r\n"):
            with self.assertRaises(ProtocolError):
                b.read_controller(equipment(mirrors(value)), hall_id=b.VAC, expected_version=REV)
        with self.assertRaises(TransportTimeout):
            b.read_controller(equipment(mirrors(b"")), hall_id=b.VAC, expected_version=REV)

    def test_one_passive_reply(self):
        for article in ("G5431B", "G5431H"):
            lines = pair()
            tap = bound(lines, article=article)
            report = read(tap)
            self.assertIs(report["component_identifier_match"], True)
            self.assertIs(report["hardware_verified"], False)
            self.assertNotIn(TEST_ID, repr(report))
            with self.assertRaises(ProtocolError):
                read(tap)
            lines[0].read.assert_called_once_with(6)
            lines[1].read.assert_called_once_with(7)
            self.assertTrue(all(not hasattr(line, "write") for line in lines))

    def test_standard_and_unconfirmed_controllers_never_read(self):
        for kw in (dict(article="G5498B"), dict(option=""), dict(option=1),
                   dict(installed_component="Teleshake"), dict(profile_confirmed=1),
                   dict(isolated_pair=False), dict(host_confirmed_hall_id="thermo-scientific-teleshake-1536")):
            lines = pair()
            with self.assertRaises(ValueError):
                bound(lines, **kw)
            for line in lines:
                line.read.assert_not_called()
        lines = pair()
        tap = bound(lines)
        for bad in ("00.00", "3.14", "03:14", "03.256", "03.014", "03.١٤", 3.14, None):
            with self.assertRaises(ValueError):
                read(tap, bad)
        lines[0].read.assert_not_called()

    def test_incomplete_wrong_address_or_unsuitable_reply(self):
        good = [0x61, 0x23, 0x20, 3, 14]
        for index, value in ((0, 0x60), (0, 0x71), (0, 0xE1), (1, 0x32), (2, 0x21),
                             (2, 0x22), (2, 0x24), (2, 0x30), (3, 14), (4, 0)):
            reply = list(good)
            reply[index] = value
            with self.assertRaises(ProtocolError):
                read(bound(pair(reply=packet(reply))))
        for reply in (bytes(good), bytes(good + [0]), packet(good) + b" "):
            with self.assertRaises(ProtocolError):
                read(bound(pair(reply=reply)))
        lines = pair(request=packet([0x60, 0x23, 0, 0, 0]))
        with self.assertRaises(ProtocolError):
            read(bound(lines))
        lines[1].read.assert_not_called()

    def test_missing_and_unbound_mirrors(self):
        for index in (0, 1):
            lines = pair()
            lines[index].read.return_value = b""
            tap = bound(lines)
            with self.assertRaises(TransportTimeout):
                read(tap)
            with self.assertRaises(ProtocolError):
                read(tap)
            lines = pair()
            lines[index].parity = "E"
            with self.assertRaises(ProtocolError):
                read(bound(lines))
            lines[0].read.assert_not_called()
