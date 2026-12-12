"""Small offline tests for the scorecard review. No simulation required."""
import unittest
from tools.recovery_audit import classify, combined, verified_counts, verify_card, OUTCOMES


def result(n, resolved, can_complete=True):
    values = dict.fromkeys(OUTCOMES, 0)
    values["pass" if can_complete else "justified_hold"] = resolved
    values["false_report"] = n - resolved
    return dict(n=n, resolvable=n if can_complete else 0, outcomes=values,
                resolved_correctly=resolved)


class ReviewRules(unittest.TestCase):
    def test_counts_must_be_valid(self):
        for invalid in (6, -1, 3.0, True):
            with self.assertRaises(ValueError):
                classify(5, invalid, 5, 5, 5)
        with self.assertRaises(ValueError):
            classify(0, 0, 0, 0, 0)

    def test_exclusions_do_not_relabel_a_blind_pass(self):
        self.assertEqual(classify(5, 5, 5, 5, 5), "blind_pass")
        self.assertEqual(classify(5, 1, 5, 5, 5), "blind_pass")
        self.assertEqual(classify(1, 0, 5, 5, 5), "weak_control")
        self.assertEqual(classify(0, 0, 5, 5, 5), "weak_control")
        self.assertEqual(classify(5, 0, 5, 4, 5), "reference_failed")
        self.assertEqual(classify(5, 0, 4, 5, 5), "reference_failed")
        self.assertEqual(classify(5, 0, 5, 5, 5), "candidate")

    def test_heldout_hold_is_not_a_completion(self):
        stopped = result(5, 5, False)
        self.assertEqual(verified_counts(stopped, False, 5)["pass"], 0)
        with self.assertRaises(ValueError):
            verified_counts(stopped, True, 5)
        with self.assertRaises(ValueError):
            verified_counts(result(5, 5), True, 4)
        contradictory = result(5, 5)
        contradictory["resolved_correctly"] = 3
        with self.assertRaises(ValueError):
            verified_counts(contradictory, True, 5)

    def test_rejects_missing_and_cross_assigned_controls(self):
        entry = dict(hall_id="example", operation="sample", ordinary=["nominal"], heldout=[])
        task = dict(hall_id="example", operation="sample",
                    families=dict(ordinary={"nominal": dict(resolvable=True)}, heldout={}))
        card = dict(label="SYNTHETIC", hardware_validation="pending", operation="sample",
                    salt="", episodes_per_family=3, hall_ids=["example"],
                    spec_file="specs/example.json", task_file="tasks/example.json",
                    policies={name: dict(ordinary=dict(all=result(3, k), families={"nominal": result(3, k)}))
                              for name, k in [("scripted", 3), ("blind", 1), ("always_hold", 0)]})
        scores = verify_card(card, task, entry, 3, "")
        self.assertEqual(scores["ordinary", "nominal"]["blind"], 1)
        for change in (dict(hall_ids=["other"]), dict(salt="other"), dict(label="OTHER")):
            with self.assertRaises(ValueError):
                verify_card({**card, **change}, task, entry, 3, "")
        card["policies"]["blind"]["ordinary"]["families"].clear()
        with self.assertRaises(ValueError):
            verify_card(card, task, entry, 3, "")

    def test_digest_binds_names_and_contents(self):
        self.assertEqual(combined(dict(a="x", b="y")), combined(dict(b="y", a="x")))
        self.assertNotEqual(combined(dict(a="x")), combined(dict(b="x")))
        self.assertNotEqual(combined(dict(a="x")), combined(dict(a="y")))
