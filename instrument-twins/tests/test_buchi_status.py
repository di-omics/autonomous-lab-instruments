"""Synthetic R-300 identity responses. No network or client dependency."""

import json
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from core import ProtocolError, TransportTimeout
from drivers.readbacks.buchi_status import HALL_ID, MODELS, read_status


def _reply():
    counters = dict.fromkeys(("manual", "timer", "continuous", "solvent", "method", "autoDest",
                              "cloudDest", "drying", "leakTest", "calibration", "totalRuns"), 0)
    shared = {"firmware": "1.0", "article": "simulated", "operatingTimeCounter": 0}
    return {"systemClass": "Rotavapor", "systemLine": "R-300", "systemName": "test-bench",
            "controller": dict(shared, model="I-300 Pro", serial="CTRL-002", runCounters=counters),
            "rotavapor": dict(shared, model="R-300", serial="UNIT-001", rotationHours=0, liftMoves=0)}


def fixture(hall_id, fault=False):
    info = _reply()
    if fault:
        # A match on the controller must never stand in for the attached unit.
        info["controller"]["serial"] = "UNIT-001"
        info["rotavapor"]["serial"] = "WRONG"
    handle = Mock(spec_set=["get", "base_url"])
    handle.base_url = "https://instrument.invalid/"
    handle.get.return_value = SimpleNamespace(status_code=200, content=json.dumps(info).encode())
    return handle, dict(host_confirmed_hall_id=hall_id, expected_serial="UNIT-001")


class BuchiTests(unittest.TestCase):
    def setUp(self):
        self.handle, self.args = fixture(HALL_ID)
        self.response = self.handle.get.return_value

    def read(self):
        return read_status(self.handle, hall_id=HALL_ID, **self.args)

    def test_one_info_read_no_identifiers_in_receipt(self):
        result = self.read()
        self.handle.get.assert_called_once_with("/api/v1/info", follow_redirects=False, timeout=5.0)
        self.assertEqual(result, {"hall_id": HALL_ID, "readback": "rotavapor_serial_match",
                                  "serial_match": True, "hardware_verified": False})

    def test_reject_inconsistent_device_and_missing_fields(self):
        for key, bad in (("systemLine", "R-220"), ("systemClass", "Lyovapor"), ("systemName", 3),
                         ("error", "Unavailable"), ("rotavapor", None), ("controller", None)):
            with self.subTest(key=key):
                info = _reply()
                info[key] = bad
                self.response.content = json.dumps(info).encode()
                with self.assertRaises(ProtocolError):
                    self.read()
        for key, bad in (("serial", "NOT-MINE"), ("model", "unknown"), ("firmware", [])):
            info = _reply()
            info["rotavapor"][key] = bad
            self.response.content = json.dumps(info).encode()
            with self.assertRaises(ProtocolError):
                self.read()
        self.handle, self.args = fixture(HALL_ID, fault=True)
        with self.assertRaises(ProtocolError):
            self.read()

    def test_reject_unbound_requests(self):
        for serial in (None, "unknown", 3, "000000", " UNIT-001"):
            with self.assertRaises(ValueError):
                read_status(self.handle, hall_id=HALL_ID, host_confirmed_hall_id=HALL_ID, expected_serial=serial)
        with self.assertRaises(ValueError):
            read_status(self.handle, hall_id="other", **self.args)
        with self.assertRaises(ValueError):
            read_status(self.handle, hall_id=HALL_ID, host_confirmed_hall_id="other", expected_serial="UNIT-001")
        for url in ("http://instrument.invalid", "https://instrument.invalid/api/v1", "https://", ""):
            self.handle.base_url = url
            with self.assertRaises(ValueError):
                self.read()
        self.handle.get.assert_not_called()

    def test_reject_invalid_envelopes_and_ambiguous_json(self):
        original = self.response.content
        for code in (True, 200.0, 302, 401, 503):
            self.response.status_code = code
            with self.assertRaises(ProtocolError):
                self.read()
        self.response.status_code = 200
        for body in (None, b"", b"{}", b"[]", b"\xff", b"{", original+b" "*65536,
                     original.replace(b'"UNIT-001"', b'"wrong", "serial":"UNIT-001"'),
                     original[:-1]+b', "invalid": NaN}'):
            self.response.content = body
            with self.assertRaises(ProtocolError):
                self.read()

    def test_no_retry_or_exception_detail_leak(self):
        for cause, expected in ((TimeoutError, TransportTimeout), (OSError, ProtocolError)):
            self.handle.get.reset_mock()
            self.handle.get.side_effect = cause("sensitive details")
            with self.assertRaises(expected) as state:
                self.read()
            self.assertNotIn("sensitive", str(state.exception))
            self.handle.get.assert_called_once()
