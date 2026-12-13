"""Offline Luxendo protocol checks. No client library, socket or broker required."""

import json
from time import monotonic
from types import SimpleNamespace
import unittest

from core import ProtocolError, TransportTimeout
from drivers.readbacks.luxendo_status import MODELS, read_status


class Client:
    __module__ = "paho.mqtt.client"

    def __init__(self, token):
        self.on_message = None
        self.calls = []
        self.message = {"type": "operation", "data": {
            "device": "system", "command": "devicestatus", "scopetype": token,
            "capabilities": ["stage", "timings"]}}
        self.fields = {}
        self.replies = 1
        self.rc = 0

    def is_connected(self):
        return True

    def publish(self, topic, payload, *, qos, retain):
        self.calls.append((topic, json.loads(payload), qos, retain))
        msg = SimpleNamespace(topic="C0FFEE01/embedded/system", payload=json.dumps(self.message).encode(),
                              dup=False, retain=False, timestamp=monotonic())
        vars(msg).update(self.fields)
        for _ in range(self.replies):
            self.on_message(self, None, msg)
        return SimpleNamespace(rc=self.rc)


def fixture(key, fault=False):
    token = MODELS[key].replace(" ", "-")  # Synthetic spelling only.
    client = Client(token)
    if fault:
        client.fields["topic"] = "C0FFEE02/embedded/system"
    return client, dict(host_confirmed_hall_id=key, expected_scope=token,
                        expected_serial="C0FFEE01", timeout_s=1)


class LuxendoTests(unittest.TestCase):
    def setUp(self):
        self.key = "bruker-invi-spim-lattice-pro"
        self.handle, self.kw = fixture(self.key)

    def read(self):
        return read_status(self.handle, hall_id=self.key, **self.kw)

    def test_zero_serial_rejected_before_query(self):
        self.kw["expected_serial"] = "000000"
        with self.assertRaises(ValueError):
            self.read()
        self.assertEqual(self.handle.calls, [])

    def test_each_model_success_and_other_serial(self):
        for key in MODELS:
            for fault in (True, False):
                client, kw = fixture(key, fault)
                with self.subTest(key=key, fault=fault):
                    if fault:
                        with self.assertRaises(ProtocolError):
                            read_status(client, hall_id=key, **kw)
                    else:
                        receipt = read_status(client, hall_id=key, **kw)
                        self.assertEqual(receipt["scopetype"], kw["expected_scope"])
                        self.assertEqual(receipt["capabilities"], ["stage", "timings"])
                        self.assertFalse(receipt["hardware_verified"])
                        self.assertEqual(receipt["hall_id"], key)
                    self.assertIsNone(client.on_message)
                    self.assertEqual(client.calls, [("C0FFEE01/gui", {"type": "operation", "data": {
                        "device": "system", "command": "scopeconfig"}}, 0, False)])

    def test_fail_before_query(self):
        for field, bad in (("host_confirmed_hall_id", "other"), ("expected_scope", "MuVi-SPIM"),
                           ("expected_serial", "ABC/#"), ("timeout_s", True), ("timeout_s", float("nan"))):
            with self.subTest(field=field), self.assertRaises(ValueError):
                read_status(self.handle, hall_id=self.key, **dict(self.kw, **{field: bad}))
        marker = object()
        self.handle.on_message = marker
        with self.assertRaises(ValueError):
            self.read()
        self.assertIs(self.handle.on_message, marker)
        self.assertFalse(self.handle.calls)

    def test_invalid_transport(self):
        for change in ({"dup": True}, {"retain": True}, {"timestamp": 0},
                       {"timestamp": float("nan")}, {"payload": b"\xff"},
                       {"topic": "C0FFEE01/gui"}, {"payload": b" " * 16385},
                       {"payload": json.dumps(self.handle.message).encode().replace(
                           b'"type":', b'"type": "network", "type":')}):
            self.handle.fields = change
            with self.subTest(change=list(change)), self.assertRaises(ProtocolError):
                self.read()
            self.assertIsNone(self.handle.on_message)

    def test_reject_malformed_data(self):
        valid = self.handle.message["data"].copy()
        for field, bad in (("scopetype", "Papilio5D"), ("command", "set"), ("device", "other"),
                           ("capabilities", []), ("capabilities", ["stage", "Stage"]),
                           ("capabilities", ["\n"]), ("capabilities", ["stage", 2]), ("error", "fault")):
            self.handle.message["data"] = dict(valid, **{field: bad})
            with self.subTest(field=field, bad=bad), self.assertRaises(ProtocolError):
                self.read()
            self.assertIsNone(self.handle.on_message)

    def test_duplicate_declined_and_timeout(self):
        self.handle.replies = 2
        with self.assertRaises(ProtocolError):
            self.read()
        self.handle.replies = 0
        self.handle.rc = 4
        with self.assertRaises(ProtocolError):
            self.read()
        self.handle.rc = 0
        self.kw["timeout_s"] = .005
        with self.assertRaises(TransportTimeout):
            self.read()
        self.assertEqual(len(self.handle.calls), 3)
        self.assertIsNone(self.handle.on_message)
