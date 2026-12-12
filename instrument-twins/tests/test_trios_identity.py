"""Identity-only synthetic fixtures, including the vendor's public DSC2500 Type."""

import json
import unittest
from datetime import datetime, timedelta, timezone

from core import ProtocolError
from drivers.readbacks.trios_identity import MODELS, SCHEMA, read_identity

T0 = datetime(2026, 12, 12, 8, tzinfo=timezone.utc)
DSC = "ta-instruments-discovery-dsc-2500"


def record(kind="DSC2500", serial="SYNTHETIC", when="2026-12-12T08:00:00.9324584Z"):
    return {"Schema": {"Url": SCHEMA}, "StartTime": when,
            "Procedure": {"Configuration": {"InstrumentConfigurations": [
                {"Type": kind, "SerialNumber": serial, "Name": "private"}]}}}


def check(obj, **kw):
    opts = dict(hall_id=DSC, expected_serial="SYNTHETIC", earliest=T0, latest=T0 + timedelta(seconds=1))
    return read_identity(obj if isinstance(obj, bytes) else json.dumps(obj).encode(), **dict(opts, **kw))


class TriosIdentityTests(unittest.TestCase):
    def test_observed_type_and_redaction(self):
        obj = record()
        obj["Operators"] = [{"Name": "private"}]
        self.assertEqual(check(obj), {
            "hall_id": DSC, "scope": "trios_export_identity", "type_match": "vendor_example",
            "started_utc": "2026-12-12T08:00:00.9324584Z",
        })

    def test_literal_labels_are_conditional(self):
        self.assertEqual(len(MODELS), 9)
        for hid, label in MODELS.items():
            for exact in (label, label.removeprefix("Discovery ")):
                with self.subTest(hid=hid):
                    self.assertEqual(check(record(exact), hall_id=hid)["type_match"], "literal_model_label")

    def test_wrong_model_serial_or_guessed_alias(self):
        for obj, hid in [(record("Discovery DSC 250"), DSC), (record(), DSC[:-1]),
                         (record("DSC25"), DSC[:-2]), (record("DHR"), "ta-instruments-discovery-hr-10"),
                         (record("TGA 55"), "ta-instruments-discovery-tga-550"),
                         (record(serial="other"), DSC), (record(), "unknown")]:
            with self.subTest(hid=hid), self.assertRaises(ProtocolError):
                check(obj, hall_id=hid)

    def test_time_guard_includes_submicrosecond_precision(self):
        for stamp in ("2026-12-12T07:59:59Z", "2026-12-12T08:00:01.0000001Z",
                      "2026-12-12T08:00:00", "2026-02-30T08:00:00Z", None):
            with self.subTest(stamp=stamp), self.assertRaises(ProtocolError):
                check(record(when=stamp))
        self.assertTrue(check(record(when="2026-12-12T08:00:01.0000000Z")))

    def test_missing_or_ambiguous_identity(self):
        double = record()
        double["Procedure"]["Configuration"]["InstrumentConfigurations"] *= 2
        wrong = record()
        wrong["Schema"] = {"Url": "invalid"}
        duplicate = json.dumps(record()).replace('"Type":', '"Type":"other","Type":').encode()
        for bad in [double, wrong, duplicate, {}, [], b"", b"null", b"NaN", b'{"bad"', b"\xff"]:
            with self.assertRaises(ProtocolError):
                check(bad)

    def test_independent_inputs(self):
        for kw in (dict(earliest=T0.replace(tzinfo=None)), dict(expected_serial=""),
                   dict(latest=T0 - timedelta(days=1)), dict(expected_serial=None)):
            with self.assertRaises(ProtocolError):
                check(record(), **kw)

    def test_unknown_matching_serial_is_insufficient(self):
        for serial in ("N/A", "none", "Unknown", "-", "unit\nID", "???"):
            with self.assertRaises(ProtocolError):
                check(record(serial=serial), expected_serial=serial)
