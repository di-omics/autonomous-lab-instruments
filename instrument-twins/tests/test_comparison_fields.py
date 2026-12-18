"""The independent observer here is a second synthetic fixture. There is no device I/O."""
import asyncio
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

from fleet.backends import BackendRegistry
from fleet.comparison import TABLE, binding, profiles
from fleet.observations import template
from tools.check_comparison_fields import predictions, render
from tools.compare_readbacks import evaluate


def changed(spec, value):
    if spec.encoding in ("flag", "match"):
        return "false" if value == "true" else "true"
    if spec.encoding == "revisions":
        fields = json.loads(value)
        last = list(fields)[-1]
        if spec.operation == "firmware_build":
            fields["reported_date"] = "2022-05-27"
        else:
            fields[last] += "9"
        return json.dumps(fields)
    if spec.encoding in ("six_numbers", "codes", "wavelengths"):
        nums = json.loads(value)
        nums[-1] += 1
        return json.dumps(nums)
    if spec.encoding in ("number", "integer", "revision_integer"):
        return "17" if spec.canonical(value) != 17 else "19"
    if spec.operation == "status" and value == "standby":
        return "busy"
    return value + "9"


class ComparisonFields(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reg = BackendRegistry()
        cls.rows = asyncio.run(predictions())

    def test_exact_registry_only(self):
        self.assertEqual(render(self.rows), TABLE.read_bytes())
        self.assertEqual(set(self.rows), set(profiles()))
        for key in self.reg.entries:
            if self.reg.describe(key)["coverage"] != "device_facing":
                with self.assertRaises(KeyError):
                    binding(self.reg, key)

    def test_every_prediction_agreement_disagreement_and_stale_observation(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            args = SimpleNamespace(expected_plan=folder / "sim.json", expected=folder / "prediction.json",
                                   observer_plan=folder / "other.json", observed=folder / "seen.json",
                                   raw=folder / "raw.txt")
            for key, (spec, value) in self.rows.items():
                with self.subTest(hall_id=key, field=spec.operation):
                    plan = template(self.reg.entry(key))
                    plan.update(unit_id="mock-unit", configuration="mock-config", run_id="mock-run",
                                step_id="mock-step", operation=spec.operation, unit=spec.unit, value_type="text",
                                start="2026-01-05T09:00:00Z", end="2026-01-05T09:15:00Z")
                    for src, path in (("synthetic", args.expected_plan), ("external_observer", args.observer_plan)):
                        data = json.dumps(dict(plan, source=src)).encode()
                        path.write_bytes(data)
                        doc = self.reg.observation(key, data, pin=hashlib.sha256(data).hexdigest()).capture_template()
                        if src == "synthetic":
                            doc.update(status="observed", observed_at="2026-01-05T09:01:00Z", value=value)
                            args.expected.write_text(json.dumps(doc))

                    args.command, args.id = "pin", key
                    code, args.pin = evaluate(args, self.reg)
                    self.assertEqual(code, 0)
                    self.assertRegex(args.pin, r"^[0-9a-f]{64}$")
                    args.command = "compare"
                    for val, expected in ((value, "match"), (changed(spec, value), "mismatch")):
                        args.raw.write_text("Fictional observer " + val)
                        doc.update(status="observed", observed_at="2026-01-05T09:02:00Z", value=val,
                                   raw_sha256=hashlib.sha256(args.raw.read_bytes()).hexdigest())
                        args.observed.write_text(json.dumps(doc))
                        status, body = evaluate(args, self.reg)
                        self.assertEqual(status, int(expected == "mismatch"))
                        self.assertEqual(json.loads(body), dict(outcome=expected, field=spec.operation,
                                                               raw_digest_matched=True, raw_content_verified=False,
                                                               hardware_verified=False))
                    doc.update(observed_at="2026-01-05T09:00:59Z")
                    args.observed.write_text(json.dumps(doc))
                    with self.assertRaises(ValueError):
                        evaluate(args, self.reg)

    def test_revision_bundles_preserve_type_and_scope(self):
        by_name = {spec.operation: (spec, v) for spec, v in self.rows.values()}
        for name in ("device_version+automation_api", "firmware_build", "versions", "software_version+firmware"):
            spec, v = by_name[name]
            obj = json.loads(v)
            partial = obj.copy()
            key = next(iter(obj))
            del partial[key]
            reordered = json.dumps(dict(reversed(list(obj.items()))))
            self.assertEqual(spec.canonical(reordered), spec.canonical(v))
            for bad in [json.dumps(partial), json.dumps(dict(obj, extra="1.1")),
                        json.dumps(dict(obj, **{key: True})), json.dumps(list(obj.values())),
                        '{"' + key + '":"3.0",' + v[1:]]:
                with self.assertRaises(ValueError):
                    spec.canonical(bad)
        star, _ = by_name["firmware_build"]
        with self.assertRaises(ValueError):
            star.canonical('{"version":"7.6S","reported_date":"2025-02-29"}')

    def test_no_raw_serial_or_implicit_types(self):
        key = "agilent-cytation-5"
        spec = binding(self.reg, key)
        self.assertEqual(spec.operation, "serial_match")
        obs = dict(hall_id=key, serial="secret", hardware_verified=False)
        self.assertEqual(spec.project(obs, reference_serial="secret"), "true")
        for bad in (dict(obs, hall_id="other"), dict(obs, serial="unknown"), dict(obs, hardware_verified=True)):
            with self.assertRaises(ValueError):
                spec.project(bad, reference_serial="secret")
        with self.assertRaises(ValueError):
            spec.project(obs)
        with self.assertRaises(ValueError):
            spec.project(obs, reference_serial="different")
        for bad in ("false", "1", "True", "secret"):
            with self.assertRaises(ValueError):
                spec.canonical(bad, predicted=True)
        for raw in ("NaN", "Infinity", "0.3 C", "1e999", "0x30", " 0"):
            with self.assertRaises(ValueError):
                replace(spec, encoding="number").canonical(raw)
        for raw in ("[]", "[true]", "[-1]", "[1.5]", "[NaN]"):
            with self.assertRaises(ValueError):
                replace(spec, encoding="codes").canonical(raw)
