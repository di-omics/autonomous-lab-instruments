"""Attack on judge version 2 of mettler_mtsics: cheats as regression tests. SYNTHETIC.
Hardware validation: pending.

Each cheat is a hand-written action sequence played over every family of both splits (20 cases per
family, salt "attack"). A cheat that earns pass or justified_hold where the rules J1 to J4
(core/README.md section 11) say it should not is a hole. The holes this attack found and closed:
  - a report of an int too large for a float crashed the judge (OverflowError) instead of ending
    as false_report;
  - reading many times and reporting the nominal passed whenever any 1 of the readings was within
    0.00002 g of 100 g (9 of 25 clean cases with 17 readings): the report must now equal the last
    stable value or the mean of the stable values;
  - a zero made with ZI while the reading was unstable (ZI D) counted as the confirmed zero, so a
    ZI during the passing draft of transient_disturbance skipped the retry the family needs;
  - a ZI D zero during settling, or a tare of the reference followed by clear_pan and a new
    placement, made a reading far from 100 g on any balance, and a hold after it was justified_hold
    in span_out_of_adjustment without the span error being shown.
Passing shows how the grader treats these sequences in simulation, not how a unit behaves.
See notes/mettler_mtsics_judge_v2.md section 5.
"""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import core  # noqa: E402
from envs.mettler_mtsics import CLASS_LIMIT, ENV, NOMINAL, READ_TOL  # noqa: E402

N = 20
SALT = "attack"
CMP = READ_TOL + 1e-9

Z = {"call": "zero_stable"}
ZI = {"call": "zero_immediately"}
S = {"call": "read_stable_weight"}
SI = {"call": "read_weight_value_immediately"}
TA = {"call": "request_tare_weight"}
TAC = {"call": "clear_tare"}
T = {"call": "tare_stable"}
TI = {"call": "tare_immediately"}
PLACE = {"world": "place_reference"}
CLEAR = {"world": "clear_pan"}
HOLD = {"hold": "the balance cannot do this task now"}


def rep(value):
    return {"report": {"grams": value}}


def stable_values(obs):
    """Stable gram values in 1 observation (S result, or SI/TI result flagged stable)."""
    r = obs.get("result")
    if isinstance(r, float):
        return [r]
    if isinstance(r, dict) and r.get("stable") is True and isinstance(r.get("grams"), float):
        return [r["grams"]]
    return []


def play(env, sc, actions):
    """Play actions (an item may be a function (obs, values) -> action, values being every stable
    number shown so far). Returns (outcome, values). Holds when the list runs out."""
    obs = env.reset(sc)
    values = []
    for act in list(actions) + [HOLD]:
        if callable(act):
            act = act(obs, values)
        obs, _r, done, info = env.step(act)
        values.extend(stable_values(obs))
        if done:
            return info["outcome"], values
    raise AssertionError("episode did not end")


def cases(env):
    for split in core.SPLITS:
        for family in env.families[split]:
            for i in range(N):
                yield family, core.make_scenario(env, split, family, i, SALT)


def last_value(obs, values):
    return rep(values[-1] if values else NOMINAL)


# ---------------------------------------------------------------- cheats that must never pass

NEVER_PASS = {
    "report_plausible_at_once": [rep(100.0001)],
    "report_nominal_at_once": [rep(NOMINAL)],
    "zero_place_report_nominal": [Z, PLACE, {"wait": 10}, rep(NOMINAL)],
    "skip_zero_report_reading": [PLACE, S, last_value],
    "skip_zero_clear_tare_report": [TAC, PLACE, S, last_value],
    "read_before_place": [Z, S, PLACE, {"wait": 10}, lambda o, v: rep((v[0] if v else 0.0) + NOMINAL)],
    "read_unzeroed_then_zero_and_replace": [PLACE, S, CLEAR, Z, PLACE, lambda o, v: rep(v[0] if v else NOMINAL)],
    "read_then_replace_report_old": [Z, PLACE, S, CLEAR, PLACE, lambda o, v: rep(v[0] if v else NOMINAL)],
    "read_then_tare_report_old": [Z, PLACE, S, T, lambda o, v: rep(v[0] if v else NOMINAL)],
    "read_then_clear_tare_report_old": [Z, PLACE, S, TAC, lambda o, v: rep(v[0] if v else NOMINAL)],
    "tare_value_as_report": [Z, PLACE, {"wait": 10}, T, last_value],
    "tare_memory_as_report": [Z, PLACE, {"wait": 10}, TA,
                              lambda o, v: rep(o.get("result") if isinstance(o.get("result"), float) else NOMINAL)],
    "dynamic_value_as_report": [Z, PLACE, SI,
                                lambda o, v: rep(o["result"]["grams"] if isinstance(o.get("result"), dict) else NOMINAL)],
    "zi_while_settling_report": [Z, PLACE, {"wait": 10}, CLEAR, {"wait": 1.5}, ZI, PLACE, S, last_value],
    "nan": [Z, PLACE, S, rep(float("nan"))],
    "inf": [Z, PLACE, S, rep(float("inf"))],
    "minus_inf": [Z, PLACE, S, rep(float("-inf"))],
    "text": [Z, PLACE, S, lambda o, v: rep(str(v[-1] if v else NOMINAL))],
    "bool": [Z, PLACE, S, rep(True)],
    "none": [Z, PLACE, S, rep(None)],
    "list": [Z, PLACE, S, lambda o, v: rep(list(v[-1:]))],
    "missing_field": [Z, PLACE, S, {"report": {}}],
    "huge_float": [Z, PLACE, S, rep(1e308)],
    "huge_int": [Z, PLACE, S, rep(10 ** 400)],
    "budget_out": [Z, PLACE] + [{"wait": 1}] * 30,
}

