"""Suite metadata calls are synthetic. There is no network connection."""
import json
import unittest

from core import ProtocolError, TransportTimeout
from drivers.readbacks.qiacuity_status import HALL, read_heartbeat
from fleet.backends import BackendRegistry
from tests.scheduler_fixtures import MockSession, ROOT

MODELS = (HALL,)
URL = ROOT + "lab-automation/v1/instruments"


def fixture(key, fault=False):
    if key != HALL:
        raise KeyError(key)
    row = dict(instrumentId="mock-07", type="P4", deviceName="Lab A", isOnline=True,
               drawers={"ignored": {"private": "redacted"}})
    other = dict(instrumentId="mock-08", type="P4", deviceName="Lab B", isOnline=False)
    if fault:
        row["type"] = "other"
    return MockSession([[other, row]], (URL,)), dict(
        host_confirmed_hall_id=HALL, host_confirmed_root=ROOT, suite_api="3.2.0.0",
        expected_id="mock-07", expected_name="Lab A", expected_type="P4",
        exclusive_metadata_session=True)


class Heartbeat(unittest.TestCase):
    def setUp(self):
        self.session, self.options = fixture(HALL)
        self.reg = BackendRegistry()

    def read(self, session=None, **overrides):
        return self.reg.readback(HALL).operation(session or self.session, **dict(self.options, **overrides))

    def test_one_read_and_no_disclosure(self):
        for reported in (False, True):
            client, _ = fixture(HALL)
            client.rows[0][1]["isOnline"] = reported
            result = self.read(client)
            self.assertEqual(result, dict(hall_id=HALL, hardware_verified=False, identity_source="host",
                                          reported_online=reported, freshness_verified=False))
            self.assertIs(result["reported_online"], reported)
            self.assertEqual((client.calls, client.closed), ([URL], [0]))

    def test_refuse_before_io(self):
        for params in (dict(host_confirmed_hall_id="other"), dict(suite_api="3.1.1.0"),
                       dict(host_confirmed_root="https://other.invalid/"), dict(expected_id="unknown"),
                       dict(expected_id="0000"), dict(expected_name=""), dict(expected_type="P1"),
                       dict(exclusive_metadata_session=1)):
            with self.subTest(params=params), self.assertRaises(ValueError):
                self.read(**params)
        self.assertEqual(self.session.calls, [])

    def test_ambiguous_or_partial_held_without_retry(self):
        row = self.session.rows[0][1]
        for doc in ([], {}, [None], [{"instrumentId": "other"}], [row, row], [row, {}],
                    [dict(row, instrumentId="MOCK-07"), row], [dict(row, type="other")],
                    [dict(row, deviceName="Lab B")], [dict(row, isOnline=1)], [dict(row, isOnline="true")],
                    [dict(row, isOnline=None)], [{k: v for k, v in row.items() if k != "isOnline"}],
                    b'[{"instrumentId":"mock-07","instrumentId":"mock-07"}]',
                    json.dumps([dict(row, deviceName="z" * 65536)]).encode()):
            client = MockSession([doc], (URL,))
            with self.assertRaises(ProtocolError) as caught:
                self.read(client)
            self.assertNotIn("mock-", str(caught.exception))
            self.assertEqual((client.calls, client.closed), ([URL], [0]))
        client = MockSession([TimeoutError()], (URL,))
        with self.assertRaises(TransportTimeout):
            self.read(client)
        self.assertEqual(client.calls, [URL])

    def test_file_reader_is_still_explicit(self):
        from drivers.readbacks.result_tables import read_result
        self.assertIs(self.reg.export(HALL).source_function, read_result)
        self.assertIs(self.reg.readback(HALL).source_function, read_heartbeat)
        with self.assertRaises(LookupError):
            self.reg.export("opentrons-flex")
        with self.assertRaises(ValueError):
            self.reg.export("no-unit")

    def test_httpx_offline(self):
        try:
            import httpx
        except ImportError:
            self.skipTest("optional HTTPX client")
        calls = []

        def handler(req):
            calls.append((req.method, str(req.url), req.content))
            if len(calls) == 2:
                return httpx.Response(302, headers={"location": ROOT + "wrong"})
            return httpx.Response(200, json=self.session.rows[0])

        with httpx.Client(base_url=ROOT, transport=httpx.MockTransport(handler),
                          follow_redirects=True, trust_env=False) as client:
            self.assertTrue(self.read(client)["reported_online"])
            with self.assertRaises(ProtocolError):
                self.read(client)
        self.assertEqual(calls, [("GET", URL, b"")] * 2)
