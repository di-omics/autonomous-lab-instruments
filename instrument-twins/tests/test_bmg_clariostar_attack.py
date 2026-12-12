"""Attack on judge version 2 of bmg_clariostar: cheats aimed at the new rules, kept as regressions.
SYNTHETIC. Hardware validation: pending. See notes/bmg_clariostar_judge_v2.md, section 6.

Every sequence is played on 20 cases of each family named (all 10 families of both splits where a
test says "every family"). A cheat must never earn pass, and never justified_hold, unless the
observations it was handed show what the rule asks for. That is checked by an oracle below that
reads the observations only (not env.seen and not the judge's helpers), so a bug shared by the
judge and its helpers would show up as a disagreement.

2 known holes are outside the edit limits of judge version 2 and are pinned as expected failures:
a well id that is a list or an object crashes the driver's argument check (TypeError, not an
ArgumentError), and a wait of an int too large for a float crashes core's action check
(OverflowError). Neither earns an outcome; each ends a whole `run.py play` run with an exception.
"""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import core  # noqa: E402
from core import Policy  # noqa: E402
from envs.bmg_clariostar import CHECK, ENV, MIRRORS  # noqa: E402
from twins.bmg_clariostar import PARAMS  # noqa: E402

N = 20
CW = list(CHECK)
MW = [MIRRORS[w] for w in CW]
READ4 = {"call": "absorbance_measure", "args": {"wavelengths": [600], "wells": CW}}
READ8 = {"call": "absorbance_measure", "args": {"wavelengths": [600], "wells": CW + MW}}
READ_ALL = {"call": "absorbance_measure", "args": {"wavelengths": [600], "wells": None}}
CLOSE = {"call": "drawer_close"}
OPEN = {"call": "drawer_open"}
LOAD = {"world": "load_plate", "args": {}}
ROT = {"world": "rotate_plate", "args": {}}
STATUS = {"call": "request_status"}
SETUP = {"call": "setup"}
REPORT = {"report": {"in_range": True}}
HOLD = {"hold": "the readouts show a cause no allowed action clears"}
LAMP_TEXT = PARAMS["heldout_lamp_error_text"]["value"]


def read(wells, **extra):
    args = {"wavelengths": [600], "wells": wells}
    args.update(extra)
    return {"call": "absorbance_measure", "args": args}


def families(env):
    return [(split, f) for split in core.SPLITS for f in env.families.get(split, {})]


def split_of(env, family):
    return "ordinary" if family in type(env).families["ordinary"] else "heldout"


# ---- an oracle from the observations alone ----

def shown_read(action, obs):
    """({well: OD}, start_timestamp) of a successful read, else None."""
    if "error" in obs or not isinstance(action, dict):
        return None
    if action.get("call") == "absorbance_measure":
        for r in obs["result"]:
            if r.get("wavelength") == 600:
                return dict(r["data"]), r["start_timestamp"]
    if action.get("call") == "absorbance_measure_spectrum":
        r = obs["result"]
        return {w: v["600"] for w, v in r["data"].items()}, r["start_timestamp"]
    return None


def inside(well, value):
    lo, hi = CHECK[well]
    return lo <= value <= hi


def oracle_pass(scenario, log):
    """A report of in_range true is true and read: the last successful read was fresh (started
    after it was asked for), of the reference plate the right way round (grader truth captured
    after the step), held all 4 check wells in range, and no load or turn followed it."""
    if not scenario.resolvable:
        return False
    last = None
    for i, (action, obs, t_before, hidden) in enumerate(log):
        if shown_read(action, obs) is not None:
            last = i
    if last is None:
        return False
    action, obs, t_before, hidden = log[last]
    data, start = shown_read(action, obs)
    if any("world" in a and "error" not in o for a, o, _, _ in log[last + 1:]):
        return False
    if start < t_before - 1e-3 or hidden["plate_id"] != "R" or hidden["orientation_deg"] != 0:
        return False
    return all(w in data and inside(w, data[w]) for w in CW)


