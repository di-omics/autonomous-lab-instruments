"""All predictions, records and evidence files here are artificial."""

from contextlib import redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from drivers.readbacks import reader_session as reader, session_identity as session, tempo_identity
from fleet.backends import BackendRegistry
from fleet.observations import template
from tools.compare_readbacks import main


class CompareReadbacks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registry = BackendRegistry()

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        folder = Path(temp.name)
        self.plan, self.expected, self.other, self.observed, self.raw = (
            folder / name for name in ("sim.json", "before.json", "observer.json", "after.json", "raw.txt"))
        self.raw.write_bytes(b"private mock observation")
        self.prepare(reader.TECAN, "status", "standby")

    def prepare(self, key, field, value):
        self.key = key
        plan = template(self.registry.entry(key))
        plan.update(unit_id="private-unit", configuration="private-config", run_id="private-run",
                    step_id="private-step", source="synthetic", operation=field, unit="category",
                    value_type="text", start="2026-01-05T09:00:00Z", end="2026-01-05T09:15:00Z")
        for source, path, capture, moment in (("synthetic", self.plan, self.expected, "09:01:00"),
                                              ("external_observer", self.other, self.observed, "09:12:00")):
            plan["source"] = source
            data = json.dumps(plan).encode()
            path.write_bytes(data)
            backend = self.registry.observation(key, data, pin=hashlib.sha256(data).hexdigest())
            record = backend.capture_template()
            record.update(status="observed", observed_at=f"2026-01-05T{moment}Z", value=value)
            if source == "external_observer":
                record["raw_sha256"] = hashlib.sha256(self.raw.read_bytes()).hexdigest()
            capture.write_text(json.dumps(record))

    @staticmethod
    def change(path, **update):
        path.write_text(json.dumps(dict(json.loads(path.read_bytes()), **update)))

    def run_cli(self, pin=None, code=0):
        argv = ["pin" if pin is None else "compare", self.key, self.plan, self.expected, self.other]
        if pin is not None:
            argv.extend((self.observed, "--pin", pin, "--raw", self.raw))
        with redirect_stdout(io.StringIO()) as stream:
            self.assertEqual(main(list(map(str, argv))), code)
        output = stream.getvalue().strip()
        self.assertNotIn("private", output)
        if code == 2:
            self.assertEqual(json.loads(output), {"outcome": "inconclusive", "hardware_verified": False})
        return output

    def test_supported_fields_and_mismatch(self):
        for key, field, value, different in [
            (session.BRAVO, "master_firmware", "1.2.3", "1.2.4"),
            (session.COMBI, "firmware", "2.00.29", "2.0.29"),
            (session.MULTIFLO, "serial_match", "true", "false"),
            (session.FX, "serial_match", "true", "false"),
            (session.CERTUS, "serial_match", "true", "false"),
            (reader.TECAN, "status", "standby", "busy"),
            (reader.POWERWAVE, "model", "PowerWaveX", "PowerWaveXS"),
            (tempo_identity.HALL_ID, "device_version", "1.2.0", "1.3.0"),
        ]:
            with self.subTest(key=key):
                self.prepare(key, field, value)
                pin = self.run_cli()
                self.assertRegex(pin, "^[0-9a-f]{64}$")
                result = dict(outcome="match", field=field, raw_digest_matched=True,
                              raw_content_verified=False, hardware_verified=False)
                self.assertEqual(json.loads(self.run_cli(pin)), result)
                self.change(self.observed, value=different)
                self.assertEqual(json.loads(self.run_cli(pin, 1)), dict(result, outcome="mismatch"))

    def test_pin_covers_predicted_value_and_both_original_plans(self):
        pin = self.run_cli()
        self.change(self.expected, value="busy")
        self.change(self.observed, value="busy")
        self.run_cli(pin, 2)
        for plan, record in ((self.plan, self.expected), (self.other, self.observed)):
            pin = self.run_cli()
            plan.write_bytes(plan.read_bytes() + b"\n")
            self.change(record, plan_sha256=hashlib.sha256(plan.read_bytes()).hexdigest())
            self.run_cli(pin, 2)

    def test_require_same_scope_and_distinct_sources(self):
        original = self.other.read_bytes()
        for field in ("configuration", "run_id", "step_id", "unit_id", "model", "operation", "unit"):
            self.other.write_bytes(original)
            self.change(self.other, **{field: "changed"})
            self.run_cli(code=2)
        for source in ("synthetic", "host_export"):
            self.other.write_bytes(original)
            self.change(self.other, source=source)
            self.run_cli(code=2)
        self.other.write_bytes(original)
        self.change(self.other, end="2026-01-05T09:14:00Z")
        self.run_cli(code=2)

    def test_unsupported_operation_and_placeholder_prediction(self):
        for field, value in (("firmware", "1.2"), ("status", "unknown"), ("status", "ready")):
            self.prepare(reader.TECAN, field, value)
            self.run_cli(code=2)

    def test_require_later_success_and_matching_evidence(self):
        pin = self.run_cli()
        original = self.observed.read_bytes()
        for changes in (dict(observed_at="2026-01-05T10:01:00+01:00"),
                        dict(observed_at="2026-01-05T09:16:00Z"), dict(step_id="private-changed"),
                        dict(status="failed", error="private-failure", value=None), dict(value="unknown"),
                        dict(raw_sha256=""), dict(source="synthetic")):
            self.observed.write_bytes(original)
            self.change(self.observed, **changes)
            self.run_cli(pin, 2)
        self.observed.write_bytes(original)
        for contents in (b"changed", self.expected.read_bytes(), self.plan.read_bytes()):
            self.raw.write_bytes(contents)
            if contents != b"changed":
                self.change(self.observed, raw_sha256=hashlib.sha256(contents).hexdigest())
            self.run_cli(pin, 2)
        self.raw.unlink()
        self.run_cli(pin, 2)
        self.observed.unlink()
        self.run_cli(pin, 2)
