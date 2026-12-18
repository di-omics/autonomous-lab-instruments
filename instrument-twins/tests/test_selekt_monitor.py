"""In-memory frames. No connection, setup, method execution or physical read."""
import json
from time import monotonic
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from uuid import UUID, uuid4

from core import ProtocolError, TransportTimeout
from drivers.readbacks import selekt_monitor as s

MODELS = s.ROUTES
ACTIVITY = '{"type":"INSTRUMENT_ACTIVITY","data":"IDLE"}'
SESSION = UUID("00000000-0000-4000-8000-000000000001")


def client():
    return SimpleNamespace(id=SESSION, state=SimpleNamespace(name="OPEN"),
                           request=SimpleNamespace(path="/websocket1"),
                           response=SimpleNamespace(status_code=101), recv=Mock(return_value=ACTIVITY))


def select(handle, **changes):
    settings = dict(host_confirmed_hall_id=s.MODEL, fresh_exclusive=True, verified_tls=True,
                    expected_session=SESSION, opened_at=monotonic())
    return s.Monitor(handle, **dict(settings, **changes))


def fixture(key, fault=False):
    if key != s.MODEL:
        raise ValueError("wrong selection")
    source = client()
    if fault:
        source.recv.return_value = '{"type":"KEEP_ALIVE","data":{}}'
    return select(source), {}


class MonitorTest(unittest.TestCase):
    def test_activity_only(self):
        for activity in ("IDLE", "PURIFICATION", "PRIME", "AIR_FLUSH", "PURGE", "FLUSH", "MAINTENANCE"):
            c = client()
            c.recv.return_value = ACTIVITY.replace("IDLE", activity)
            handle = select(c)
            received = s.read_activity(handle, hall_id=s.MODEL)
            self.assertEqual(received, dict(hall_id=s.MODEL, activity=activity, identity_source="host",
                                            hardware_verified=False))
            with self.assertRaises(ProtocolError):
                s.read_activity(handle, hall_id=s.MODEL)
            self.assertEqual(c.recv.call_count, 1)
            self.assertTrue(0 < c.recv.call_args.kwargs["timeout"] <= 5)
            self.assertNotIn(str(SESSION), json.dumps(received))

    def test_ambiguous_frame_is_terminal_even_if_next_is_good(self):
        for raw in ("", None, ACTIVITY.encode(), '{"type":"RESULT_AVAILABLE","data":{}}',
                    ACTIVITY.replace("IDLE", " IDLE"), ACTIVITY.replace("IDLE", "READY"),
                    ACTIVITY.replace('"data":', '"data":"MAINTENANCE","data":'),
                    ACTIVITY.replace('"IDLE"', 'NaN'), ACTIVITY.replace('"IDLE"', '{}'),
                    ACTIVITY.replace('}', ',"more":1}'), ACTIVITY + ACTIVITY, " " * 257 + ACTIVITY):
            c = client()
            c.recv.side_effect = [raw, ACTIVITY]
            handle = select(c)
            for _ in range(2):
                with self.assertRaises(ProtocolError):
                    s.read_activity(handle, hall_id=s.MODEL)
            self.assertEqual(c.recv.call_count, 1)

    def test_no_unverified_or_wrong_session(self):
        c = client()
        for values in (dict(host_confirmed_hall_id="biotage-isolera"), dict(verified_tls=1),
                       dict(fresh_exclusive=False), dict(opened_at=float("nan")), dict(expected_session=UUID(int=0))):
            with self.assertRaises(ValueError):
                select(c, **values)
        for where, key, value in (("", "id", uuid4()), ("state", "name", "CLOSED"),
                                  ("request", "path", "/other"), ("response", "status_code", 200)):
            c = client()
            setattr(getattr(c, where) if where else c, key, value)
            with self.assertRaises(ProtocolError):
                s.read_activity(select(c), hall_id=s.MODEL)
            c.recv.assert_not_called()

    def test_timeout_disconnect_and_stale_receipt(self):
        for problem, expected in [(TimeoutError(), TransportTimeout), (EOFError(), ProtocolError)]:
            c = client()
            c.recv.side_effect = problem
            with self.assertRaises(expected):
                s.read_activity(select(c), hall_id=s.MODEL)
            self.assertEqual(c.recv.call_count, 1)
        c = client()
        def changed(**kwargs):
            c.id = uuid4()
            return ACTIVITY
        c.recv.side_effect = changed
        with self.assertRaises(ProtocolError):
            s.read_activity(select(c), hall_id=s.MODEL)
        for times in ((9,), (15,), (11, 16)):
            c = client()
            with patch.object(s, "monotonic", side_effect=times), self.assertRaises(TransportTimeout):
                s.read_activity(select(c, opened_at=10.0), hall_id=s.MODEL)
            self.assertEqual(c.recv.call_count, len(times) - 1)

    def test_optional_websockets_frame_assembly(self):
        try:
            from websockets.frames import Frame, Opcode
            from websockets.sync.messages import Assembler
            from websockets.sync.client import ClientConnection
        except ImportError:
            self.skipTest("optional websockets 15.0.1")
        c = client()
        stream = c.recv_messages = Assembler()
        c.recv = ClientConnection.recv.__get__(c)
        stream.put(Frame(Opcode.TEXT, ACTIVITY[:10].encode(), fin=False))
        stream.put(Frame(Opcode.CONT, ACTIVITY[10:].encode()))
        self.assertEqual(s.read_activity(select(c), hall_id=s.MODEL)["activity"], "IDLE")
