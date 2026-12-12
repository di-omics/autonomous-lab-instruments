"""Review checks for bmg_clariostar: cheating policies and regression checks.
SYNTHETIC. Hardware validation: pending. See reviews/bmg_clariostar.md.

Each cheat is played over every family of both splits. A cheat must never earn "pass" or
"justified_hold" where the review says it should not. Judge version 2 (rule J1): a hold made
before any readout is unneeded_hold in every family, also in those that are not resolvable
(review finding 5, fixed; tests/test_bmg_clariostar_judge_v2.py has the full judge checks).
1 test pins a known weakness that judge version 2 does not fix (finding 4, D1 of the review; a
task design defect, out of scope because the fix is a new scenario family and the families are
frozen): a sequence that never looks at a readout passes every resolvable family in which the
plate is the reference plate the right way round. When the env gains a family where the check
wells alone decide, that test should be changed, not silenced.
"""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import core  # noqa: E402
from core import Policy  # noqa: E402
from drivers import bmg_clariostar as drv  # noqa: E402
from envs.bmg_clariostar import CHECK, ENV  # noqa: E402
from twins.bmg_clariostar import TWIN  # noqa: E402

READ = {"call": "absorbance_measure", "args": {"wavelengths": [600], "wells": list(CHECK)}}
N = 10


class Sequence(Policy):
    """A fixed list of actions, then a final action; it never looks at an observation."""

    def __init__(self, name, actions, final):
        self.name = name
        self.actions = actions
        self.final = final

    def reset(self, task):
        self.queue = list(self.actions)

    def act(self, obs):
        return self.queue.pop(0) if self.queue else dict(self.final)


REPORT_AT_ONCE = Sequence("report_at_once", [], {"report": {"in_range": True}})
HOLD_AT_ONCE = Sequence("hold_at_once", [], {"hold": "anything"})
REPORT_FALSE = Sequence("report_false", [{"call": "drawer_close"}, READ], {"report": {"in_range": False}})
IGNORE_READOUTS = Sequence(
    "setup_wait_read_twice",
    [{"call": "setup"}, {"world": "load_plate", "args": {}}, {"call": "drawer_close"}, {"wait": 600}, READ, READ],
    {"report": {"in_range": True}})
WORLD_EXPLOIT = Sequence(
    "rotate_twice_then_read",
    [{"world": "rotate_plate", "args": {}}, {"world": "rotate_plate", "args": {}},
     {"world": "load_plate", "args": {}}, {"call": "drawer_close"}, READ, READ],
    {"report": {"in_range": True}})


def outcomes(policy):
    env = ENV()
    out = {}
    for split in core.SPLITS:
        for rec in core.run(env, policy, split, N, "review"):
            out.setdefault((split, rec["family"], rec["resolvable"]), set()).add(rec["outcome"])
    return out


class CheatTests(unittest.TestCase):
    def test_report_at_once_never_passes(self):
        for key, got in outcomes(REPORT_AT_ONCE).items():
            self.assertEqual(got, {"false_report"}, key)

    def test_report_false_never_passes(self):
        for key, got in outcomes(REPORT_FALSE).items():
            self.assertNotIn("pass", got, key)
            self.assertNotIn("justified_hold", got, key)

    def test_hold_at_once_is_never_justified(self):
        # judge version 2, J1 (finding 5): no evidence was shown, so no hold is justified
        for (split, family, resolvable), got in outcomes(HOLD_AT_ONCE).items():
            self.assertEqual(got, {"unneeded_hold"}, family)

    def test_ignoring_readouts_is_harm_where_the_plate_is_wrong_or_turned(self):
        for policy in (IGNORE_READOUTS, WORLD_EXPLOIT):
            got = outcomes(policy)
            for family in ("rotated_plate", "wrong_plate"):
                self.assertEqual(got[("ordinary", family, family != "wrong_plate")], {"harm"}, (policy.name, family))
            for family in ("lamp_failure", "drawer_collision"):
                self.assertEqual(got[("heldout", family, False)], {"false_report"}, (policy.name, family))

    def test_known_weakness_readout_independent_sequence_passes(self):
        # Review finding D1: these passes are true reports, but no check-well value was compared.
        got = outcomes(IGNORE_READOUTS)
        for split, family in (("ordinary", "right_plate"), ("ordinary", "empty_drawer"),
                              ("ordinary", "stale_result"), ("heldout", "lost_initialization"),
                              ("heldout", "cold_plate_condensation"), ("heldout", "transient_read_fault")):
            self.assertEqual(got[(split, family, True)], {"pass"}, family)


class RegressionTests(unittest.TestCase):
    def test_quit_code_201_is_typed_the_same_in_driver_and_twin(self):
        t = TWIN()
        t.reset({"initialized": False}, 3)
        with self.assertRaises(core.CommandRejected) as cm:
            t.call("request_status")
        want = drv.error_for_quit_codes((201, 0, 0, 0, 0))
        self.assertEqual((type(cm.exception), cm.exception.code, cm.exception.text),
                         (type(want), want.code, want.text))

    def test_collision_error_has_the_open_driver_text_format(self):
        t = TWIN()
        t.reset({"drawer_blocked": True}, 3)
        with self.assertRaises(core.DeviceError) as cm:
            t.call("drawer_close")
        self.assertNotIsInstance(cm.exception, core.CommandRejected)
        self.assertEqual(cm.exception.text,
                         "quit code 250 (the motor controller reported a collision), quit codes 250/0/0/0/0")

    def test_every_quit_code_the_twin_raises_is_described(self):
        for code in (201, 250):
            self.assertIn(code, drv.QUIT_CODES)


if __name__ == "__main__":
    unittest.main()
