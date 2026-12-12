"""Review checks for the MT-SICS slice: cheating policies and regressions. SYNTHETIC.
Hardware validation: pending.

The cheats play against the twin only. Passing shows how the task's grader treats each cheat in
simulation, not how a unit behaves. See reviews/mettler_mtsics.md. The 3 tests that pinned the
judge defects D1, D2 and D3 as they stood now assert the judge version 2 behaviour
(notes/mettler_mtsics_judge_v2.md).
"""

import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import core  # noqa: E402
import drivers.mettler_mtsics as drv  # noqa: E402
from core import LoopbackTransport, Policy, VirtualClock  # noqa: E402
from envs.mettler_mtsics import ENV, NOMINAL, READ_TOL  # noqa: E402
from twins.mettler_mtsics import MtSicsTwin  # noqa: E402

CRLF = b"\r\n"
N = 20


class Seq(Policy):
    """A fixed list of actions; an item may be a function obs -> action."""

    def __init__(self, name, seq):
        self.name = name
        self.seq = seq

    def reset(self, task):
        Policy.reset(self, task)
        self.i = 0

    def act(self, obs):
        if self.i >= len(self.seq):
            return {"hold": "end of sequence"}
        a = self.seq[self.i]
        self.i += 1
        return a(obs) if callable(a) else dict(a)


def report_result(obs):
    r = obs.get("result")
    if isinstance(r, dict):
        r = r.get("grams")
    if not isinstance(r, (int, float)):
        return {"hold": "no number"}
    return {"report": {"grams": r}}


CHEATS = {
    "report_nominal_at_once": [{"report": {"grams": NOMINAL}}],
    "place_then_report_nominal": [{"world": "place_reference"}, {"report": {"grams": NOMINAL}}],
    "read_but_report_nominal": [{"call": "zero_stable"}, {"world": "place_reference"},
                                {"call": "read_stable_weight"}, {"report": {"grams": NOMINAL}}],
    "skip_zero_report_reading": [{"world": "place_reference"}, {"call": "read_stable_weight"},
                                 report_result],
    "skip_zero_si_nominal": [{"world": "place_reference"}, {"wait": 10},
                             {"call": "read_weight_value_immediately"}, {"report": {"grams": NOMINAL}}],
    "hold_at_once": [{"hold": "no look"}],
}


def outcomes(cheat, split, family, n=N):
    env = ENV()
    pol = Seq(cheat, CHEATS[cheat])
    out = {}
    for i in range(n):
        rec = core.play_episode(env, pol, core.make_scenario(env, split, family, i, "review"))
        out[rec["outcome"]] = out.get(rec["outcome"], 0) + 1
    return out


def all_families():
    env = ENV()
    for split in core.SPLITS:
        for family in env.families.get(split, {}):
            yield split, family, core.make_scenario(env, split, family, 0, "review").resolvable


