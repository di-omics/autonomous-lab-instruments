"""The first 85 checks include honest holds. Never substitute a scheduler snapshot."""
import asyncio
import unittest

from fleet.backends import BackendRegistry
from tests.test_device_bindings import paired_ids
from tools import check_readback_recovery as coverage


class ReadbackRecovery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registry = BackendRegistry()
        cls.key = "analytik-jena-biometra-trobot"

    def test_all_leads_and_supplemental_bindings(self):
        data, stats = coverage.build()
        self.assertEqual(coverage.TABLE.read_bytes(), data)
        all_keys = [r.split("\t")[0] for r in data.decode().splitlines()[1:]]
        self.assertEqual(set(all_keys), set(coverage.index()) | paired_ids(self.registry))
        self.assertEqual(len(set(all_keys)), len(all_keys))
        self.assertEqual(sum(stats["original_85"].values()), 85)
        self.assertEqual(stats["synthetic_reads"], 5 * len(paired_ids(self.registry)))
        self.assertNotIn(b"serial", data.splitlines()[0])

    def test_unavailable_and_data_only_cannot_borrow_scheduler_status(self):
        for key, reason in [("agilent-el405", "no_reader"), ("sartorius-octet-rh96", "file_only")]:
            row, = asyncio.run(coverage.run(key))
            self.assertEqual(row["scheduler_case"], 1)
            self.assertEqual(row["result"], "held_" + reason)
            self.assertEqual(row["synthetic_reads"], 0)
            self.assertTrue(row["events"][0]["held"])

    def test_trace_has_two_fresh_reads_after_fault(self):
        row, = asyncio.run(coverage.run(self.key))
        self.assertEqual(row["synthetic_reads"], 5)
        self.assertEqual([r["held"] for r in row["events"]], [True, False, True, True, True, False])
        self.assertEqual(row["events"][2]["result"], "reader_rejected")
        self.assertEqual(row["events"][3]["result"], "stale_rejected")

    def setup_trial(self):
        trial = coverage.Trial(self.registry, self.key)
        receipt = dict(hall_id=self.key, signal=1, host_read_utc="2025-01-01T01:05:00+00:00")
        trial._ticket = trial.twin.sample()
        trial.accept("start", receipt, trial._ticket)
        self.assertTrue(trial.twin.held)
        return trial, receipt

    def test_comparison_ignores_only_valid_observation_times(self):
        for change, reason in [({"signal": True}, "inconsistent"), ({"signal": 1.0}, "inconsistent"),
                               ({"signal": float("nan")}, "invalid_record"),
                               ({"hardware_verified": True}, "invalid_record"),
                               ({"hall_id": "other"}, "invalid_record"),
                               ({"host_read_utc": "2025-01-01T01:04:59+00:00"}, "clock_regression"),
                               ({"host_read_utc": "2025-01-01T01:05:00"}, "invalid_record"),
                               ({"host_read_utc": "2025-01-01T01:05:00+01:00"}, "invalid_record"),
                               ({"host_read_utc": "2025-01-01T01:05:01+00:00"}, "repeat_match")]:
            trial, receipt = self.setup_trial()
            trial._ticket = trial.twin.sample()
            trial.accept("second", dict(receipt, **change), trial._ticket)
            self.assertEqual(trial.trace[-1]["result"], reason)
            self.assertEqual(trial.twin.held, reason != "repeat_match")

    def test_missing_time_and_changed_report_never_rebase(self):
        trial, row = self.setup_trial()
        for item in (dict(signal=1, hall_id=self.key), dict(row, signal=2), dict(row, signal=2), row):
            trial._ticket = trial.twin.sample()
            trial.accept("second", item, trial._ticket)
            self.assertTrue(trial.twin.held)
        trial._ticket = trial.twin.sample()
        trial.accept("second", row, trial._ticket)
        self.assertFalse(trial.twin.held)

    def test_cross_session_ticket_invalidates_pending_read(self):
        trial, row = self.setup_trial()
        other = self.registry.session(self.key).sample()
        ticket = trial._ticket = trial.twin.sample()
        for replay in (other, ticket, None):
            trial.accept("stale", row, replay)
            self.assertTrue(trial.twin.held)
            self.assertEqual(trial.trace[-1]["result"], "wrong_ticket")
