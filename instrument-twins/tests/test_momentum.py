"""Offline metadata boundaries. A scheduler report never authenticates a device."""
from dataclasses import replace
import json
import unittest

from core import ProtocolError
from drivers.readbacks import cellario, momentum
from fleet.backends import BackendRegistry
from tests.momentum_fixtures import PATHS, fixture
from tests.scheduler_fixtures import ROOT
from tools import check_scheduler

KEY = "covaris-le220-plus"


class Momentum(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reg = BackendRegistry()
        cls.resource = cls.reg.scheduler(KEY, platform="momentum")

    def test_matrices_independent_of_primary(self):
        data, summary = check_scheduler.build("momentum")
        self.assertEqual(data, check_scheduler.MOMENTUM_TABLE.read_bytes())
        self.assertEqual((summary["entries"], summary["documentation_topics"]), (100, 70))
        self.assertEqual(summary["results"], {"match": 200, "hold": 1300, "timeout": 100})
        self.assertEqual(len(set(momentum.MODELS) & set(cellario.MODELS)), 57)
        self.assertFalse(any(value in data for value in (b"Station 7", b"Fixture-900", b"52110000")))
        self.assertEqual(self.reg.describe(KEY)["coverage"], "observation_only")
        with self.assertRaises(LookupError):
            self.reg.scheduler(KEY)
        with self.assertRaises(LookupError):
            self.reg.scheduler("agilent-el405", platform="momentum")
        with self.assertRaises(ValueError):
            self.reg.scheduler(KEY, platform="fallback")
        with self.assertRaises(TypeError):
            momentum.MODELS[KEY] = None

    def test_no_self_enrollment_or_fallback(self):
        for field, value in (
                ("resource_id", "00000000-0000-0000-0000-000000000000"), ("resource_id", "empty"),
                ("serial", "Not available."), ("serial", "N/A"), ("model", "none"),
                ("firmware", "not available 1"), ("firmware", 3), ("software", "unknown"),
                ("suite", "7.4.0"), ("resource_type", "-"), ("resource_name", " 123"),
                ("root", "http://example.invalid/"), ("hall_id", "sartorius-octet-rh96")):
            with self.subTest(field=field, value=value):
                client, args = fixture(self.resource, "original")
                args["pins"] = replace(args["pins"], **{field: value})
                with self.assertRaises(ValueError):
                    self.resource.read_status(client, **args)
                self.assertFalse(client.calls)
        for patch in ({"host_confirmed_hall_id": "covaris-r230"}, {"exclusive_metadata_session": 1}):
            client, args = fixture(self.resource, "original")
            with self.assertRaises(ValueError):
                self.resource.read_status(client, **dict(args, **patch))
            self.assertFalse(client.calls)
        with self.assertRaises(ValueError):
            replace(self.resource, documented_name="Other").read_status(client, **args)
        self.assertFalse(client.calls)

    def test_each_identity_and_scalar_type_matters(self):
        wrong = dict(State="Offline", Available=1, Present=False, Active=0, Mode="Other",
                     DockState="Unknown", IsInstrument=1, IsWasteInstrument=0, IsSimulated=0,
                     OnlineState="Busy", Name="Fixture-900", Type="Secondary", ConnectionMode="Unknown",
                     Priority=False, SerialNumber=None, FirmwareVersion="90.0.1 ", ModelDescription="unknown",
                     Password="UNWANTED")
        for name, value in wrong.items():
            with self.subTest(name=name):
                client, args = fixture(self.resource, "original")
                client.rows[2][0][name] = value
                with self.assertRaises(ProtocolError) as caught:
                    self.resource.read_status(client, **args)
                self.assertNotIn("Fixture-900", str(caught.exception))
                self.assertNotIn("UNWANTED", str(caught.exception))
                self.assertEqual(client.closed, [0, 1, 2])

    def test_reject_changed_or_ambiguous_metadata(self):
        for index, row in ((0, dict(Version="7.3.0", extra=True)),
                           (1, dict(State="Online", Attended=False, Simulated=0)),
                           (1, dict(State="Online", Attended="true", Simulated=False)),
                           (2, []), (2, {}), (2, [None]), (2, b'[{"Id":1,"Id":2}]'),
                           (4, dict(State="Online", Attended=False, Simulated=False))):
            client, args = fixture(self.resource, "original")
            client.rows[index] = row
            with self.assertRaises(ProtocolError):
                self.resource.read_status(client, **args)
            self.assertEqual(client.closed, list(range(index + 1)))
        client, args = fixture(self.resource, "original")
        client.rows[3][0]["Priority"] += 1
        with self.assertRaises(ProtocolError):
            self.resource.read_status(client, **args)
        self.assertEqual(client.closed, list(range(4)))

    def test_exact_httpx_roundtrip(self):
        try:
            import httpx
        except ImportError:
            self.skipTest("optional HTTPX transport")
        calls = []
        mock, args = fixture(self.resource, "original")

        def reply(request):
            self.assertEqual(request.method, "GET")
            self.assertEqual(str(request.url), PATHS[len(calls)])
            self.assertFalse(request.content)
            calls.append(request)
            return httpx.Response(200, json=mock.rows[len(calls) - 1])

        with httpx.Client(base_url=ROOT, transport=httpx.MockTransport(reply)) as client:
            observed = self.resource.read_status(client, **args)
        self.assertEqual(len(calls), 6)
        self.assertEqual(observed["scope"], "scheduler_report")
        self.assertFalse(observed["hardware_verified"])
        for word in ("ready", "Fixture-900", "Station 7", "91.3", "52110000"):
            self.assertNotIn(word, json.dumps(observed))
