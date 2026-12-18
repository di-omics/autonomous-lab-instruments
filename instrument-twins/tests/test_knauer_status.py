"""Synthetic Flowchem service. No hardware, network or private SDK."""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from core import ProtocolError, TransportTimeout
from drivers.readbacks.knauer_status import AS61, ROUTES, compare_status

MODELS = tuple(ROUTES)
ROOT = "https://monitor.example.invalid/api/"
TARGET = ROOT + "sim-1/gantry3D/status"


def fixture(key, fault=False):
    data = b'"AS status unreadable (RuntimeError)"' if fault else b'"IDLE"'
    response = SimpleNamespace(status_code=200, url=TARGET, history=[], headers={"content-type": "application/json"},
                               iter_bytes=Mock(return_value=[data]), close=Mock())

    def request(method, endpoint, *, params, headers, timeout):
        return SimpleNamespace(method=method, url=ROOT + endpoint, headers=headers, content=b"")

    def send(req, **kwargs):
        response.request = req
        return response

    client = SimpleNamespace(base_url=ROOT, headers={}, build_request=Mock(side_effect=request),
                             send=Mock(side_effect=send), reply=response)
    return client, dict(host_confirmed_hall_id=key, device_name="sim-1", root=ROOT, expected_status="IDLE")


def check(client, **args):
    return compare_status(client, hall_id=AS61, **args)


class FlowchemTests(unittest.TestCase):
    def test_known_state_and_single_request(self):
        for value in ("IDLE", "NEEDLE_RUNNING"):
            client, args = fixture(AS61)
            args["expected_status"] = value
            client.reply.iter_bytes.return_value = [b'"', value.encode(), b'"']
            result = check(client, **args)
            self.assertEqual(result["reported_state"], value)
            self.assertFalse(result["hardware_verified"])
            self.assertNotIn("ready", result)
            self.assertNotIn("sim-1", str(result))
            client.send.assert_called_once_with(client.reply.request, auth=None, stream=True, follow_redirects=False)
            self.assertEqual((client.reply.request.method, client.reply.request.url), ("GET", TARGET))
            client.reply.close.assert_called_once()

    def test_reject_path_override_and_unknown_reference_before_request(self):
        for change in (dict(host_confirmed_hall_id="other"), dict(expected_status="0"),
                       dict(device_name="a/b"), dict(device_name=".."), dict(device_name="x?y"),
                       dict(device_name="unknown"), dict(root="https://wrong.example.invalid/")):
            client, args = fixture(AS61)
            with self.assertRaises(ValueError):
                check(client, **dict(args, **change))
            client.build_request.assert_not_called()

    def test_successful_http_is_not_enough(self):
        for payload in (b'"AS status unreadable (TypeError)"', b'"1234"', b'{"status":"IDLE"}', b'null',
                        b'"NEEDLE_RUNNING"', b'false', b'"idle"', b'"IDLE "', b'"IDLE" "IDLE"', b'\xff'):
            client, args = fixture(AS61)
            client.reply.iter_bytes.return_value = [payload]
            with self.assertRaises(ProtocolError):
                check(client, **args)
            client.reply.close.assert_called_once()

    def test_do_not_retry_or_accept_a_cached_response(self):
        client, args = fixture(AS61)
        client.reply.headers["age"] = "1"
        with self.assertRaises(ProtocolError):
            check(client, **args)
        client.reply.close.assert_called_once()
        client, args = fixture(AS61)
        client.send.side_effect = TimeoutError
        with self.assertRaises(TransportTimeout):
            check(client, **args)
        client.send.assert_called_once()

    def test_optional_httpx_no_network(self):
        try:
            import httpx
        except ImportError:
            self.skipTest("HTTPX is optional")
        seen = []

        def reply(req):
            seen.append((str(req.url), req.method))
            return httpx.Response(200, json="IDLE")

        with httpx.Client(base_url=ROOT, transport=httpx.MockTransport(reply)) as client:
            self.assertTrue(check(client, **fixture(AS61)[1])["status_match"])
        self.assertEqual(seen, [(TARGET, "GET")])
