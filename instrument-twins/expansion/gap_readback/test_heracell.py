"""Check fixed independent wire fixtures, failure paths and the optional serial interface."""

import os
import select
import threading
import unittest

from core.errors import DeviceError, ProtocolError, TransportTimeout
from expansion.gap_readback import PROFILES, SCENARIOS, decide, simulate
from expansion.gap_readback.heracell import Backend, parse_temperatures


QUERY = b"?:2010:00::c3\r"
RESPONSE = b"!:2010:17:+025.00;+024.99;+025.01:e9\r"


class ScriptedPort:
    timeout = write_timeout = 1.0
    in_waiting = 0

    def __init__(self, reply=RESPONSE):
        self.reply = reply
        self.requests = []

    def write(self, data):
        self.requests.append(data)
        return len(data)

    def read_until(self, *, expected, size):
        assert expected == b"\r" and size == 37
        return self.reply


class WireTests(unittest.TestCase):
    def test_complete_and_negative(self):
        port = ScriptedPort()
        reading = Backend(port).temperatures()
        self.assertEqual(port.requests, [QUERY])
        self.assertEqual(reading, {"setpoint_c": 25.0, "actual_c": 24.99, "device_reference_c": 25.01})
        negative = parse_temperatures(b"!:2010:17:-000.30;-000.25;+001.23:ea\r")
        self.assertEqual(negative["actual_c"], -0.25)

    def test_incomplete_then_delayed_cannot_be_reused(self):
        port = ScriptedPort(RESPONSE[:-1])
        backend = Backend(port)
        with self.assertRaises(TransportTimeout):
            backend.temperatures()
        port.reply = RESPONSE
        with self.assertRaises(ProtocolError):
            backend.temperatures()
        self.assertEqual(port.requests, [QUERY])

    def test_preexisting_data_prevents_write(self):
        port = ScriptedPort()
        port.in_waiting = 1
        with self.assertRaises(ProtocolError):
            Backend(port).temperatures()
        self.assertEqual(port.requests, [])

    def test_invalid_checksum_and_valid_error(self):
        with self.assertRaises(ProtocolError):
            parse_temperatures(RESPONSE.replace(b":e9\r", b":00\r"))
        with self.assertRaises(DeviceError) as report:
            parse_temperatures(b"!:2010:02:?1:d1\r")
        self.assertEqual(report.exception.code, "?1")

    def test_episode_outcomes(self):
        profile = PROFILES[0]
        for scenario, expected in SCENARIOS[profile["family"]].items():
            for seed in range(32):
                with self.subTest(scenario=scenario, seed=seed):
                    self.assertEqual(decide(profile, simulate(profile, scenario, seed)), expected)

    @unittest.skipUnless(os.name == "posix", "Requires a POSIX pseudoterminal")
    def test_pyserial_over_synthetic_pty(self):
        import pty
        try:
            import serial
        except ImportError:
            self.skipTest("pySerial is optional for the offline suite")
        master, slave = pty.openpty()
        received = []
        try:
            with serial.Serial(os.ttyname(slave), baudrate=9600, timeout=1.0, write_timeout=1.0) as port:
                def respond():
                    query = bytearray()
                    while len(query) < len(QUERY):
                        if not select.select([master], [], [], 1.0)[0]:
                            return
                        query.extend(os.read(master, len(QUERY) - len(query)))
                    received.append(bytes(query))
                    if query == QUERY:
                        os.write(master, RESPONSE)
                peer = threading.Thread(target=respond)
                peer.start()
                try:
                    self.assertEqual(Backend(port).temperatures()["actual_c"], 24.99)
                finally:
                    peer.join(timeout=2.0)
                self.assertEqual(received, [QUERY])
        finally:
            os.close(slave)
            os.close(master)
