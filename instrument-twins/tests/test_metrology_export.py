"""Synthetic metadata only. No example database, unit or user data."""

from concurrent.futures import ThreadPoolExecutor
import json
import unittest

from core import ProtocolError
from drivers.readbacks import metrology_export as m


UNIT = "005627419"
OPTIONS = dict(hall_id=m.MODEL, host_confirmed_hall_id=m.MODEL, expected_serial=UNIT)


def pair(key):
    assert key == m.MODEL

    def node(suffix, children):
        return {"urn": m.PREFIX + suffix, "children": children}

    inner = node("ActualInstrumentSettings", [
        {"urn": m.SERIAL, "value": UNIT}, {"urn": m.FIRMWARE, "value": "1.22.333"}])
    outer = node("MeasurementResult.ActualInstrumentSettings", [inner])
    root = node("SizeMeasurementResult", [outer, {"urn": m.SOFTWARE, "value": "2.0.0.11"}])
    good = json.dumps({"schemaVersion": 3, "records": [{"parameters": root}]}).encode()
    return good, good.replace(UNIT.encode(), b"005627418"), {"expected_serial": UNIT}


class ExportChecks(unittest.TestCase):
    def test_receipt(self):
        good, bad, _ = pair(m.MODEL)
        receipt = m.read_identity(good, **OPTIONS)
        self.assertTrue(receipt["serial_match"])
        self.assertFalse(receipt["hardware_verified"])
        self.assertEqual(receipt["identity_source"], "host")
        self.assertEqual(receipt["software_version"], "2.0.0.11")
        self.assertNotIn(UNIT, str(receipt))
        self.assertEqual(receipt["format"], "zmes-parser-json")
        for data in [bad, b"", good[:-1], b"[]", b"{\xff}", good.replace(b": 3,", b": 4,"),
                     good.replace(b"FirmwareVersionNumber", b"Other"),
                     good.replace(b"1.22.333", b"unknown"),
                     good.replace(b'"records":', b'"records": [], "records":'),
                     b"SQLite format 3\x00" + bytes(512)]:
            with self.assertRaises(ProtocolError):
                m.read_identity(data, **OPTIONS)

    def test_label(self):
        for extra in [{"host_confirmed_hall_id": "sibling"}, {"hall_id": "other"},
                      {"expected_serial": "000000000"}, {"expected_serial": None}]:
            with self.assertRaises(ValueError):
                m.read_identity(pair(m.MODEL)[0], **dict(OPTIONS, **extra))

    def test_reject_databases_and_non_metadata(self):
        good, _, _ = pair(m.MODEL)
        for data in [b"SQLite format 3\x00" + bytes(512), good + b" " * m.LIMIT,
                     b'{"x":' + b"[" * 5000 + b"]" * 5000 + b"}", b'{"records":[' + b"0," * 1000 + b"0]}",
                     good.replace(b'"parameters":', b'"extra":"test-private","parameters":'),
                     good.replace(b'"schemaVersion": 3', b'"schemaVersion": 3.0'),
                     good.replace(b'"schemaVersion": 3', b'"schemaVersion": NaN')]:
            with self.assertRaises(ProtocolError) as caught:
                m.read_identity(data, **OPTIONS)
            self.assertNotIn("test-private", str(caught.exception))

    def test_independent_concurrent_reads(self):
        good, wrong, _ = pair(m.MODEL)

        def check(data):
            try:
                return m.read_identity(data, **OPTIONS)["serial_match"]
            except ProtocolError:
                return False

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(list(pool.map(check, [good, wrong] * 8)), [True, False] * 8)

    def test_multiple_records_and_limit(self):
        good, _, _ = pair(m.MODEL)
        data = json.loads(good)
        data["records"] *= m.MAX_RECORDS
        self.assertTrue(m.read_identity(json.dumps(data).encode(), **OPTIONS)["serial_match"])
        data["records"].append(data["records"][0])
        with self.assertRaises(ProtocolError):
            m.read_identity(json.dumps(data).encode(), **OPTIONS)
        mixed = json.loads(good)
        mixed["records"] += json.loads(good.replace(b"1.22.333", b"1.22.334"))["records"]
        with self.assertRaises(ProtocolError):
            m.read_identity(json.dumps(mixed).encode(), **OPTIONS)
