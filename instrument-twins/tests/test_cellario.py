"""Cellario evidence never promotes a scheduler report to a physical observation."""

from dataclasses import replace
import json
import unittest

from core import ProtocolError
from drivers.readbacks.cellario import MODELS
from fleet.backends import BackendRegistry
from tests.scheduler_fixtures import PATHS, ROOT, fixture, messages
from tools import check_scheduler

KEY = "spt-labtech-biomicrolab-xl20"


class Scheduler(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registry = BackendRegistry()
        cls.mapping = cls.registry.scheduler(KEY)

    def test_reference_matrix_and_scopes(self):
        contents, stats = check_scheduler.build()
        self.assertEqual(contents, check_scheduler.TABLE.read_bytes())
        self.assertEqual((stats["entries"], stats["driver_names"]), (105, 73))
        self.assertEqual(stats["results"], {"match": 210, "hold": 840, "timeout": 105})
        self.assertEqual(stats["hardware_runs"], 0)
        self.assertEqual(stats["network_requests"], 0)
        for key in MODELS:
            self.assertIs(self.registry.scheduler(key), MODELS[key])
        # A similarly named accessory, instrument or sibling is not enough.
        for key in ("sartorius-octet-rh16", "sciex-echo-ms-system", "covaris-le220-plus",
                    "molecular-devices-imagexpress-hcs-ai", "beckman-coulter-biomek-orbital-shaker-alp"):
            with self.assertRaises(LookupError):
                self.registry.scheduler(key)

    def test_does_not_replace_default_or_activate_fallback(self):
        self.assertEqual(self.registry.describe(KEY)["coverage"], "data_only")
        self.assertIs(self.registry.readback(KEY), self.registry.export(KEY))
        self.assertEqual(self.registry.export(KEY).kind, "captured_result")
        self.assertEqual(self.mapping.driver_name, "SPTLabtech.BioMicroLabXL")
        only = "agilent-el405"
        self.assertEqual(self.registry.describe(only)["coverage"], "observation_only")
        self.assertEqual(self.registry.scheduler(only).driver_name, "BioTek.LHC")
        with self.assertRaises(LookupError):
            self.registry.readback(only)
        with self.assertRaises(LookupError):
            self.registry.export(only)
        key = "sartorius-octet-rh96"
        self.assertEqual(self.registry.describe(key)["coverage"], "device_facing")
        self.assertEqual(self.registry.readback(key).kind, "tcp_readback")
        self.assertEqual(self.registry.export(key).kind, "export_identity")
        other = "beckman-coulter-life-sciences-echo-550"
        self.assertEqual(self.registry.describe(other)["coverage"], "data_only")
        self.assertEqual(self.registry.readback(other).kind, "export_identity")
        self.assertEqual(self.registry.scheduler(key).driver_name, "ForteBio.Octet")

    def test_invalid_host_pins_before_io(self):
        for change in (dict(driver_name="SPTLabtech.Wrong"), dict(hall_id="other-id"),
                       dict(asset="unknown"), dict(resource="abc/def"), dict(resource="x\ny"),
                       dict(resource="123%2fx"), dict(resource="../etc"), dict(resource="a?x"),
                       dict(root="http://example.invalid/metadata/"), dict(assembly=None), dict(version=True),
                       dict(resource_type="  bad"), dict(version="0.00"), dict(version="1.2.3a")):
            client, args = fixture(self.mapping, "original")
            args["pins"] = replace(args["pins"], **change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.mapping.read_status(client, **args)
            self.assertFalse(client.calls)
        for change in (dict(exclusive_metadata_session=1), dict(host_confirmed_hall_id="wrong")):
            client, args = fixture(self.mapping, "original")
            with self.assertRaises(ValueError):
                self.mapping.read_status(client, **dict(args, **change))
            self.assertFalse(client.calls)

    def test_scope_reassignments_and_partial_responses(self):
        for index, field, bad in (
            (0, "hasDriver", 1), (0, "state", "Unavailable"), (0, "state", "Initializing"),
            (0, "errorMessage", "fault"), (0, "isSimulated", True), (0, "assetId", None),
            (1, "device", None), (1, "device.driverName", "Wrong"), (1, "systemName", "not Room A"),
            (1, "device.connectionParameters", [{"value": "secret"}]), (2, "enabled", 1),
            (2, "simulated", 0), (2, "resourceType", "Other"), (2, "state", "Ready"),
            (2, "assemblyName", "Other"), (2, "version", None), (2, "name", "Other"),
            (2, "connectionParameters", [{"value": "secret"}]), (3, "device.assemblyName", "Other"),
            (3, "device.isSimulated", True), (3, "isEnabled", False), (4, "systemName", "not Room A"),
            (4, "assetId", "other"), (4, "isEnabled", False), (4, "name", "Other")
        ):
            client, args = fixture(self.mapping, "original")
            row = client.rows[index]
            if "." in field:
                row = row["device"]
                field = field.split(".")[1]
            row[field] = bad
            with self.subTest(index=index, field=field), self.assertRaises(ProtocolError) as ctx:
                self.mapping.read_status(client, **args)
            self.assertNotIn("secret", str(ctx.exception))
            self.assertEqual(len(client.calls), index + 1)
            self.assertEqual(len(client.closed), index + 1)

    def test_no_bad_json_redirects_or_extra_calls(self):
        for change in ("duplicate", "history", "cache", "redirect", "other"):
            client, args = fixture(self.mapping, "original")
            send = client.send

            def altered(*a, **kw):
                if change == "duplicate":
                    row = client.rows[0]
                    client.rows[0] = json.dumps(row)[:-1].encode() + b',"name":"Resource 7"}'
                response = send(*a, **kw)
                if change == "history":
                    response.history = [1]
                if change == "cache":
                    response.headers["age"] = "3"
                if change == "redirect":
                    response.status_code = 302
                if change == "other":
                    response.url = ROOT + "elsewhere"
                return response

            client.send = altered
            with self.assertRaises(ProtocolError):
                self.mapping.read_status(client, **args)
            self.assertEqual(client.closed, [0])

    def test_states_are_observations_only(self):
        for state in ("Connected", "Ready", "DoingOp", "Idle"):
            client, args = fixture(self.mapping, "original")
            for i in (0, 2, 4):
                client.rows[i]["state"] = state
            result = self.mapping.read_status(client, **args)
            self.assertEqual(result["reported_state"], state)
            self.assertFalse(result["hardware_verified"])
            self.assertNotIn("ready", result)
            self.assertNotIn("asset-102", str(result))

    def test_httpx_no_network(self):
        try:
            import httpx
        except ImportError:
            self.skipTest("optional HTTPX transport")
        calls = []
        rows = messages(self.mapping)
        _, args = fixture(self.mapping, "original")

        def reply(request):
            self.assertEqual(request.method, "GET")
            self.assertEqual(str(request.url), PATHS[len(calls)])
            self.assertFalse(request.content)
            calls.append(request)
            return httpx.Response(200, json=rows[len(calls) - 1])

        with httpx.Client(base_url=ROOT, transport=httpx.MockTransport(reply)) as client:
            result = self.mapping.read_status(client, **args)
        self.assertEqual(result["reported_state"], "Connected")
        self.assertEqual(len(calls), len(PATHS))
