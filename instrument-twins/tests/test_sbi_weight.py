"""Offline SBI weight checks against a simulated balance port."""

import unittest

from core import CommandRejected, DeviceError, ProtocolError, TransportTimeout
from drivers.readbacks.sbi_weight import MODELS, PRINT, Session, grams, read_weight


class Port:
    """A balance in on-demand SBI mode. It answers ESC P and records everything it is sent."""

    timeout = write_timeout = 1.0

    def __init__(self, reply, waiting=0):
        self.reply, self.in_waiting, self.sent = reply, waiting, []

    def write(self, data):
        self.sent.append(data)
        if isinstance(self.reply, Exception):
            raise self.reply

    def read_until(self, terminator):
        assert terminator == b"\n"
        return self.reply if self.sent == [PRINT] else b""


def record(text="  100.0012", unit="g  ", code="N     "):
    return (code + "+" + text[-9:] + " " + unit).encode() + b"\r\n"


def session(key, reply, *, waiting=0, **options):
    port = Port(reply, waiting)
    settings = dict(host_confirmed_hall_id=key, with_header=True, stable_output=True, automatic_output_off=True,
                    tare_after_print_off=True)
    settings.update(options)
    return Session(port, **settings), port


def fixture(key, fault=False):
    return session(key, b"N     + garbled\r\n" if fault else record())[0], {}


class BalanceReads(unittest.TestCase):
    def test_each_balance_sends_one_print_request(self):
        for key in MODELS:
            with self.subTest(key=key):
                handle, port = session(key, record())
                report = read_weight(handle, hall_id=key)
                self.assertAlmostEqual(report["net_grams"], 100.0012)
                self.assertEqual(port.sent, [PRINT])
                self.assertIs(report["hardware_verified"], False)
                with self.assertRaises(ProtocolError):
                    read_weight(handle, hall_id=key)
                self.assertEqual(port.sent, [PRINT])

    def test_record_without_a_header_is_not_called_net(self):
        key = "sartorius-secura-224-1s"
        report = read_weight(session(key, b"+   123.56 g  \r\n", with_header=False)[0], hall_id=key)
        self.assertEqual((report["displayed_grams"], "net_grams" in report), (123.56, False))

    def test_printed_manual_layouts(self):
        for frame, header, value in ((b"+   123.56 g  \r\n", False, 123.56), (b"   111.255 g  \r\n", False, 111.255),
                                     (b"-     0.50 mg \r\n", False, -0.0005), (b"N     +   123.56 g  \r\n", True, 123.56),
                                     (b"N     +   123,56 g  \r\n", True, 123.56)):
            with self.subTest(frame=frame):
                self.assertAlmostEqual(grams(frame, with_header=header, capacity_g=220), value)

    def test_status_unsettled_and_malformed_records(self):
        for text in ("High", "Low", "--", "Cal. Ext.", "Err 054"):
            with self.subTest(text=text), self.assertRaises(DeviceError):
                grams(("Stat  " + text.center(14)).encode() + b"\r\n", with_header=True, capacity_g=220)
        with self.assertRaises(CommandRejected):
            grams(record(unit="   "), with_header=True, capacity_g=220)
        for frame in (b"", None, record()[:-1], record()[6:], record(code="Qnt   "), record(unit="pcs"),
                      record("  1 0.001"), record(" 9000.000"), record().replace(b"+", b"*"), b"\xff" * 20 + b"\r\n"):
            with self.subTest(frame=frame), self.assertRaises(ProtocolError):
                grams(frame, with_header=True, capacity_g=220)

    def test_failed_exchange_spends_the_session(self):
        key = "sartorius-cubis-ii-mca225s"
        for reply, waiting, kind in ((b"", 0, TransportTimeout), (TimeoutError(), 0, TransportTimeout),
                                     (OSError(), 0, ProtocolError), (record(), 3, ProtocolError)):
            handle, port = session(key, reply, waiting=waiting)
            with self.subTest(kind=kind, waiting=waiting), self.assertRaises(kind):
                read_weight(handle, hall_id=key)
            with self.assertRaises(ProtocolError):
                read_weight(handle, hall_id=key)
            self.assertEqual(len(port.sent), 0 if waiting else 1)

    def test_host_configuration_is_required(self):
        key = "sartorius-secura-224-1s"
        for options in (dict(stable_output=False), dict(automatic_output_off=None), dict(with_header=1),
                        dict(tare_after_print_off=False),
                        dict(host_confirmed_hall_id="sartorius-entris-ii")):
            with self.subTest(options=options), self.assertRaises(ValueError):
                session(key, record(), **options)
        for timeout in (None, 0, 31, True):
            port = Port(record())
            port.timeout = timeout
            with self.assertRaises(ValueError):
                Session(port, host_confirmed_hall_id=key, with_header=True, stable_output=True, automatic_output_off=True,
                        tare_after_print_off=True)
        handle, port = session(key, record())
        with self.assertRaises(ValueError):
            read_weight(handle, hall_id="sartorius-cubis-ii-mca225s")
        self.assertEqual(port.sent, [])
