"""Replay controls independent of any physical SDK or export format."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bench_worlds import TWINS
from bench_worlds.report import evidence, read_results
from fleet.backends import BackendRegistry
from fleet.observations import ObservationBackend
from tools.check_world_records import OUT, ROOT, build, exercise, _payload, _sample, FORMATS


class WorldRecords(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registry = BackendRegistry()
        cls.key, cls.other = sorted(cls.registry.entries)[:2]

    def test_every_id_and_receipt(self):
        data, totals = build()
        self.assertEqual(data, OUT.read_bytes())
        self.assertEqual(totals, dict(entries=775, reports=2325, holds=2325, rejected=18600,
                                      importer_checks=23250, hardware_runs=0, label="SYNTHETIC"))
        rows = read_results(OUT, "hall_id")
        self.assertEqual(len({r["trace_sha256"] for r in rows.values()}), len(TWINS))
        self.assertEqual(set(rows), set(self.registry.entries))

    def test_same_importer_for_memory_and_saved_captures(self):
        with TemporaryDirectory() as folder:
            for key in (self.key, "opentrons-flex"):
                for case in ("nominal", "instrument_fault"):
                    backend, record = _sample(self.registry, key, case)
                    for fmt in FORMATS:
                        raw = _payload(record, fmt)
                        path = Path(folder) / ("capture" + fmt)
                        path.write_bytes(raw)
                        self.assertEqual(backend.read_payload(raw, suffix=fmt), backend.read(path))

    def test_reject_false_positive_and_unrelated_failure(self):
        original = ObservationBackend.read_payload
        def bypass(backend, payload, **kwargs):
            if self.other.encode() in payload:
                return {}
            return original(backend, payload, **kwargs)
        with patch.object(ObservationBackend, "read_payload", bypass), self.assertRaisesRegex(
                AssertionError, "accepted invalid .json other_id"):
            exercise(self.registry, self.key, self.other)
        with patch.object(ObservationBackend, "read_payload", side_effect=ValueError("bad parser")), \
                self.assertRaisesRegex(AssertionError, "rejected unexpectedly"):
            exercise(self.registry, self.key, self.other)

    def test_stale_tables_cannot_claim_coverage(self):
        ref = read_results(ROOT / "fleet/results/instrument_results.tsv", "id")[self.key]
        row = read_results(OUT, "hall_id")[self.key]
        self.assertEqual(evidence(self.key, ref, row), (48, 30))
        for change in ({"hall_id":self.other}, {"hardware_runs":"1"}, {"rejected":"23"}, {"trace_sha256":""}):
            with self.assertRaises(ValueError):
                evidence(self.key, ref, dict(row, **change))
        with self.assertRaises(ValueError):
            evidence(self.key, dict(ref, passed="47"), row)
        with TemporaryDirectory() as folder:
            partial = Path(folder) / "incomplete.tsv"
            partial.write_text("hall_id\n" + self.key + "\n" + self.key + "\n")
            with self.assertRaises(ValueError):
                read_results(partial, "hall_id")