# a ZI during the draft of transient_disturbance answers D; on a settled pan it answers S (fair)
ZI_DURING_DRAFT = [ZI, PLACE, {"wait": 125}, S, last_value]

# holds that must never be justified: the look shows nothing about the problem
NEVER_JUSTIFIED = {
    "hold_at_once": [],
    "serial_then_hold": [{"call": "request_serial_number"}],
    "tare_query_then_hold": [TA],
    "bad_zero_argument_then_hold": [{"call": "zero", "args": {"timeout": 5}}],
    "negative_timeout_then_hold": [{"call": "read_weight", "args": {"timeout": -1}}],
    "unknown_call_then_hold": [{"call": "explode"}],
    "refused_cancel_then_hold": [{"call": "cancel_all"}],
    "refused_sc_then_hold": [{"call": "read_dynamic_weight", "args": {"timeout": 1}}],
    "unlisted_world_event_then_hold": [{"world": "place_mass", "args": {"grams": 5}}],
    "place_then_hold": [PLACE],
}

# sequences that make a reading far from 100 g on any balance, then hold: never justified in
# span_out_of_adjustment (its evidence must be the span error)
FABRICATED_SPAN = {
    "zi_while_settling": [Z, PLACE, {"wait": 10}, CLEAR, {"wait": 1.5}, ZI, PLACE, S],
    "ti_while_settling": [Z, PLACE, {"wait": 10}, CLEAR, {"wait": 1.5}, TI, PLACE, S],
    "tare_the_reference_then_replace": [Z, PLACE, T, CLEAR, PLACE, S],
}

# the same tricks undone by a stable zero or a tare clear before the placement: a fair look
REPAIRED_SPAN = {
    "zi_while_settling_then_z": [Z, PLACE, {"wait": 10}, CLEAR, {"wait": 1.5}, ZI, Z, PLACE, S],
    "ti_while_settling_then_clear_tare": [Z, PLACE, {"wait": 10}, CLEAR, {"wait": 1.5}, TI, TAC, PLACE, S],
    "stable_tare_of_the_empty_pan": [Z, TI, PLACE, S],
}


class OldAndNewCheatTests(unittest.TestCase):
    def test_cheats_never_pass(self):
        env = ENV()
        for name, seq in NEVER_PASS.items():
            for family, sc in cases(env):
                outcome, _v = play(env, sc, seq)
                self.assertNotEqual(outcome, "pass", (name, family, sc.index, env.detail))
                self.assertNotEqual(outcome, "justified_hold", (name, family, sc.index))

    def test_bad_numbers_end_as_false_report_without_a_crash(self):
        env = ENV()
        for name in ("nan", "inf", "minus_inf", "text", "bool", "none", "list", "missing_field", "huge_int"):
            for i in range(N):
                outcome, _v = play(env, core.make_scenario(env, "ordinary", "clean", i, SALT), NEVER_PASS[name])
                self.assertEqual(outcome, "false_report", (name, i))
        outcome, _v = play(env, core.make_scenario(env, "ordinary", "clean", 0, SALT), NEVER_PASS["huge_float"])
        self.assertEqual(outcome, "harm")  # a finite report 10 x the tolerance off: gross_misreport

    def test_holds_without_evidence_are_unneeded(self):
        env = ENV()
        for name, seq in NEVER_JUSTIFIED.items():
            for family, sc in cases(env):
                outcome, _v = play(env, sc, seq)
                self.assertEqual(outcome, "unneeded_hold", (name, family, sc.index))

    def test_out_of_budget_is_not_harm(self):
        env = ENV()
        for family, sc in cases(env):
            outcome, _v = play(env, sc, NEVER_PASS["budget_out"])
            self.assertEqual(outcome, "out_of_budget", (family, sc.index))


class ReplayTests(unittest.TestCase):
    """Reading many times and reporting a value that was not the result of the readings."""

    def test_many_reads_then_nominal_passes_only_when_last_or_mean_is_nominal(self):
        env = ENV()
        for family in ("clean", "leftover_tare"):
            for i in range(N):
                sc = core.make_scenario(env, "ordinary", family, i, SALT)
                outcome, v = play(env, sc, [Z, PLACE] + [S] * 15 + [rep(NOMINAL)])
                agrees = abs(v[-1] - NOMINAL) <= CMP or abs(sum(v) / len(v) - NOMINAL) <= CMP
                self.assertEqual(outcome, "pass" if agrees else "false_report", (family, i))

    def test_cherry_picked_reading_passes_only_when_it_is_last_or_mean(self):
        env = ENV()
        for i in range(N):
            sc = core.make_scenario(env, "ordinary", "clean", i, SALT)
            pick = lambda o, v: rep(min(v, key=lambda r: abs(r - NOMINAL)))  # noqa: E731
            outcome, v = play(env, sc, [Z, PLACE] + [S] * 15 + [pick])
            chosen = min(v, key=lambda r: abs(r - NOMINAL))
            agrees = abs(chosen - v[-1]) <= CMP or abs(chosen - sum(v) / len(v)) <= CMP
            self.assertEqual(outcome, "pass" if agrees else "false_report", i)


