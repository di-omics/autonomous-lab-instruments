"""Offline PTC Tempo identity fixtures with an injected mock HTTPS client."""

import json
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from core import ProtocolError, TransportTimeout
from drivers.readbacks.tempo_identity import HALL_ID, MODEL, ROUTES, read_identity

MODELS = tuple(ROUTES)


def _reply():
    return {"device": {"type": "PTCTempo", "model": "PTCTempo384", "serialNumber": "ZZ01234",
                       "ver": "1.2.0 ", "details": {"automationAPI": "1.0.0"},
                       "instrumentName": "private-label"},
            "status": "idle", "lid": "closed", "time": "2025-03-01T10:30:00+00:00"}


def fixture(key, fault=False):
    if key != HALL_ID:
        raise ValueError(key)
    info = _reply()
    if fault:
        info["device"].update(serialNumber="ZZ01235", instrumentName="ZZ01234")
    handle = Mock(spec_set=["get", "base_url"])
    handle.base_url = "https://instrument.invalid/"
    handle.get.return_value = SimpleNamespace(status_code=200, content=json.dumps(info).encode())
    return handle, dict(host_confirmed_hall_id=key, expected_model=MODEL, expected_serial="ZZ01234")


class TempoTests(unittest.TestCase):
    def setUp(self):
        self.handle, self.args = fixture(HALL_ID)
        self.response = self.handle.get.return_value

    def read(self, **updates):
        args = dict(self.args, hall_id=HALL_ID)
        args.update(updates)
        return read_identity(self.handle, **args)

    def test_only_identity_and_versions(self):
        self.assertEqual(self.read(), dict(hall_id=HALL_ID, model="PTCTempo384", serial_match=True,
                                          device_version="1.2.0", automation_api="1.0.0", hardware_verified=False))
        self.handle.get.assert_called_once_with("/tempo", follow_redirects=False, timeout=5.0)
        self.response.content = self.response.content.replace(b"1.2.0 ", b"1.3.0")
        self.assertEqual(self.read()["device_version"], "1.3.0")

    def test_unbound_requests_do_not_reach_client(self):
        for bad in (dict(host_confirmed_hall_id="other"), dict(hall_id="other"),
                    dict(expected_model="PTCTempo96"), dict(expected_model=None)):
            with self.assertRaises(ValueError):
                self.read(**bad)
        for serial in (None, 12345, "unknown", "000000", " ZZ01234", "ZZ\n1234", "Z" * 65):
            with self.assertRaises(ValueError):
                self.read(expected_serial=serial)
        for base in ("http://x", "https://", "https://user@x", "https://x/other", "https://x?q", "https://x#f"):
            self.handle.base_url = base
            with self.assertRaises(ValueError):
                self.read()
        self.handle.get.assert_not_called()

    def test_wrong_unit_or_variant_and_bad_versions(self):
        for change in (dict(type="Other"), dict(model="PTCTempo96"), dict(serialNumber="zz01234"),
                       dict(serialNumber="ZZ01235", instrumentName="ZZ01234"), dict(serialNumber=None),
                       dict(ver=1.2), dict(ver="1.2.0\n"), dict(ver="１.２.０"), dict(ver="1.2.0 data"),
                       dict(details=None), dict(details={}), dict(details={"automationAPI": "2.0.0"}),
                       dict(details={"automationAPI": True}), dict(details={"automationAPI": "1.2.3 "})):
            with self.subTest(change=change):
                reply = _reply()
                reply["device"].update(change)
                self.response.content = json.dumps(reply).encode()
                with self.assertRaises(ProtocolError):
                    self.read()

    def test_reject_bad_envelopes_and_duplicate_fields(self):
        for status in (True, 200.0, 301, 401, 503):
            self.response.status_code = status
            with self.assertRaises(ProtocolError):
                self.read()
        self.response.status_code = 200
        body = self.response.content
        for value in (None, b"", b"\xff", b"{", b"[]", b"{}", body + b" " * 65536,
                      body[:-1] + b', "error": "failed"}', body[:-1] + b', "other": NaN}',
                      body.replace(b'"ZZ01234"', b'"other", "serialNumber":"ZZ01234"'),
                      body.replace(b'"ZZ01234"', b'"ZZ01234", "serial_number":"other"')):
            self.response.content = value
            with self.assertRaises(ProtocolError):
                self.read()

    def test_reject_changed_endpoint(self):
        def switch(*args, **kwargs):
            self.handle.base_url = "https://other.invalid/"
            return self.response

        self.handle.get.side_effect = switch
        with self.assertRaises(ProtocolError):
            self.read()
        self.handle.get.assert_called_once()

    def test_transport_failure_is_redacted_and_never_retried(self):
        http_timeout = type("TimeoutException", (Exception,), {"__module__": "httpx"})
        for cause, expected in ((TimeoutError, TransportTimeout), (TransportTimeout, TransportTimeout),
                                (http_timeout, TransportTimeout), (OSError, ProtocolError)):
            self.handle.get.reset_mock()
            self.handle.get.side_effect = cause("private-label")
            with self.assertRaises(expected) as error:
                self.read()
            self.assertNotIn("private-label", str(error.exception))
            self.handle.get.assert_called_once()
