"""Exercise host ingestion and identity guards without running instrument episodes."""

import csv
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from .backends import BackendRegistry
from .observations import BINDINGS, template


KEY = "ika-rv-10"
BLOCK = "opentrons-magnetic-block-gen1"


def digest(data):
    return hashlib.sha256(data).hexdigest()


class BackendTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registry = BackendRegistry()

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.capture = self.folder / "capture.json"
        self.raw = self.folder / "reference.txt"
        self.raw.write_bytes(b"test reference record\n")

    def plan(self, key=KEY, **fields):
        plan = template(self.registry.entry(key))
        plan.update(run_id="run-1", step_id="read-1", unit_id="meter-1",
                    configuration="fixture revision 1", operation="read_label",
                    unit="identifier", value_type="text", source="synthetic",
                    start="2026-01-01T12:00:00Z", end="2026-01-01T12:10:00Z")
        plan.update(fields)
        return plan

    def backend(self, plan):
        data = json.dumps(plan).encode()
        return self.registry.observation(plan["hall_id"], data, pin=digest(data))

    def record(self, backend):
        return dict(backend.capture_template(), observed_at="2026-01-01T04:02:00-08:00",
                    status="observed", value="A001")

    def read(self, backend, record, raw=None):
        self.capture.write_text(json.dumps(record), encoding="utf-8")
        return backend.read(self.capture, raw=raw)

    def test_every_id_reads_a_bound_record_and_rejects_another_id(self):
        self.assertEqual(len(self.registry.entries), 775)
        for key in self.registry.entries:
            with self.subTest(key=key):
                backend = self.backend(self.plan(key))
                record = self.record(backend)
                receipt = self.read(backend, record)
                self.assertEqual(receipt["hall_id"], key)
                self.assertEqual(receipt["value"], "A001")
                self.assertFalse(receipt["hardware_verified"])
                self.assertEqual(receipt["capture_sha256"], digest(self.capture.read_bytes()))
                wrong = BLOCK if key != BLOCK else KEY
                with self.assertRaisesRegex(ValueError, "hall_id"):
                    self.read(backend, dict(record, hall_id=wrong))

    def test_local_adapter_does_not_borrow_the_synthetic_operation(self):
        from drivers.ika_rv10_digital import Backend
        from expansion.cytometry import read_event_csv
        self.assertIs(self.registry.adapter(KEY), Backend)
        self.assertIs(self.registry.adapter("agilent-novocyte-quanteon"), read_event_csv)
        description = self.registry.describe(KEY)
        self.assertIn("RPM", description["local_scope"])
        self.assertIn("mass", description["reference_operation"])
        self.assertIn("history counters", self.registry.describe("keyence-bl-1300")["local_scope"])
        with self.assertRaises(LookupError):
            self.registry.adapter(BLOCK)
        with self.assertRaises(ValueError):
            self.registry.entry("unknown-model")
        self.assertEqual(self.registry.check()["observation_backends"], 775)
        with patch.dict(self.registry.entry(KEY), {"local_adapter": "keyence_bl_1300"}):
            with self.assertRaisesRegex(ValueError, "unresolved"):
                self.registry.describe(KEY)

    def test_plan_and_capture_are_pinned_to_the_same_configuration(self):
        first = self.backend(self.plan())
        second = self.backend(self.plan(configuration="fixture revision 2"))
        with self.assertRaisesRegex(ValueError, "different plan"):
            self.read(second, self.record(first))
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            self.registry.observation(KEY, b"{}", pin=first.sha256)
        for fields in ({"model": "wrong"}, {"value_type": "unknown"}, {"operation": ""},
                       {"unit_id": "N/A"}, {"run_id": "None"}, {"step_id": "-"},
                       {"source": "unidentified"}, {"end": "2026-01-01T11:00:00Z"},
                       {"start": "2026-01-01T10:00:00"}, {"columns": {}}):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                self.backend(self.plan(**fields))

    def test_distinct_coverage_and_overlapping_export_routes(self):
        stats = self.registry.check()
        self.assertEqual(stats["coverage"], {"device_facing": 317, "data_only": 100, "observation_only": 358})
        self.assertEqual(sum(stats["coverage"].values()), 775)
        self.assertEqual(stats["specific_adapter_entries"] + stats["coverage"]["observation_only"], 775)
        self.assertEqual(stats["overlapping_adapter_ids"], 5)
        self.assertEqual(self.registry.describe("opentrons-flex")["coverage"], "device_facing")
        self.assertIs(self.registry.adapter("opentrons-flex"), self.registry.readback("opentrons-flex").operation)
        self.assertEqual(self.registry.describe(BLOCK)["coverage"], "observation_only")
        key = "agilent-novocyte-quanteon"
        self.assertEqual(self.registry.describe(key)["coverage"], "data_only")
        self.assertIsNot(self.registry.adapter(key), self.registry.readback(key).operation)

    def test_subsecond_time_and_numeric_underflow(self):
        backend = self.backend(self.plan(value_type="number", unit="rpm"))
        record = dict(self.record(backend), value=1.25, observed_at="2026-01-01T12:00:00.1Z")
        self.assertEqual(self.read(backend, record)["value"], 1.25)
        self.capture.write_text(json.dumps(record).replace("1.25", "1e-600"))
        with self.assertRaises(ValueError):
            backend.read(self.capture)

    def test_bad_or_misbound_readings(self):
        backend = self.backend(self.plan(value_type="number", unit="rpm"))
        record = dict(self.record(backend), value=0)
        self.assertEqual(self.read(backend, record)["value"], 0)
        for field in BINDINGS:
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.read(backend, dict(record, **{field: "other"}))
        for field, value in (("value", True), ("value", float("inf")), ("value", "3"),
                             ("value", float("nan")), ("error", "overload"), ("status", "pass"),
                             ("observed_at", "2026-01-01T11:59:59Z"),
                             ("observed_at", "2026-01-01T12:10:01Z"),
                             ("observed_at", "2026-01-01T12:00:00"), ("extra", "unexpected")):
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                self.read(backend, dict(record, **{field: value}))
        self.capture.write_text('{"value": 1, "value": 2}')
        with self.assertRaisesRegex(ValueError, "duplicate"):
            backend.read(self.capture)

    def test_failed_reading_has_a_reason_and_no_value(self):
        backend = self.backend(self.plan())
        record = dict(self.record(backend), value=None, status="failed", error="timed out")
        self.assertEqual(self.read(backend, record)["status"], "failed")
        for bad in (dict(record, error=""), dict(record, value="stale")):
            with self.assertRaises(ValueError):
                self.read(backend, bad)

    def test_external_fixture_and_export_require_raw_evidence(self):
        self.assertNotIn("host_export", self.registry.describe(BLOCK)["observation_sources"])
        with self.assertRaises(ValueError):
            self.backend(self.plan(BLOCK, source="host_export"))
        for key, source in ((BLOCK, "external_observer"), (KEY, "host_export")):
            backend = self.backend(self.plan(key, source=source))
            record = dict(self.record(backend), raw_sha256=digest(self.raw.read_bytes()))
            receipt = self.read(backend, record, self.raw)
            self.assertTrue(receipt["raw_digest_matched"])
            self.assertFalse(receipt["raw_content_verified"])
            self.assertFalse(receipt["hardware_verified"])
            with self.assertRaisesRegex(ValueError, "attach"):
                self.read(backend, record)
            with self.assertRaisesRegex(ValueError, "mismatch"):
                self.read(backend, dict(record, raw_sha256="0" * 64), self.raw)
            with self.assertRaisesRegex(ValueError, "empty raw"):
                empty = self.folder / "empty.txt"
                empty.touch()
                self.read(backend, record, empty)

    def test_mapped_delimited_capture_and_ambiguous_rows(self):
        plan = self.plan(value_type="number", unit="rpm")
        plan["columns"]["value"] = "Indicated RPM"
        backend = self.backend(plan)
        record = dict(self.record(backend), value="2.64e1")
        for suffix, separator in ((".csv", ","), (".tsv", "\t")):
            path = self.capture.with_suffix(suffix)
            with path.open("w", encoding="utf-8", newline="") as out:
                writer = csv.writer(out, delimiter=separator)
                writer.writerow(plan["columns"].values())
                writer.writerow([record[key] for key in plan["columns"]])
            self.assertEqual(backend.read(path)["value"], 26.4)
            header, body = path.read_text().splitlines()
            for bad in (header + "\n" + body + "\n" + body, header + "\n", header.replace("Indicated RPM", "unit") + "\n" + body,
                        header + "\n" + body.replace("2.64e1", "1e999"),
                        header + "\n" + body.replace("2.64e1", "1e-600")):
                path.write_text(bad)
                with self.assertRaises(ValueError):
                    backend.read(path)