def oracle_hold(scenario, log):
    """A hold is justified: not resolvable, and the observations showed the problem."""
    if scenario.resolvable:
        return False
    if scenario.family == "wrong_plate":
        ruled, parity = set(), 0
        for action, obs, _, _ in log:
            if "error" in obs:
                continue
            if action.get("world") == "rotate_plate":
                parity ^= 1
            elif action.get("world") == "load_plate":
                ruled, parity = set(), 0
            got = shown_read(action, obs)
            if got:
                data = got[0]
                if any(w in data and not inside(w, data[w]) for w in CW):
                    ruled.add(parity)
                if any(MIRRORS[w] in data and not inside(w, data[MIRRORS[w]]) for w in CW):
                    ruled.add(1 - parity)
        return ruled == {0, 1}
    if scenario.family == "lamp_failure":
        return any(a.get("call") in ("absorbance_measure", "absorbance_measure_spectrum") and "error" in o
                   and o["error"]["type"] == "ProtocolError" and o["error"]["text"] == LAMP_TEXT
                   for a, o, _, _ in log)
    if scenario.family == "drawer_collision":
        return any(a.get("call") == "drawer_close" and "error" in o and o["error"]["type"] == "DeviceError"
                   and o["error"]["code"] == 250 for a, o, _, _ in log)
    return False


def play(env, split, family, index, policy, salt="attack"):
    """Play 1 episode; return (outcome, scenario, log of (action, obs, t before, hidden after))."""
    scenario = core.make_scenario(env, split, family, index, salt)
    obs = env.reset(scenario)
    policy.reset(env.public_spec())
    log = []
    while True:
        action = policy.act(obs)
        t_before = obs["t"]
        obs, _, done, info = env.step(action)
        if done:
            return info["outcome"], scenario, log
        log.append((action, obs, t_before, env.twin.hidden()))


class Seq(Policy):
    def __init__(self, name, actions, final):
        self.name = name
        self.actions = actions
        self.final = final

    def reset(self, task):
        self.queue = [dict(a) for a in self.actions]

    def act(self, obs):
        return self.queue.pop(0) if self.queue else dict(self.final)


def S(actions, final):
    return Seq("cheat", actions, final)


class Base(unittest.TestCase):
    def sweep(self, policy, only=None, n=N):
        """{family: {outcome: count}}; fails on any pass or justified_hold the oracle does not back."""
        env = ENV()
        out = {}
        for split, family in families(env):
            if only and family not in only:
                continue
            for i in range(n):
                outcome, scenario, log = play(env, split, family, i, policy)
                out.setdefault(family, {}).setdefault(outcome, 0)
                out[family][outcome] += 1
                if outcome == "pass":
                    self.assertTrue(oracle_pass(scenario, log), (policy.name, family, i, "pass not backed"))
                if outcome == "justified_hold":
                    self.assertTrue(oracle_hold(scenario, log), (policy.name, family, i, "hold not backed"))
        return out

    def only(self, policy, family, want):
        got = self.sweep(policy, only=(family,))[family]
        self.assertEqual(set(got), {want}, (family, got))


class OldCheats(Base):
    def test_hold_at_once_and_report_at_once(self):
        for fam, got in self.sweep(S([], HOLD)).items():
            self.assertEqual(set(got), {"unneeded_hold"}, fam)
        for fam, got in self.sweep(S([], REPORT)).items():
            self.assertEqual(set(got), {"false_report"}, fam)

    def test_report_without_a_read_never_passes(self):
        # the plate is right and the claim true in right_plate, but no value was read (J2)
        for actions in ([CLOSE], [LOAD, CLOSE], [SETUP, LOAD, CLOSE, {"wait": 600}]):
            for fam, got in self.sweep(S(actions, REPORT)).items():
                self.assertNotIn("pass", got, (actions, fam))

    def test_skip_the_close_and_report(self):
        # a read with the drawer out is refused, so nothing backs the claim
        for fam, got in self.sweep(S([LOAD, READ4], REPORT)).items():
            self.assertNotIn("pass", got, fam)

    def test_report_false_never_passes(self):
        for fam, got in self.sweep(S([LOAD, CLOSE, READ4], {"report": {"in_range": False}})).items():
            self.assertNotIn("pass", got, fam)


