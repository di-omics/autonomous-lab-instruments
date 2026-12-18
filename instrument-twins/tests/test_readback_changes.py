"""Corrupt a candidate and verify that the simulator keeps its last pin."""

import asyncio
from collections import Counter
import unittest
from unittest.mock import patch

from fleet.backends import BackendRegistry
from fleet.session import NEXT
from fleet.version_pin import VersionPin
from tests.revision_examples import cases, stack, tempo
from tools import check_readback_changes as review


class PinChecks(unittest.TestCase):
    def test_exact_model_fields_and_type(self):
        pin = VersionPin("test-model", "api_version", 1)
        original = dict(hall_id="test-model", api_version=1)
        self.assertEqual(pin.compare(original), "match")
        for row, reason in (
            (None, "no_record"),
            (dict(original, hall_id="other"), "wrong_model"),
            (dict(original, api_version=True), "type_mismatch"),
            (dict(original, api_version=1.0), "type_mismatch"),
            (dict(original, api_version="1"), "type_mismatch"),
            (dict(original, api_version=2), "version_changed"),
            (dict(original, firmware="01"), "field_mismatch"),
            (dict(original, hardware_verified=1), "malformed_record"),
            (dict(hall_id="test-model"), "field_mismatch"),
        ):
            self.assertEqual(pin.compare(row), reason)
        self.assertEqual(pin.expected, 1)

    def test_library_and_application_need_separate_pins(self):
        pin = VersionPin("test", "software_version+type_library_version", ("1.07", "1.0"))
        good = dict(hall_id="test", type_library_version="1.0", software_version="1.07")
        self.assertEqual(pin.compare(good), "match")
        self.assertEqual(pin.compare(dict(good, type_library_version="2.0")), "version_changed")
        self.assertEqual(pin.compare(dict(good, software_version="1.7")), "version_changed")
        del good["type_library_version"]
        self.assertEqual(pin.compare(good), "field_mismatch")

    def test_components_cannot_mask_each_other(self):
        pin = VersionPin("test", "versions", ("0001", "0002", "0003"))
        components = dict(unit="0001", touchscreen="0002", light_curtain="0003")
        self.assertEqual(pin.compare(dict(hall_id="test", versions=components)), "match")
        for name in components:
            damaged = dict(components)
            damaged[name] = "0000"
            self.assertEqual(pin.compare(dict(hall_id="test", versions=damaged)), "version_changed")
            damaged.pop(name)
            self.assertEqual(pin.compare(dict(hall_id="test", versions=damaged)), "field_mismatch")
        both = VersionPin("test", "device_version+automation_api", ("1.01", "2.0"))
        row = dict(hall_id="test", device_version="1.01", automation_api="2.0")
        self.assertEqual(both.compare(row), "match")
        self.assertEqual(both.compare(dict(row, automation_api="2.1")), "version_changed")
        self.assertEqual(both.compare(dict(row, device_version="1.1")), "version_changed")

    def test_build_pins_need_version_and_exact_reported_date(self):
        key = "hamilton-microlab-star"
        spec = cases()[key]
        pin = VersionPin(key, spec.field, spec.original)
        def compare(**build):
            return pin.compare(dict(hall_id=key, firmware_build=build))
        self.assertEqual(compare(version="7.6S", reported_date="2021-11-05"), "match")
        self.assertEqual(compare(version="7.6S", reported_date="2021-11-06"), "version_changed")
        self.assertEqual(compare(version="7.6T", reported_date="2021-11-05"), "version_changed")
        self.assertEqual(compare(version="7.6S"), "field_mismatch")
        self.assertEqual(compare(version="7.6S", reported_date="2021-11-05", extra=0), "field_mismatch")
        for day in ["20211105", "2021-02-29", "2021-11-5", True]:
            with self.assertRaises(ValueError):
                VersionPin(key, spec.field, ("7.6S", day))

    def test_no_enrollment_from_partial_or_unrecognized_versions(self):
        for field, version in (("versions", "1"), ("versions", ("1", None, "1")), ("versions", ("1", "2")),
                               ("device_version+automation_api", ("1",)), ("api_version", True),
                               ("serial_number", "SIM2"), ("firmware", "unknown"), ("api_version", -1)):
            with self.assertRaises(ValueError):
                VersionPin("key", field, version)

    def test_pending_probe_is_void_after_drift(self):
        session = BackendRegistry().session(tempo.HALL_ID)
        self.assertFalse(session.refresh()["held"])
        stale = session.sample(NEXT[session.active])
        session.hold_for_readback_change()
        self.assertEqual(session.events[-1], dict(reason="readback_changed", held=True))
        self.assertTrue(session.observe(stale)["held"])
        with self.assertRaises(RuntimeError):
            session.do("status")

    def test_matrix_matches_checked_in_records(self):
        rows = asyncio.run(review.run(cases()))
        self.assertEqual(review.RECEIPT.read_bytes(), review.render(rows).encode())
        self.assertEqual(len(rows), len({r["hall_id"] for r in rows}))
        self.assertEqual(len(rows), 101)
        self.assertEqual(sum(r["synthetic_reads"] for r in rows), 704)
        self.assertEqual(Counter(r["change_observed"] for r in rows),
                         {"reader_rejected": 57, "version_changed": 44})
        self.assertEqual([r["hall_id"] for r in rows if r["virtual_outcome"] == "held"], [stack.STACK])
        for row in rows:
            if row["virtual_outcome"] != "held":
                self.assertEqual(row["checks"]["bad_candidate"], "reader_rejected")
                self.assertEqual(row["checks"]["fresh_candidate"], "match")
                self.assertNotEqual(row["checks"]["rollback"], "match")

    def test_fault_that_looks_successful_cannot_advance(self):
        reg = BackendRegistry()
        key = tempo.HALL_ID
        session = reg.session(key)
        original = session.active
        real_probe = review.probe

        async def broken(registry, pin, observed, *, fault=False):
            if fault and pin.expected == cases()[key].candidate:
                return "match"
            return await real_probe(registry, pin, observed, fault=fault)

        with patch.object(reg, "session", return_value=session), patch.object(review, "probe", broken):
            with self.assertRaisesRegex(AssertionError, "bad candidate"):
                asyncio.run(review.replay(reg, key))
        self.assertTrue(session.held)
        self.assertEqual(session.active, original)

    def test_failed_class_regression_keeps_original_profile(self):
        reg = BackendRegistry()
        key = tempo.HALL_ID
        session = reg.session(key)
        original = session.active
        with patch.object(reg, "session", return_value=session), patch("fleet.session._regression", return_value=False):
            with self.assertRaisesRegex(AssertionError, "class regression"):
                asyncio.run(review.replay(reg, key))
        self.assertTrue(session.held)
        self.assertEqual(session.active, original)
