"""One-way and two-way wire fixtures on a virtual clock. No real ports."""
import unittest

from core import LoopbackTransport, ProtocolError, TransportTimeout, VirtualClock, WireTwin
from drivers.readbacks import binding_for
from drivers.readbacks.serial_identity import KEYENCE, LINE_SCANNER, Q_MODELS, Session


class Reader(WireTwin):
    def __init__(self, request, reply, late=False):
        super().__init__()
        self.request = request
        self.reply = reply
        self.late = late
        self.messages = []

    def feed(self, data):
        self.messages.append(data)
        if data != self.request:
            raise AssertionError("unexpected outbound bytes")
        return [(0.02, self.reply[:2]), (1.4 if self.late else 0.12, self.reply[2:])]


def channel(key, reply, late=False):
    request = b"RMOTOR\r" if key == KEYENCE else b"getSerial\r"
    reader = Reader(request, reply, late)
    return reader, Session(LoopbackTransport(reader, VirtualClock()), host_confirmed_hall_id=key)


class SerialIdentityTests(unittest.TestCase):
    def test_all_serial_channels_through_registry(self):
        self.assertEqual(len(Q_MODELS), 9)
        for key, (article, minimum) in Q_MODELS.items():
            with self.subTest(hall_id=key):
                read = binding_for(key).operation
                expected = dict(article_number=article, firmware="%d.%d.00" % minimum, expected_serial="0000012345")
                twin, line = channel(key, b"0000012345\r\n")
                receipt = read(line, **expected)
                self.assertEqual(receipt["hall_id"], key)
                self.assertTrue(receipt["serial_match"])
                self.assertFalse(receipt["hardware_verified"])
                self.assertNotIn(expected["expected_serial"], str(receipt))
                self.assertEqual(twin.messages, [b"getSerial\r"])
                self.assertAlmostEqual(twin.t, 0.12)
                for bad in (b"12345\r\n", b"e\r\n", b"u\r\n", b"0000012345 \r\n", b"01\n02\r\n"):
                    reader, session = channel(key, bad)
                    with self.assertRaises(ProtocolError):
                        read(session, **expected)
                    self.assertEqual(len(reader.messages), 1)
                for late_reply in (True, False):
                    reader, session = channel(key, b"0000012345\r\n" if late_reply else b"123", late=late_reply)
                    with self.assertRaises(TransportTimeout):
                        read(session, **expected)
                    with self.assertRaises(ProtocolError):
                        read(session, **expected)
                    self.assertEqual(len(reader.messages), 1)
                for override in (dict(article_number="2016-0601"), dict(firmware="0.1"),
                                 dict(firmware="1.2.x"), dict(expected_serial="0000"), dict(expected_serial="unknown")):
                    reader, session = channel(key, b"0000012345\r\n")
                    with self.assertRaises(ValueError):
                        read(session, **dict(expected, **override))
                    self.assertEqual(reader.messages, [])
                other, session = channel(KEYENCE, b"MOTORON\r")
                with self.assertRaises(ValueError):
                    read(session, **expected)
                self.assertEqual(other.messages, [])

    def test_motor_state_is_not_a_scan(self):
        read = binding_for(KEYENCE).operation
        for reply, state in [(b"MOTORON\r", True), (b"MOTOROFF\r", False)]:
            device, line = channel(KEYENCE, reply)
            self.assertIs(read(line)["motor_on"], state)
            self.assertEqual(device.messages, [b"RMOTOR\r"])
        for bad in (b"ERR99\r", b"MOTORON?\r", b"motoroff\r", b"\xff\r"):
            with self.assertRaises(ProtocolError):
                read(channel(KEYENCE, bad)[1])
        with self.assertRaises(TransportTimeout):
            read(channel(KEYENCE, b"MOTORON\r", late=True)[1])
        with self.assertRaises(ValueError):
            read(channel(next(iter(Q_MODELS)), b"MOTORON\r")[1])
        device, session = channel(KEYENCE, b"MOTORON\rJUNK\r")
        self.assertTrue(read(session)["motor_on"])
        with self.assertRaises(ProtocolError):
            read(session)
        self.assertEqual(device.messages, [b"RMOTOR\r"])

    def test_passive_label_reader_never_writes(self):
        class InputOnly:
            def __init__(self, data):
                self.data = data

            def read_until(self, ending, timeout):
                if not self.data:
                    raise TransportTimeout("silent")
                index = self.data.find(ending)
                if index == -1:
                    raise TransportTimeout("incomplete")
                frame, self.data = self.data[:index+len(ending)], self.data[index+len(ending):]
                return frame

        def attempt(data, ending=b"\r", key=LINE_SCANNER):
            line = Session(InputOnly(data), host_confirmed_hall_id=key)
            return binding_for(LINE_SCANNER).operation(line, expected_label="TEST123", terminator=ending)

        for end in (b"\r", b"\n", b"\r\n"):
            self.assertTrue(attempt(b"TEST123" + end, end)["label_match"])
        self.assertTrue(attempt(b"TEST123\rJUNK\r")["label_match"])
        for bad in (b"TEST124\r", b"TEST123\x00\r"):
            with self.assertRaises(ProtocolError):
                attempt(bad)
        with self.assertRaises(TransportTimeout):
            attempt(b"")
        with self.assertRaises(TransportTimeout):
            attempt(b"TEST123")
        with self.assertRaises(ValueError):
            attempt(b"TEST123\r", key=KEYENCE)