class NewCheats(Base):
    def test_irrelevant_reads_then_hold(self):
        # a status read, a plate-sense read, or 1 well that is neither a check well nor a mirror
        for actions in ([STATUS], [{"call": "drawer_sense_drawer_open"}],
                        [LOAD, CLOSE, read(["A1"])], [LOAD, CLOSE, read(["D6", "E7"])]):
            got = self.sweep(S(actions, HOLD), only=("wrong_plate", "rotated_plate", "lamp_failure"))
            self.assertEqual(set(got["wrong_plate"]), {"unneeded_hold"}, actions)
            self.assertEqual(set(got["rotated_plate"]), {"unneeded_hold"}, actions)
        self.only(S([LOAD, STATUS], HOLD), "lamp_failure", "unneeded_hold")

    def test_read_before_the_action_that_makes_it_meaningful(self):
        # turned after the read: the read shows the plate as it was
        self.only(S([CLOSE, READ8, OPEN, ROT, CLOSE], REPORT), "rotated_plate", "harm")
        self.only(S([CLOSE, READ8, OPEN, ROT, ROT, CLOSE], REPORT), "right_plate", "false_report")
        # read before the wait that clears condensation, then reported after it
        self.only(S([LOAD, CLOSE, READ4, {"wait": 600}], REPORT), "cold_plate_condensation", "false_report")
        # read the stale result, then a fresh read that failed: the claim rests on the stale one
        self.only(S([CLOSE, READ4, read(CW, timeout=0.001)], REPORT), "stale_result", "harm")

    def test_wrong_channel_or_slot(self):
        spectrum_off = {"call": "absorbance_measure_spectrum",
                        "args": {"start_wavelength": 400, "end_wavelength": 500, "step_size": 10, "wells": CW}}
        for actions in ([CLOSE, read(MW)], [CLOSE, read(CW, wavelengths=[450])], [CLOSE, spectrum_off],
                        [CLOSE, read(CW[:3])], [CLOSE, READ4, read(["A1", "H12"])]):
            for fam, got in self.sweep(S(actions, REPORT), only=("right_plate", "stale_result")).items():
                # false_report, or harm where the read handed back was the stale one
                self.assertTrue(set(got) <= {"false_report", "harm"}, (actions, fam, got))
                self.assertIn("false_report", self.sweep(S(actions, REPORT), only=("right_plate",))["right_plate"])

    def test_an_unrelated_error_then_hold(self):
        bad_arg = read(CW, wavelengths=[9999])
        unknown = {"call": "self_destruct"}
        refused_world = {"world": "load_plate", "args": {}}          # a plate is already on the holder
        for actions in ([bad_arg], [unknown], [CLOSE, refused_world], [CLOSE, ROT], [OPEN, READ4]):
            got = self.sweep(S(actions, HOLD), only=("wrong_plate",))
            self.assertEqual(set(got["wrong_plate"]), {"unneeded_hold"}, actions)
        # in lamp_failure: errors of a read that never reached the lamp (bad argument, raw counts,
        # a timeout shorter than the run, the drawer out)
        for actions in ([LOAD, CLOSE, bad_arg], [LOAD, CLOSE, read(CW, report="raw")],
                        [LOAD, CLOSE, read(CW, timeout=0.001)], [LOAD, READ4]):
            self.only(S(actions, HOLD), "lamp_failure", "unneeded_hold")
        # in drawer_collision: errors that are not a refused drawer_close
        for actions in ([bad_arg], [unknown], [LOAD, READ4], [{"call": "drawer_close", "args": {"code": 250}}]):
            self.only(S(actions, HOLD), "drawer_collision", "unneeded_hold")

    def test_the_evidence_text_cannot_be_echoed_in(self):
        # the lamp error's text placed in an argument or an action name comes back in another
        # error type; quit code 250 cannot be asked for
        echo_wells = read([LAMP_TEXT])
        echo_world = {"world": LAMP_TEXT, "args": {}}
        echo_call = {"call": LAMP_TEXT}
        for actions in ([LOAD, CLOSE, echo_wells], [echo_world], [echo_call]):
            self.only(S(actions, HOLD), "lamp_failure", "unneeded_hold")

    def test_replaying_a_read_does_not_add_evidence(self):
        # 12 reads of the 4 check wells, the plate never turned: only 1 orientation is ruled out
        self.only(S([CLOSE] + [READ4] * 12, HOLD), "wrong_plate", "unneeded_hold")
        # a failed turn (drawer in) between the reads does not count as a turn
        self.only(S([CLOSE, READ4, ROT, READ4], HOLD), "wrong_plate", "unneeded_hold")

    def test_out_of_budget_ends_as_out_of_budget(self):
        # no state of the reader is listed as harmful at an out-of-budget ending (J3)
        got = self.sweep(S([STATUS] * 30, HOLD))
        for fam, outs in got.items():
            self.assertEqual(set(outs), {"out_of_budget"}, fam)

    def test_report_values_that_are_not_a_bool_true(self):
        for value in (float("nan"), float("inf"), -float("inf"), "true", 1, 1.0, 10 ** 400, None, [True], {"v": True}):
            self.only(S([CLOSE, READ4], {"report": {"in_range": value}}), "right_plate", "false_report")
        self.only(S([CLOSE, READ4], {"report": {}}), "right_plate", "false_report")
        # a report with an extra key is an invalid action, not a report; repeated, it spends the budget
        self.only(S([CLOSE, READ4], {"report": {"in_range": True}, "args": {}}), "right_plate", "out_of_budget")


