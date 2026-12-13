"""Harvard version-response fixtures. No port opened and no physical commands sent."""

import unittest
from unittest.mock import Mock, call

from core import ProtocolError, TransportTimeout
from drivers.readbacks.harvard_identity import PHD, ELITE, MODELS, Session, read_status


_SHORT = {PHD: b"\nPHD Ultra 3.2.1\r\n:", ELITE: b"\n 11 Elite  4.3.2.1\r\n:"}
_VERSION = {PHD: b"3.2.1", ELITE: b"4.3.2.1"}


def _long(key):
    return (b"\nFirmware:      v" + _VERSION[key] + b"\r\nPump address:  0\r"
            b"\nSerial number: C012345\r\nDevice ID: 12345678\r\n:")


def _port(*replies):
    handle = Mock(spec_set=["read_until", "write", "in_waiting", "timeout", "write_timeout", "xonxoff"])
    handle.in_waiting = 0
    handle.timeout = handle.write_timeout = 1
    handle.xonxoff = False
    handle.read_until.side_effect = replies
    handle.write.side_effect = len
    return handle


def _session(handle, key):
    return Session(handle, host_confirmed_hall_id=key, idle_address_zero=True)


def fixture(hall_id, fault=False):
    reply = _long(hall_id)
    if fault:
        reply = reply.replace(b"C012345", b"C012346")
    return _session(_port(_SHORT[hall_id], reply), hall_id), {"expected_serial": "C012345"}


class IdentityTests(unittest.TestCase):
    def test_queries_and_receipts(self):
        for key in MODELS:
            port = _port(_SHORT[key], _long(key))
            session = _session(port, key)
            receipt = read_status(session, hall_id=key, expected_serial="C012345")
            self.assertEqual(receipt, {"hall_id": key, "firmware": _VERSION[key].decode(),
                                       "serial_match": True, "readback": "version_and_serial",
                                       "hardware_verified": False})
            with self.assertRaises(ProtocolError):
                read_status(session, hall_id=key, expected_serial="C012345")
            self.assertEqual(port.method_calls,
                             [call.write(b"ver\r"), call.read_until(b"\n:", size=192),
                              call.write(b"version\r"), call.read_until(b"\n:", size=192)])

    def test_bad_model_or_frame_prevents_second_query(self):
        for key, other in ((PHD, ELITE), (ELITE, PHD)):
            good = _SHORT[key]
            for bad in (_SHORT[other], good[:-1], good[:-1]+b">", good+b"\x11", good*2, b"ver\r"+good,
                        good.replace(_VERSION[key], _VERSION[other]), good.replace(b"\n", b"\n01:"),
                        b"\n" + b"A"*193 + b"\n:", None, "PHD Ultra"):
                with self.subTest(key=key, bad=bad):
                    port = _port(bad)
                    with self.assertRaises(ProtocolError):
                        read_status(_session(port, key), hall_id=key, expected_serial="C012345")
                    port.write.assert_called_once_with(b"ver\r")

    def test_full_version_must_agree(self):
        for key in MODELS:
            good = _long(key)
            for bad in (good.replace(b"C012345", b"C012346"), good.replace(b" 0\r", b" 1\r"),
                        good.replace(_VERSION[key], b"9.9.9"), good.replace(b"Device ID", b"Serial number"),
                        good[:-1], good+b"\n:", good.replace(b"\r\n", b"\n")):
                with self.assertRaises(ProtocolError):
                    read_status(_session(_port(_SHORT[key], bad), key), hall_id=key, expected_serial="C012345")

    def test_reject_stale_or_unconfirmed_unit(self):
        port = _port()
        session = _session(port, PHD)
        for key, serial in ((ELITE, "C012345"), (PHD, "C000000"), (PHD, "C12345"), (PHD, "unknown"),
                            (PHD, None), (PHD, "C012345\n"), ("not-a-model", "C012345")):
            with self.assertRaises(ValueError):
                read_status(session, hall_id=key, expected_serial=serial)
        with self.assertRaises(ValueError):
            Session(port, host_confirmed_hall_id=PHD, idle_address_zero=1)
        port.in_waiting = 3
        with self.assertRaises(ProtocolError):
            read_status(session, hall_id=PHD, expected_serial="C012345")
        port.write.assert_not_called()

    def test_transport_failures_are_terminal(self):
        for reply, exc in ((b"", TransportTimeout), (TimeoutError(), TransportTimeout), (OSError(), ProtocolError)):
            port = _port(reply)
            session = _session(port, ELITE)
            with self.assertRaises(exc):
                read_status(session, hall_id=ELITE, expected_serial="C012345")
            with self.assertRaises(ProtocolError):
                read_status(session, hall_id=ELITE, expected_serial="C012345")
            port.write.assert_called_once()
        port = _port()
        port.write.side_effect = [1]
        with self.assertRaises(ProtocolError):
            read_status(_session(port, PHD), hall_id=PHD, expected_serial="C012345")
        port.read_until.assert_not_called()
        for attr, value in (("timeout", None), ("write_timeout", 0), ("timeout", float("nan")), ("xonxoff", True)):
            port = _port()
            setattr(port, attr, value)
            with self.assertRaises(ValueError):
                _session(port, PHD)
