"""Conditional Q2 diagnostics. The two example frames are synthetic parser probes."""

import unittest
from unittest.mock import Mock

from core import ProtocolError, TransportTimeout
from drivers.readbacks import binding_for
from drivers.readbacks.quantos_panel import Panel, KEY, ROUTES

MODELS = ROUTES
GOOD = b"QRD 2 3 7 A 2\r\n"


def fixture(key, fault=False):
    port = Mock(is_open=True, baudrate=9600, bytesize=8, parity="N", stopbits=1, xonxoff=True,
                rtscts=False, dsrdtr=False, timeout=1, write_timeout=1, in_waiting=0)
    port.write.side_effect = len
    port.read_until.return_value = GOOD if not fault else b"QRD 2 3 7 A 3\r\n"
    handle = Panel(port, host_model="Quantos Q2", exclusive_idle_port=True)
    return handle, dict(host_confirmed_hall_id=key, approved_response=GOOD, expected_token=2)


class Q2Test(unittest.TestCase):
    def setUp(self):
        self.read = binding_for(KEY).operation

    def test_no_control_and_no_retry(self):
        for response in (GOOD, b"QRD 2 3 7 2\r\n"):
            panel, kw = fixture(KEY)
            port = panel._line
            port.read_until.return_value = kw["approved_response"] = response
            record = self.read(panel, **kw)
            self.assertTrue(record["panel_reference_match"])
            self.assertFalse(record["hardware_verified"])
            self.assertNotIn("QRD", str(record))
            with self.assertRaises(ProtocolError):
                self.read(panel, **kw)
            port.write.assert_called_once_with(b"QRD 2 3 7\r\n")
            port.read_until.assert_called_once_with(b"\r\n", size=64)
            self.assertEqual(len(port.method_calls), 2)

    def test_no_qb1_implicit_selection_or_invalid_reference(self):
        for model in ("QB1", "Quantos", "Q2", "Unknown"):
            with self.assertRaises(ValueError):
                Panel(None, host_model=model, exclusive_idle_port=True)
        for change in (dict(expected_token=True), dict(expected_token=3), dict(expected_token=99),
                       dict(host_confirmed_hall_id="unknown"), dict(approved_response=None),
                       dict(approved_response=b"QRD 2 3 8 A 2\r\n"), dict(approved_response=b"QRD 2 3 7 I 2\r\n"),
                       dict(approved_response=b"QRD 2 3 7 A 99\r\n", expected_token=99)):
            panel, kw = fixture(KEY)
            with self.assertRaises(ValueError):
                self.read(panel, **dict(kw, **change))
            panel._line.write.assert_not_called()

    def test_reject_unknown_flag_partial_stale_and_multiple(self):
        for response in (GOOD + GOOD, GOOD[:-1], b"QRD 2 3 7 B 2\r\n", b"QRD 2 3 7 2\r\n",
                         b"QRD 2 3 7 A 99\r\n", None, bytearray(GOOD)):
            panel, kw = fixture(KEY)
            panel._line.read_until.return_value = response
            with self.assertRaises(ProtocolError):
                self.read(panel, **kw)
        for key, value in (("xonxoff", False), ("in_waiting", 1), ("timeout", None), ("baudrate", 19200)):
            panel, kw = fixture(KEY)
            port = panel._line
            setattr(port, key, value)
            with self.assertRaises(ProtocolError):
                self.read(panel, **kw)
            port.write.assert_not_called()

    def test_io_faults(self):
        for failure in ("short", "empty", "timeout", "unavailable", "trailing"):
            panel, kw = fixture(KEY)
            port = panel._line
            if failure == "short":
                port.write.side_effect = lambda data: 0
            elif failure == "empty":
                port.read_until.return_value = b""
            elif failure == "timeout":
                port.read_until.side_effect = TimeoutError()
            elif failure == "unavailable":
                port.read_until.side_effect = OSError("private port")
            else:
                port.read_until.side_effect = lambda *a, **kw: setattr(port, "in_waiting", 1) or GOOD
            with self.assertRaises(TransportTimeout if failure in ("timeout", "empty") else ProtocolError):
                self.read(panel, **kw)
            port.write.assert_called_once()