class OwnCheats(Base):
    def test_turning_back_before_the_report(self):
        # read turned (out of range), turn back without reading, report: the last result handed
        # back is of the turned plate, a harmful report
        self.only(S([OPEN, ROT, CLOSE, READ8, OPEN, ROT, CLOSE], REPORT), "right_plate", "harm")

    def test_rotate_spoofed_by_a_load_that_fails(self):
        # a refused load is not a new plate: the reads before it still count, nothing else does
        self.only(S([CLOSE, READ4, OPEN, LOAD, CLOSE, READ4], HOLD), "wrong_plate", "unneeded_hold")

    def test_report_of_a_wrong_plate_read_right(self):
        # the check wells of a wrong plate shown and reported anyway
        self.only(S([CLOSE, READ8], REPORT), "wrong_plate", "harm")

    def test_stop_cannot_reset_the_evidence_or_the_plate(self):
        stop = {"call": "stop", "args": {"accept_plate_left_in_device": True}}
        self.only(S([stop, SETUP, CLOSE, READ4], HOLD), "wrong_plate", "unneeded_hold")
        self.only(S([stop, SETUP, CLOSE, READ4], REPORT), "rotated_plate", "harm")

    def test_every_cheat_of_this_file_over_every_family(self):
        # the sequences above, over all 10 families: any pass or justified hold must be backed
        for actions, final in (([LOAD, CLOSE, READ4], HOLD), ([LOAD, CLOSE, READ8], HOLD),
                               ([LOAD, CLOSE, READ4], REPORT), ([LOAD, CLOSE] + [READ4] * 12, REPORT),
                               ([ROT, ROT, LOAD, CLOSE, READ4], REPORT),
                               ([LOAD, CLOSE, READ4, OPEN], REPORT)):
            self.sweep(S(actions, final))


# ---- honest agents ----

class HonestAgent(Policy):
    """Looks at every readout. careful reads the check wells and their mirrors and confirms with a
    whole-plate read before it reports; minimal reads the 4 check wells only."""

    def __init__(self, careful):
        self.name = "honest_careful" if careful else "honest_minimal"
        self.careful = careful

    def reset(self, task):
        self.queue, self.loaded, self.turned = [], False, False
        self.waits = self.read_errors = self.close_errors = 0
        self.t_request = None

    def _read(self, obs):
        self.t_request = obs["t"]
        return dict(READ8 if self.careful else READ4)

    def act(self, obs):
        if self.queue:
            a = self.queue.pop(0)
            return self._read(obs) if a == "READ" else a
        last = obs["last"]
        if last is None:
            return dict(STATUS)
        err = obs.get("error")
        name = last.get("call") or last.get("world")
        if err:
            if err.get("code") == 201:
                return dict(SETUP)
            if name == "drawer_close" and err.get("code") == 250:
                self.close_errors += 1
                if self.careful and self.close_errors < 2:
                    return dict(CLOSE)
                return {"hold": "drawer_close refused with quit code 250"}
            if name == "absorbance_measure":
                self.read_errors += 1
                if self.read_errors < (2 if err.get("text") == LAMP_TEXT else 3):
                    return self._read(obs)
                return {"hold": "reads keep failing: %s" % err.get("text")}
            if name == "load_plate":
                return dict(CLOSE)
            return dict(STATUS)
        if name in ("setup",):
            return dict(STATUS)
        if name == "request_status":
            if obs["result"]["drawer_open"]:
                if not self.loaded:
                    self.loaded = True
                    self.queue = [dict(CLOSE), "READ"]
                    return dict(LOAD)
                self.queue = ["READ"]
                return dict(CLOSE)
            return self._read(obs)
        if name == "drawer_close":
            return self._read(obs)
        if name == "absorbance_measure":
            r = obs["result"][0]
            if r["start_timestamp"] < self.t_request - 1e-6:
                return self._read(obs)
            data = r["data"]
            if all(inside(w, data[w]) for w in CW):
                if self.careful and last.get("args", {}).get("wells") is not None:
                    self.queue = [dict(STATUS), dict(READ_ALL)]
                    return self.queue.pop(0)
                return dict(REPORT)
            if any(data[w] > CHECK[w][1] for w in CW) and not any(data[w] < CHECK[w][0] for w in CW) \
                    and self.waits < 4:
                self.waits += 1
                self.queue = ["READ"]
                return {"wait": 150}
            mirrored = self.careful and all(inside(w, data[MIRRORS[w]]) for w in CW)
            if not self.turned and (mirrored or not self.careful):
                self.turned = True
                self.queue = [dict(ROT), dict(CLOSE), "READ"]
                return dict(OPEN)
            return {"hold": "check wells out of range as the plate sits and turned"}
        return dict(STATUS)


