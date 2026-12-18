"""The same catalog key can have two schedulers, a result reader or no device interface."""
import asyncio
import csv
import io
import unittest
from unittest.mock import patch

from core import ProtocolError
from fleet.backends import BackendRegistry
from tools import check_scheduler_pairing as pairs


STAR = "hamilton-microlab-star"
FILE = "spt-labtech-biomicrolab-xl20"


class Pairing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reg = BackendRegistry()

    def test_offline_matrix_has_one_row_per_mapping(self):
        data, stats = pairs.build()
        self.assertEqual(data, pairs.TABLE.read_bytes())
        rows = list(csv.DictReader(io.StringIO(data.decode()), delimiter="\t"))
        expected = {(key, p) for p, settings in pairs.PLATFORMS.items() for key in settings[0]}
        self.assertEqual(len(expected), len(rows))
        self.assertEqual({(r["hall_id"], r["platform"]) for r in rows}, expected)
        self.assertEqual(stats["hardware_runs"] + stats["firmware_installs"] + stats["network_requests"], 0)
        self.assertEqual(stats["entries"], len({key for key, _ in expected}))
        self.assertEqual(stats["mappings"], sum(stats["initial_by_mapping"].values()))
        versioned = set(pairs.cases())
        for row in rows:
            key = row["hall_id"]
            with self.subTest(key=key, platform=row["platform"]):
                self.assertEqual(row["coverage"], self.reg.describe(key)["coverage"])
                if row["coverage"] == "device_facing":
                    self.assertEqual(int(row["device_reads"]), 10 + int(key in versioned))
                    self.assertEqual(row["initial"], "consistent_reports")
                    self.assertEqual(row["restored"], "consistent_reports")
                    self.assertEqual(row["bad_reply"], "device_rejected")
                    self.assertEqual(row["scheduler_drift"], "scheduler_rejected")
                    self.assertEqual(row["rebound"], "binding_changed")
                    self.assertEqual(row["absent"], "missing_device_reply")
                    self.assertEqual(row["stale"], "old_window")
                    if key in versioned:
                        self.assertIn(row["adapter_drift"], {"version_changed", "reader_rejected"})
                    else:
                        self.assertEqual(row["adapter_drift"], "")
                else:
                    only_file = row["coverage"] == "data_only"
                    self.assertEqual(row["initial"], "file_only" if only_file else "no_device_reader")
                    self.assertEqual(row["file_pair"], "checked" if only_file else "")
                    self.assertEqual(row["device_reads"], "0")
                    self.assertFalse(any(row[k] for k in pairs.COLUMNS[5:-1]))
        self.assertNotIn(b"Fixture-900", data)
        self.assertNotIn(b"example.invalid", data)

    def test_same_model_or_second_platform_cannot_reuse_the_window(self):
        first = pairs.Window(self.reg, STAR, "cellario")
        for platform in ("cellario", "momentum"):
            other = pairs.Window(self.reg, STAR, platform)
            old, current = first.begin(), other.begin()
            self.assertEqual(other.finish(old, "repeat_match", "original"), "old_window")
            self.assertEqual(other.finish(current, "repeat_match", "original"), "old_window")
            self.assertTrue(other.twin.held)
            self.assertEqual(first.finish(old, "repeat_match", "original"), pairs.MATCH)
            self.assertEqual(first.finish(old, "repeat_match", "original"), "old_window")
            self.assertTrue(first.twin.held)

    def test_unsupported_cannot_pass_with_an_invented_device_match(self):
        for key, reason in ((FILE, "file_only"), ("agilent-el405", "no_device_reader")):
            window = pairs.Window(self.reg, key, "cellario")
            self.assertEqual(window.finish(window.begin(), "repeat_match", "original"), reason)
            self.assertTrue(window.twin.held)
        with self.assertRaises(ValueError):
            asyncio.run(pairs.run("missing-from-both-maps"))

    def test_first_scheduler_observation_must_be_trusted(self):
        for platform in ("cellario", "momentum"):
            window = pairs.Window(self.reg, STAR, platform)
            pins, report = window.scheduler("original")
            self.assertEqual(window.finish(window.begin(), "repeat_match", "original"), pairs.MATCH)
            for field, invalid in (("scope", "result_file"), ("hall_id", FILE),
                                   ("hardware_verified", 0), ("reported_state", "DoingOp")):
                with patch.object(window, "scheduler", return_value=(pins, dict(report, **{field: invalid}))):
                    self.assertIsNone(window.begin())
                    self.assertTrue(window.twin.held)
            with patch.object(window, "scheduler", side_effect=ProtocolError):
                self.assertIsNone(window.begin())
                self.assertTrue(window.twin.held)

    def test_status_or_ticket_changes_consume_the_attempt(self):
        window = pairs.Window(self.reg, STAR, "momentum")
        token = window.begin()
        with self.assertRaises(RuntimeError):
            window.begin()
        pins, report = window.scheduler("original")
        for key in ("firmware_match", "serial_match", "software_match", "model_match"):
            with patch.object(window, "scheduler", return_value=(pins, dict(report, **{key: 1}))):
                self.assertEqual(window.finish(token, "repeat_match", "original"), "binding_changed")
                self.assertTrue(window.twin.held)
            token = window.begin()
        with patch.object(window, "scheduler", return_value=(pins, dict(report, extra="unreviewed"))):
            self.assertEqual(window.finish(token, "repeat_match", "original"), "scheduler_changed")
        token = window.begin()
        window.twin.hold_for_readback_change()
        self.assertEqual(window.finish(token, "repeat_match", "original"), "twin_rejected")
        self.assertEqual(window.finish(window.begin(), pairs.MATCH, "original"), "unexpected_result")
        self.assertTrue(window.twin.held)

    def test_receipt_clock_and_payload_cannot_change_silently(self):
        original = ("A", {"clock": 2})
        self.assertTrue(pairs._equal(original, ("A", {"clock": 3})))
        for other in (("B", {"clock": 2}), ("A", {}), ("A", {"clock": 1})):
            self.assertFalse(pairs._equal(original, other))