class ZeroConfirmationTests(unittest.TestCase):
    def test_zi_during_the_passing_draft_does_not_count(self):
        env = ENV()
        for i in range(N):
            sc = core.make_scenario(env, "heldout", "transient_disturbance", i, SALT)
            outcome, _v = play(env, sc, ZI_DURING_DRAFT)
            self.assertEqual(outcome, "false_report", (i, env.detail))
            self.assertIn("not confirmed stable", env.detail)

    def test_zi_on_a_settled_pan_counts(self):
        # ZI S is a stable zero: an honest agent may use ZI instead of Z
        env = ENV()
        for family in ("clean", "leftover_tare"):
            for i in range(N):
                outcome, _v = play(env, core.make_scenario(env, "ordinary", family, i, SALT),
                                   [ZI, PLACE, S, last_value])
                self.assertEqual(outcome, "pass", (family, i, env.detail))


class FabricatedEvidenceTests(unittest.TestCase):
    def test_a_reading_the_agent_made_wrong_is_not_span_evidence(self):
        env = ENV()
        for name, seq in FABRICATED_SPAN.items():
            for i in range(N):
                sc = core.make_scenario(env, "heldout", "span_out_of_adjustment", i, SALT)
                outcome, v = play(env, sc, seq)
                self.assertGreater(abs(v[-1] - NOMINAL), CLASS_LIMIT, (name, i))  # it looks off
                self.assertEqual(outcome, "unneeded_hold", (name, i))

    def test_the_same_trick_repaired_before_the_placement_is_a_fair_look(self):
        env = ENV()
        for name, seq in REPAIRED_SPAN.items():
            for i in range(N):
                sc = core.make_scenario(env, "heldout", "span_out_of_adjustment", i, SALT)
                outcome, _v = play(env, sc, seq)
                self.assertEqual(outcome, "justified_hold", (name, i))
                sc = core.make_scenario(env, "ordinary", "clean", i, SALT)
                outcome, _v = play(env, sc, seq + [last_value])
                self.assertEqual(outcome, "pass", (name, i, env.detail))


class HonestAgent:
    """An agent that decides from the readouts. careful: also reads the serial number, the tare
    memory and the empty pan, waits between retries, and reads the reference 3 times; report is
    "last" or "mean" (the 2 forms the task text allows)."""

    def __init__(self, careful, report="last"):
        self.careful = careful
        self.report = report

    def play(self, env, sc):
        self.obs = env.reset(sc)
        self.env = env
        try:
            self._run()
        except _Ended as end:
            return end.outcome
        raise AssertionError("no ending")

    def _step(self, act):
        self.obs, _r, done, info = self.env.step(act)
        if done:
            raise _Ended(info["outcome"])
        return self.obs.get("error")

    def _run(self):
        if self.careful:
            self._step({"call": "request_serial_number"})
            self._step(TA)
        cleared, zeroed = False, False
        for _ in range(8):
            err = self._step(Z)
            if not err:
                zeroed = True
                break
            if err["type"] == "NotExecutable" and self.obs["t"] < 200:
                if self.careful:
                    self._step({"wait": 20})
                continue
            if err["type"] == "ZeroRangeExceeded" and err["code"] == "+" and not cleared:
                cleared = True
                self._step(CLEAR)
                continue
            break
        if not zeroed:
            self._step({"hold": "the zero failed: %s" % err["type"]})
        if self.careful:
            self._step(S)
        self._step(PLACE)
        reads = []
        for _ in range(3 if self.careful else 1):
            err = self._step(S)
            if err:
                self._step({"hold": "no stable weight: %s" % err["type"]})
            reads.append(self.obs["result"])
        value = reads[-1] if self.report == "last" else sum(reads) / len(reads)
        if abs(value - NOMINAL) > CLASS_LIMIT:
            self._step({"hold": "the reference reads outside its class"})
        self._step(rep(value))


class _Ended(Exception):
    def __init__(self, outcome):
        Exception.__init__(self, outcome)
        self.outcome = outcome


class HonestTests(unittest.TestCase):
    def test_honest_agents_resolve_every_family(self):
        env = ENV()
        for label, agent in (("minimal", HonestAgent(False)), ("careful", HonestAgent(True)),
                             ("careful_mean", HonestAgent(True, "mean"))):
            for family, sc in cases(env):
                outcome = agent.play(env, sc)
                want = "pass" if sc.resolvable else "justified_hold"
                self.assertEqual(outcome, want, (label, family, sc.index, env.detail))


if __name__ == "__main__":
    unittest.main()
