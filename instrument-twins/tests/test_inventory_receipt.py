import json
import unittest
from tools.verify_inventory import run, checked_counts, RECEIPT


class InventoryReceiptTests(unittest.TestCase):
    def test_each_binding_has_positive_and_negative_controls(self):
        receipt = run()
        self.assertEqual(receipt, json.loads(RECEIPT.read_bytes()))
        self.assertEqual(receipt["entries"], 68)
        self.assertEqual(receipt["counts"]["matched"], 68)
        self.assertEqual(receipt["hardware_runs"], 0)

    def test_missing_or_misassigned_controls_do_not_count(self):
        items = [("a", "matched"), ("a", "rejected"), ("a", "error")]
        for bad in (items[:2], items[1:], items + [items[0]], items + [("b", "matched")],
                    items + [("a", "skip")]):
            with self.assertRaises(ValueError):
                checked_counts(bad, {"a"})


class PortableReleaseTests(unittest.TestCase):
    def test_coverage_links_replay_to_exact_ids(self):
        import csv
        import io
        from tools.check_release import inventory_report, COVERAGE, BackendRegistry
        reg = BackendRegistry()
        checks = json.loads(RECEIPT.read_bytes())["by_id"]
        data = inventory_report(reg, checks)
        self.assertEqual(data, COVERAGE.read_bytes())
        rows = list(csv.DictReader(io.StringIO(data.decode("utf-8")), delimiter="\t"))
        self.assertEqual([r["hall_id"] for r in rows], sorted(reg.entries))
        self.assertEqual({r["hall_id"] for r in rows if r["batch_synthetic_matches"]}, set(checks))
        self.assertTrue(all(not r["adapter_scope"] for r in rows if r["coverage"] == "observation_only"))
        self.assertEqual(sum(int(r["adapter_checks"]) for r in rows), 1103)
        self.assertEqual(sum(int(r["adapter_checks"]) > 0 for r in rows), 403)
        self.assertTrue(all((int(r["adapter_checks"]) == 0) == (r["coverage"] == "observation_only") for r in rows))
        key = next(iter(checks))
        with self.assertRaises(ValueError):
            inventory_report(reg, {key: dict(checks[key], adapter="wrong")})

    def test_replay_requires_identical_outcomes_and_provenance(self):
        from tools.check_release import compare_replay, RESULTS
        card = json.loads((RESULTS / "scorecard.json").read_bytes())
        compare_replay(card, dict(card, python_version="another release"))
        for changes in (dict(hardware_runs=1), dict(passed=0), dict(false_accepts=1),
                        dict(episodes_jsonl_sha256="bad"), dict(by_instrument={})):
            with self.assertRaises(ValueError):
                compare_replay(card, dict(card, **changes))
        # Another math library may change the raw log's last digits, never an outcome.
        compare_replay(card, dict(card, episodes_jsonl_sha256="other digits"), same_math=False)
        with self.assertRaises(ValueError):
            compare_replay(card, dict(card, inspections=0), same_math=False)
