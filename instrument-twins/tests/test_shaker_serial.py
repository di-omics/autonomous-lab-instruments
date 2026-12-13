"""Offline shaker checks against simulated ports for both printed protocols."""

import unittest

from core import ProtocolError, TransportTimeout
from drivers.readbacks.shaker_serial import INNOVA, MAXQ, MODELS, Session, read_shaker


REPORT = b"150\t37.1\t0.0\t0\t0\t0\r\n"
LINE = b"\x00001.50H  150RPM  37.1C \n\r\x04"


class Port:
    """Echoes Innova characters and answers RV, or answers XON with one MaxQ line."""

    timeout = write_timeout = 1.0
    xonxoff = False

    def __init__(self, key, reply, *, waiting=0, echo=None):
        self.key, self.reply, self.in_waiting, self.echo = key, reply, waiting, echo
        self.sent, self.buffer = b"", b""

    def write(self, data):
        self.sent += data
        if isinstance(self.reply, Exception):
            raise self.reply
        if self.key == INNOVA:
            self.buffer += data if self.echo is None else self.echo
        if self.sent in (b"RV\r", b"\x11"):
            self.buffer += self.reply

    def read(self, size):
        out, self.buffer = self.buffer[:size], self.buffer[size:]
        return out

    def read_until(self, terminator):
        end = self.buffer.find(terminator)
        return self.read(len(self.buffer) if end < 0 else end + len(terminator))


def session(key, reply=None, **options):
    port = Port(key, (REPORT if key == INNOVA else LINE) if reply is None else reply, **options)
    return Session(port, host_confirmed_hall_id=key), port


def fixture(key, fault=False):
    return session(key, b"ERROR\r\n\x04" if fault else None)[0], {}


class ShakerReads(unittest.TestCase):
    def test_each_shaker_is_only_asked_for_measured_values(self):
        for key, request in ((INNOVA, b"RV\r"), (MAXQ, b"\x11")):
            with self.subTest(key=key):
                handle, port = session(key)
                report = read_shaker(handle, hall_id=key)
                self.assertEqual((report["speed_rpm"], report["temperature_c"]), (150.0, 37.1))
                self.assertEqual(port.sent, request)
                self.assertIs(report["hardware_verified"], False)
                with self.assertRaises(ProtocolError):
                    read_shaker(handle, hall_id=key)
                self.assertEqual(port.sent, request)
        self.assertEqual(set(MODELS), {INNOVA, MAXQ})

    def test_maxq_timer_mode(self):
        for line, mode in ((LINE, "count_up"), (LINE.replace(b"H", b""), "countdown"), (LINE.replace(b"H", b" "), "countdown")):
            report = read_shaker(session(MAXQ, line)[0], hall_id=MAXQ)
            self.assertEqual((report["timer_mode"], report["timer_field"]), (mode, "1.50"))

    def test_wrong_echo_stops_before_the_command_completes(self):
        handle, port = session(INNOVA, echo=b"?")
        with self.assertRaises(ProtocolError):
            read_shaker(handle, hall_id=INNOVA)
        self.assertEqual(port.sent, b"R")
        handle, port = session(INNOVA, echo=b"")
        with self.assertRaises(TransportTimeout):
            read_shaker(handle, hall_id=INNOVA)
        self.assertEqual(port.sent, b"R")

    def test_bad_or_implausible_reports(self):
        for key, replies in {INNOVA: (b"150\t37.1\r\n", b"150 37.1 0\r\n", b"a\t37.1\t0\r\n", b"9000\t37.1\t0\r\n",
                                      b"150\t370\t0\r\n", b"150\t37.1\t0\n"),
                             MAXQ: (LINE[1:], LINE[:-1], LINE.replace(b"RPM", b"rpm"), LINE.replace(b"150", b"   "),
                                    LINE.replace(b"\n\r", b"\r\n"), LINE.replace(b"150", b"999"))}.items():
            for reply in replies:
                with self.subTest(key=key, reply=reply), self.assertRaises(ProtocolError):
                    read_shaker(session(key, reply)[0], hall_id=key)
            with self.assertRaises(TransportTimeout):
                read_shaker(session(key, b"")[0], hall_id=key)
            with self.assertRaises(TransportTimeout):
                read_shaker(session(key, TimeoutError())[0], hall_id=key)

    def test_port_and_identity_preconditions(self):
        handle, port = session(INNOVA, waiting=4)
        with self.assertRaises(ProtocolError):
            read_shaker(handle, hall_id=INNOVA)
        self.assertEqual(port.sent, b"")
        handle, port = session(INNOVA)
        with self.assertRaises(ValueError):
            read_shaker(handle, hall_id=MAXQ)
        port.xonxoff = True
        with self.assertRaises(ValueError):
            Session(port, host_confirmed_hall_id=MAXQ)
        with self.assertRaises(ValueError):
            Session(Port(INNOVA, REPORT), host_confirmed_hall_id="other")
