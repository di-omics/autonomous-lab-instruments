"""In-memory panel replies only. Example identifiers are fictional."""

import unittest
from unittest.mock import Mock

from core import ProtocolError, TransportTimeout
from drivers.readbacks import binding_for
from drivers.readbacks.serial_panels import HEI, SIGMA, ROUTES, Session

MODELS = ROUTES
REV = ("4.012", "1.5")
UPDATE = ("4.013", "1.5")


def fixture(key, fault=False, *, observed=REV, pinned=REV, edition="86-4"):
    args = dict(host_confirmed_hall_id=key)
    if key == HEI:
        args.update(expected_variant="Ultimate Control", expected_serial="MCU-20002",
                    expected_software=pinned[0], expected_hardware=pinned[1], manual_edition=edition)
        sw, hw = ("SW", "HW") if edition == "86-4" else ("sw", "hw")
        board = "MCU-20003" if fault else "MCU-20002"
        reply = f"Hei-VAP, {sw}({observed[0]}), {hw}(Ultimate Control;{observed[1]};{board})\r\n".encode()
    else:
        reply = b"1\r\nSIGMA>" if not fault else b"1\r\nSIGMA other>"
    line = Mock(is_open=True, timeout=1.0, write_timeout=0.5, in_waiting=0, bytesize=8, parity="N",
                stopbits=1, baudrate=115200 if key == HEI else 9600, xonxoff=False, rtscts=False, dsrdtr=False)
    line.write.side_effect = len
    line.read_until.return_value = reply
    return Session(line, host_confirmed_hall_id=key, idle_and_exclusive=True, no_active_watchdog=True), args


def read(session, args):
    return binding_for(args["host_confirmed_hall_id"]).operation(session, **args)


class Panels(unittest.TestCase):
    def test_exact_request_and_one_shot(self):
        for key, cmd, end, size in ((HEI, b"IDENT\r\n", b"\r\n", 256), (SIGMA, b"status\r\n", b">", 10)):
            handle, args = fixture(key)
            port = handle._line
            report = read(handle, args)
            self.assertFalse(report["hardware_verified"])
            with self.assertRaises(ProtocolError):
                read(handle, args)
            port.write.assert_called_once_with(cmd)
            port.read_until.assert_called_once_with(end, size=size)
            self.assertEqual(len(port.method_calls), 2)

    def test_sigma_preserves_an_error_code_without_inferring_readiness(self):
        for code in range(4):
            handle, args = fixture(SIGMA)
            handle._line.read_until.return_value = f"{code}\r\nSIGMA>".encode()
            self.assertEqual(read(handle, args), dict(hall_id=SIGMA, identity_source="host",
                                                      reported_status=str(code), hardware_verified=False))
        for frame in (b"0\r\n", b"01\r\nSIGMA>", b"4\r\nSIGMA>", b"1\n\rSIGMA>", b"1\r\nSIGMA>\n",
                      b"1\r\nSIGMA>>", b"status\r\n1\r\nSIGMA>", b"CNF\r\nSIGMA>", "1\r\nSIGMA>"):
            handle, args = fixture(SIGMA)
            handle._line.read_until.return_value = frame
            with self.assertRaises(ProtocolError):
                read(handle, args)

    def test_hei_edition_and_all_fields_must_match(self):
        for edition, other in (("86-3", "86-4"), ("86-4", "86-3")):
            handle, args = fixture(HEI, edition=edition)
            result = read(handle, args)
            self.assertTrue(result["serial_match"])
            self.assertNotIn("MCU", str(result))
            for wrong in (dict(expected_variant="Expert"), dict(expected_serial="MCU-20003"),
                          dict(expected_hardware="1.05"), dict(expected_software="4.013"),
                          dict(manual_edition=other)):
                handle, args = fixture(HEI, edition=edition)
                with self.assertRaises(ProtocolError):
                    read(handle, dict(args, **wrong))
        for altered in (dict(expected_variant="Unknown"), dict(expected_serial="none"),
                        dict(expected_software="1.0)"), dict(expected_hardware="0"),
                        dict(manual_edition="AUTO"), dict(expected_serial="ABC\r\n")):
            handle, args = fixture(HEI)
            with self.assertRaises(ValueError):
                read(handle, dict(args, **altered))
            handle._line.write.assert_not_called()

    def test_exclusivity_and_transport(self):
        for key in MODELS:
            for exclusive, quiet in ((False, True), (True, False), (True, 1)):
                with self.assertRaises(ValueError):
                    Session(None, host_confirmed_hall_id=key, idle_and_exclusive=exclusive, no_active_watchdog=quiet)
            other = HEI if key == SIGMA else SIGMA
            handle, _ = fixture(key)
            with self.assertRaises(ValueError):
                read(handle, fixture(other)[1])
            handle._line.write.assert_not_called()
            for prop, value in (("is_open", False), ("timeout", None), ("timeout", True), ("write_timeout", 0),
                                ("in_waiting", 1), ("xonxoff", True), ("parity", "O"), ("baudrate", 300)):
                handle, args = fixture(key)
                port = handle._line
                setattr(port, prop, value)
                with self.assertRaises(ProtocolError):
                    read(handle, args)
                port.write.assert_not_called()

    def test_partial_failure_timeout_and_stale_data(self):
        for key in MODELS:
            for fault in ("short", "empty", "read_timeout", "os_error", "trailing"):
                handle, args = fixture(key)
                port = handle._line
                if fault == "short":
                    port.write.side_effect = lambda data: len(data) - 1
                if fault == "empty":
                    port.read_until.return_value = b""
                if fault == "read_timeout":
                    port.read_until.side_effect = TimeoutError()
                if fault == "os_error":
                    port.read_until.side_effect = OSError("private")
                if fault == "trailing":
                    port.read_until.side_effect = lambda *a, **kw: (
                        setattr(port, "in_waiting", 1) or port.read_until.return_value)
                with self.assertRaises(TransportTimeout if fault in ("empty", "read_timeout") else ProtocolError):
                    read(handle, args)
                with self.assertRaises(ProtocolError):
                    read(handle, args)
                port.write.assert_called_once()
                if fault == "short":
                    port.read_until.assert_not_called()
