"""In-memory, fictitious system metadata only."""

import json
from types import SimpleNamespace
from urllib.parse import urlencode
import unittest

from core import ProtocolError, TransportTimeout
from drivers.readbacks import binding_for
from drivers.readbacks.empower_status import MODELS

ROOT = "https://example.invalid/host/api/"
ROWS = [dict(name="NodeName", value="Node A"), dict(name="SystemName", value="System 1"),
        dict(name="System status", value="Standby")]
TARGET = ROOT + "acquisition/chromatographic-system-status?nodeName=Node+A&systemName=System+1"


class Client:
    def __init__(self):
        self.base_url = ROOT
        self.headers = {"api-version": "3.0"}
        self.calls = []
        self.closed = False
        self.data = json.dumps({"data": ROWS}).encode()
        self.reply = SimpleNamespace(status_code=200, headers={"content-type": "application/json"},
                                     history=[], url=TARGET, iter_bytes=self.read, close=self.close)

    def build_request(self, method, url, *, headers, params, timeout):
        self.timeout = timeout
        return SimpleNamespace(method=method, url=self.base_url + url + "?" + urlencode(params),
                               headers={**self.headers, **headers}, content=b"")

    def send(self, request, **options):
        self.calls.append((request.method, request.url, options))
        self.reply.request = request
        return self.reply

    def read(self, *, chunk_size):
        for pos in range(0, len(self.data), chunk_size):
            yield self.data[pos:pos + chunk_size]

    def close(self):
        self.closed = True


def fixture(key, fault=False):
    c = Client()
    if fault:
        c.data = c.data.replace(b"System 1", b"System 2")
    return c, dict(host_confirmed_hall_id=key, api_version="3.0", root=ROOT, node="Node A",
                   system="System 1", field="System status", expected_status="Standby")


class Empower(unittest.TestCase):
    def setUp(self):
        self.client, self.args = fixture(MODELS[0])
        self.read = binding_for(MODELS[0]).operation

    def test_all_profiles_and_revisions(self):
        for key in MODELS:
            for version, top in (("1.0", "results"), ("2.0", "data"), ("3.0", "data")):
                with self.subTest(key=key, version=version):
                    c, kw = fixture(key)
                    kw["api_version"] = c.headers["api-version"] = version
                    c.data = json.dumps({top: ROWS, "apiVersion": version}).encode()
                    result = binding_for(key).operation(c, **kw)
                    self.assertEqual(result, dict(hall_id=key, identity_source="host", api_version=version,
                                                  status_match=True, hardware_verified=False))
                    self.assertEqual(c.calls, [("GET", TARGET, dict(auth=None, stream=True, follow_redirects=False))])
                    self.assertEqual(c.timeout, 5)
                    self.assertTrue(c.closed)

    def test_drift_requires_explicit_confirmation_before_io(self):
        for update in [dict(api_version="4.0"), dict(api_version="1.0"), dict(node="unknown"),
                       dict(system=".."), dict(system="A&B"), dict(field="system_name"), dict(expected_status=True),
                       dict(host_confirmed_hall_id=MODELS[1]), dict(root=ROOT + "other/")]:
            with self.subTest(update=update), self.assertRaises(ValueError):
                self.read(self.client, **{**self.args, **update})
        for bad in ("https://x/?q=1", "https://x/../a/", "http://x/", "https://name@x/", "https://x/a%20b/"):
            self.client.base_url = self.args["root"] = bad
            with self.assertRaises(ValueError):
                self.read(self.client, **self.args)
        self.assertFalse(self.client.calls)

    def test_hold_on_bad_status_or_mismatched_echo(self):
        cases = [dict(results=ROWS), dict(data=ROWS, results=ROWS), dict(data=ROWS, error="expired"),
                 dict(data=ROWS, success=False), dict(data=ROWS, NodeName="Node B"),
                 dict(data=[dict(ROWS[-1], SystemName="Wrong")]),
                 dict(data=ROWS + [dict(name="Error", value="not connected")]),
                 dict(data=ROWS, apiVersion="1.0"), dict(data=ROWS, systemName="Other"),
                 dict(data=ROWS[:-1]), dict(data=ROWS + [dict(name="SystemStatus", value="Busy")]),
                 dict(data=ROWS + ROWS), dict(data=ROWS + [dict(name="other")])]
        for doc in cases + [dict(data=[dict(name="System status", value=v)]) for v in (True, None, "Busy", {})]:
            self.client.data = json.dumps(doc).encode()
            with self.subTest(doc=doc), self.assertRaises(ProtocolError):
                self.read(self.client, **self.args)

    def test_wire_errors_close_and_never_retry(self):
        for key, value in [("status_code", 302), ("url", TARGET + "x"), ("history", [1]),
                           ("headers", {"content-type": "text/html"}),
                           ("headers", {"content-type": "application/json", "api-version": "2.0"}),
                           ("headers", {"content-type": "application/json", "age": "60"}),
                           ("headers", {"content-type": "application/json", "content-encoding": "gzip"}),
                           ("headers", {"content-type": "application/json", "content-length": "99999"})]:
            c, kw = fixture(MODELS[0])
            setattr(c.reply, key, value)
            with self.subTest(key=key, value=value), self.assertRaises(ProtocolError):
                self.read(c, **kw)
            self.assertTrue(c.closed)
            self.assertEqual(len(c.calls), 1)
        for data in [b'{"data":[],"Data":[]}', b'{"data": NaN}', b'x', b"\xff", b" " * 65536 + self.client.data]:
            self.client.data = data
            with self.assertRaises(ProtocolError):
                self.read(self.client, **self.args)

    def test_timeout_does_not_expose_headers(self):
        def timeout(*args, **kwargs):
            raise TimeoutError("sensitive")
        self.client.reply.iter_bytes = timeout
        with self.assertRaises(TransportTimeout) as ctx:
            self.read(self.client, **self.args)
        self.assertNotIn("sensitive", str(ctx.exception))
        self.assertTrue(self.client.closed)
        self.assertEqual(len(self.client.calls), 1)

    def test_httpx_transport_without_network(self):
        try:
            import httpx
        except ImportError:
            self.skipTest("optional HTTPX transport")
        received = []

        def respond(request):
            received.append((request.method, str(request.url), request.headers["api-version"]))
            return httpx.Response(200, json={"data": ROWS})

        for params in ({}, {"other": "query"}):
            with httpx.Client(base_url=ROOT, transport=httpx.MockTransport(respond), params=params,
                              headers=self.client.headers) as client:
                if params:
                    with self.assertRaises(ProtocolError):
                        self.read(client, **self.args)
                else:
                    self.assertTrue(self.read(client, **self.args)["status_match"])
        self.assertEqual(received, [("GET", TARGET, "3.0")])