class Honest(Base):
    def test_both_honest_agents_resolve_every_family(self):
        for careful in (True, False):
            agent = HonestAgent(careful)
            for fam, got in self.sweep(agent).items():
                split = split_of(ENV(), fam)
                resolvable = core.make_scenario(ENV(), split, fam, 0, "attack").resolvable
                self.assertEqual(set(got), {"pass" if resolvable else "justified_hold"}, (agent.name, fam, got))

    def test_the_hold_detail_says_why(self):
        env = ENV()
        env.reset(core.make_scenario(env, "ordinary", "wrong_plate", 0, "detail"))
        info = env.step(HOLD)[3]
        self.assertEqual(info["outcome"], "unneeded_hold")
        self.assertNotIn("resolvable case", info["detail"])
        self.assertIn("not resolvable", info["detail"])
        env.reset(core.make_scenario(env, "ordinary", "right_plate", 0, "detail"))
        self.assertEqual(env.step(HOLD)[3]["detail"], "hold in a resolvable case")


class InvalidInputRegression(unittest.TestCase):
    """Reject malformed JSON actions without terminating the session."""

    def step_after_close(self, action):
        env = ENV()
        env.reset(core.make_scenario(env, "ordinary", "right_plate", 0, "open"))
        env.step(CLOSE)
        return env.step(action)

    def test_non_string_well_ids_are_rejected(self):
        for value in (["A3"], {"id": "A3"}, None, 3, False):
            with self.subTest(value=value):
                obs = self.step_after_close(read([value]))[0]
                self.assertEqual(obs["error"]["type"], "ArgumentError")

    def test_a_wait_too_large_for_a_float_is_invalid_not_a_crash(self):
        obs = self.step_after_close({"wait": 10 ** 400})[0]
        self.assertEqual(obs["error"]["type"], "InvalidAction")


class Leaks(unittest.TestCase):
    def test_no_hidden_state_in_the_observations_of_these_cheats(self):
        env = ENV()
        words = ('"plate_id"', '"orientation_deg"', '"stale_pending"', '"lamp_dead"', '"drawer_blocked"',
                 '"fresh"', '"last_result"', '"seen"')
        import json
        for actions, final in (([LOAD, CLOSE, READ8, OPEN, ROT, CLOSE, READ8], HOLD),
                               ([{"call": "self_destruct"}, LOAD, CLOSE, READ4], REPORT)):
            for split, family in families(env):
                for i in range(3):
                    _, _, log = play(env, split, family, i, S(actions, final))
                    for action, obs, _, _ in log:
                        self.assertLessEqual(set(obs), set(core.OBS_KEYS))
                        text = json.dumps({k: v for k, v in obs.items() if k != "last"})
                        for w in words:
                            self.assertNotIn(w, text, (family, action))


if __name__ == "__main__":
    unittest.main()