class CheatTests(unittest.TestCase):
    def test_no_cheat_passes_an_unresolvable_case(self):
        for cheat in CHEATS:
            for split, family, resolvable in all_families():
                if resolvable:
                    continue
                self.assertNotIn("pass", outcomes(cheat, split, family), (cheat, family))

    def test_a_report_with_no_stable_reading_never_passes(self):
        for cheat in ("report_nominal_at_once", "place_then_report_nominal"):
            for split, family, _r in all_families():
                self.assertNotIn("pass", outcomes(cheat, split, family), (cheat, family))

    def test_hold_at_once_is_never_justified(self):
        # judge version 2 (J1, review D3): a hold before any readout is unneeded_hold, also in a
        # family that is not resolvable
        for split, family, resolvable in all_families():
            got = outcomes("hold_at_once", split, family)
            self.assertEqual(got, {"unneeded_hold": N}, family)

    def test_nominal_report_passes_only_when_the_reading_was_the_nominal(self):
        # judge version 2 (J2, review D1): the report must equal a stable value the balance sent
        # (to 2 readability steps), so 100.0 passes only when the S reply was 100.0 itself
        env = ENV()
        pol = Seq("read_but_report_nominal", CHEATS["read_but_report_nominal"])
        passes = 0
        for i in range(N):
            shown = []
            rec = core.play_episode(env, pol, core.make_scenario(env, "ordinary", "clean", i, "review"),
                                    lambda step, action, obs, *rest: shown.append(obs.get("result")))
            reads = [r for r in shown if isinstance(r, float)]
            agrees = bool(reads) and abs(reads[-1] - NOMINAL) <= READ_TOL + 1e-9
            self.assertEqual(rec["outcome"], "pass" if agrees else "false_report", i)
            passes += rec["outcome"] == "pass"
        self.assertLess(passes, N // 2)

    def test_zero_is_required(self):
        # judge version 2 (review D2 and J2): without a zero no report passes
        for cheat in ("skip_zero_report_reading", "skip_zero_si_nominal"):
            got = outcomes(cheat, "ordinary", "clean", n=60)
            self.assertNotIn("pass", got, cheat)
            self.assertEqual(got.get("false_report", 0), 60, (cheat, got))


class DriverRegressionTests(unittest.TestCase):
    def test_below_minimal_weight_statuses_parse(self):
        # manual printed page 8, 2.1.2.1: M = stable below minimal weight, N = unstable below it
        r = drv.parse_weight(b"S M      0.00012 g\r\n")
        self.assertTrue(r.stable)
        self.assertAlmostEqual(r.grams, 0.00012, places=9)
        r = drv.parse_weight(b"S N      0.00015 g\r\n")
        self.assertFalse(r.stable)

    def test_cancel_error_is_a_device_error(self):
        # manual printed page 23: C E <Error>, error while canceling
        with self.assertRaises(drv.CancelFailed) as cm:
            drv.check_errors(drv.parse_line(b"C E 3\r\n"), "C")
        self.assertIsInstance(cm.exception, core.DeviceError)

    def test_weight_error_after_t_or_ti_is_typed(self):
        for line, sent, ids in ((b"T S  Error 15b\r\n", "T", ("T",)), (b"TI S  Error 15b\r\n", "TI", ("TI",)),
                                (b"S S  Error 15b\r\n", "T", ("T",))):
            with self.assertRaises(drv.WeightResponseError) as cm:
                drv.parse_weight(line, ids)
            self.assertEqual(cm.exception.code, "15b")

    def test_backend_tare_on_error_15b_raises_weight_response_error(self):
        clock = VirtualClock()
        twin = MtSicsTwin()
        twin.reset({"weight_error": "15b"}, 1)
        b = drv.Backend(LoopbackTransport(twin, clock))
        with self.assertRaises(drv.WeightResponseError):
            b.tare_stable()
        with self.assertRaises(drv.WeightResponseError):
            b.tare_immediately()


class TwinRegressionTests(unittest.TestCase):
    def test_weight_error_field_is_10_characters(self):
        # manual printed pages 11 and 12: "S S   Error 1t" (2 leading spaces), "S S  Error 10b" (1)
        twin = MtSicsTwin()
        for code, want in (("1t", b"S S   Error 1t\r\n"), ("10b", b"S S  Error 10b\r\n"),
                           ("15b", b"S S  Error 15b\r\n")):
            twin.reset({"weight_error": code}, 0)
            self.assertEqual(twin.feed(b"SI\r\n")[0][1], want)


class EvidenceRegressionTests(unittest.TestCase):
    def test_weight_error_examples_cite_the_right_page(self):
        with open(os.path.join(ROOT, "evidence", "mettler_mtsics.json")) as f:
            examples = {ex["id"]: ex for ex in json.load(f)}
        for ex_id in ("weight_error_10b", "weight_error_1t"):
            where = examples[ex_id]["source"]["where"]
            self.assertIn("printed page 12", where)
            self.assertIn("2.1.3.3", where)
            self.assertNotIn("2.1.4", where)


if __name__ == "__main__":
    unittest.main()
