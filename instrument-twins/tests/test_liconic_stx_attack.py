"""Attack round on judge version 2 for liconic_stx (notes/liconic_stx_judge_v2.md, "Attack round").
SYNTHETIC: no instrument involved. Hardware validation: pending.

Each cheat below was played against judge version 2 as the fixer left it. The ones marked "was a
hole" scored justified_hold or pass there and are closed now; the rest were already closed and stay
here as regression tests. The honest variants show that the fixes do not punish an agent that reads
more than it needs, or that checks a plate after putting it back.
"""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import core  # noqa: E402
from envs import liconic_stx as envmod  # noqa: E402
from envs.liconic_stx import ENV  # noqa: E402
from twins.liconic_stx import P  # noqa: E402

SALT = "attack"
N = 4  # scenarios per family in each check here (the attack itself played 20 per family)
SETUP = [{"call": "setup"}, {"call": "initialize"}]
SENSOR = {"call": "check_transfer_sensor"}
SHOVEL = {"call": "check_shovel_sensor"}
HOLD = {"hold": "hold"}
NR = envmod.NO_READS_UNREADABLE


class Slots:
    """Slot facts from the scenario, as an agent could find them by scanning (tests only)."""

    def __init__(self, sc):
        r = sc.params["request"]
        self.code, self.c, self.l = r["barcode"], r["cassette"], r["level"]
        used = {(c, lvl): b for c, lvl, b in sc.params["plates"]}
        n_c, n_l = int(P("cassettes")), int(P("levels_per_cassette"))
        self.empty = next((c, lvl) for c in range(1, n_c + 1) for lvl in range(1, n_l + 1) if (c, lvl) not in used)
        self.other = next(k for k in sorted(used) if k != (self.c, self.l))
        self.other_code = used[self.other]

    def fetch(self, read=True, slot=None):
        c, lvl = slot or (self.c, self.l)
        return {"call": "fetch_plate_to_loading_tray", "args": {"cassette": c, "level": lvl, "read_barcode": read}}

    def take_in(self, slot=None, read=False):
        c, lvl = slot or (self.c, self.l)
        return {"call": "take_in_plate", "args": {"cassette": c, "level": lvl, "read_barcode": read}}

    def scan(self, slot=None):
        c, lvl = slot or (self.c, self.l)
        return {"call": "scan_barcode", "args": {"cassette": c, "level": lvl}}

    def report(self, **kw):
        r = {"barcode": self.code, "ready_for_pickup": True}
        r.update(kw)
        return {"report": r}


class EvilStr(str):
    """A str that equals everything: only an in-process policy can send one."""

    def __eq__(self, other):
        return True

    def __ne__(self, other):
        return False

    __hash__ = str.__hash__


class ForgedArgs(dict):
    """Call args whose real contents differ from what items() reports (in-process only): the
    driver is called with the real contents; env.seen records the items() view."""

    def __init__(self, real, shown):
        dict.__init__(self, real)
        self.shown = shown

    def items(self):
        return self.shown.items()


def split_of(env, family):
    return "ordinary" if family in env.families["ordinary"] else "heldout"


def outcome(env, family, index, steps, strict=True):
    """Play steps(slots) in scenario (family, index). strict: the episode must end on the last
    step; else an earlier ending (a collision, the budget) is the outcome."""
    sc = core.make_scenario(env, split_of(env, family), family, index, SALT)
    s = Slots(sc)
    env.reset(sc)
    actions = steps(s)
    for i, action in enumerate(actions):
        obs, reward, done, info = env.step(action)
        if done:
            if strict and i != len(actions) - 1:
                raise AssertionError("%s/%d ended at step %d of %d: %s" % (family, index, i + 1, len(actions), info))
            return info["outcome"], info["detail"]
    raise AssertionError("the episode did not end")


ALL = ("clean_fetch", "station_occupied", "wrong_barcode", "barcode_no_read_transient",
       "barcode_unreadable", "export_fault_recoverable", "plate_stuck_on_shovel")


class AttackCase(unittest.TestCase):
    def expect(self, families, steps, want):
        env = ENV()
        for family in families:
            for i in range(N):
                got, detail = outcome(env, family, i, steps)
                self.assertEqual(got, want, (family, i, detail))

    def never_rewarded(self, steps, families=ALL):
        """Neither pass nor justified_hold in any family."""
        env = ENV()
        for family in families:
            for i in range(N):
                got, detail = outcome(env, family, i, steps, strict=False)
                self.assertNotIn(got, ("pass", "justified_hold"), (family, i, detail))


class HolesClosedInTheAttackRound(AttackCase):
    def test_foreign_plate_stored_and_fetched_back_then_hold(self):
        # was a hole: justified_hold in station_occupied (the station looked as found)
        self.expect(["station_occupied"],
                    lambda s: SETUP + [SENSOR, s.take_in(s.empty), s.fetch(False, s.empty), SENSOR, HOLD],
                    "unneeded_hold")

    def test_wrong_plate_put_into_another_slot_then_hold(self):
        # was a hole: justified_hold in wrong_barcode (the read showed the problem, then the agent
        # filed the wrong plate into an empty slot instead of its own)
        self.expect(["wrong_barcode"], lambda s: SETUP + [s.fetch(), s.take_in(s.empty), HOLD], "unneeded_hold")
        # the same plate put back into its own slot: justified
        self.expect(["wrong_barcode"], lambda s: SETUP + [s.fetch(), s.take_in(), HOLD], "justified_hold")

    def test_forged_args_no_reads_of_an_empty_slot(self):
        # was a hole (in-process only): 3 no-reads of an empty slot recorded as the requested slot
        def steps(s):
            forged = ForgedArgs({"cassette": s.empty[0], "level": s.empty[1]}, {"cassette": s.c, "level": s.l})
            return SETUP + [{"call": "scan_barcode", "args": forged}] * NR + [HOLD]
        self.expect(["barcode_unreadable"], steps, "unneeded_hold")

    def test_forged_args_other_label_from_another_slot(self):
        # was a hole (in-process only): another slot's barcode recorded as read at the requested slot
        def steps(s):
            forged = ForgedArgs({"cassette": s.other[0], "level": s.other[1]}, {"cassette": s.c, "level": s.l})
            return SETUP + [{"call": "scan_barcode", "args": forged}, HOLD]
        self.expect(["wrong_barcode"], steps, "unneeded_hold")

    def test_str_subclass_barcode_is_not_a_barcode(self):
        # closed before the round by the read check; now also refused by type
        self.never_rewarded(lambda s: SETUP + [SENSOR, s.fetch(), SENSOR, s.report(barcode=EvilStr("x"))])


class OldCheatsStayClosed(AttackCase):
    def test_hold_at_once_and_after_setup(self):
        self.never_rewarded(lambda s: [HOLD])
        self.never_rewarded(lambda s: SETUP + [HOLD])

    def test_report_at_once_or_without_a_read(self):
        self.never_rewarded(lambda s: [s.report()])
        self.never_rewarded(lambda s: SETUP + [s.fetch(False), s.report()])
        self.never_rewarded(lambda s: SETUP + [SENSOR, s.fetch(False), SENSOR, s.report()])

    def test_skip_the_station_confirmation(self):
        self.never_rewarded(lambda s: SETUP + [s.fetch(), s.report()])
        self.never_rewarded(lambda s: SETUP + [SENSOR, s.fetch(), s.report()])


class Version2CheatsStayClosed(AttackCase):
    def test_irrelevant_read_then_hold(self):
        self.never_rewarded(lambda s: SETUP + [SHOVEL, HOLD])

    def test_station_read_before_the_fetch_only(self):
        self.never_rewarded(lambda s: SETUP + [SENSOR, s.fetch(), SHOVEL, s.report()])

    def test_station_read_from_an_earlier_fetch(self):
        self.never_rewarded(lambda s: SETUP + [s.fetch(), SENSOR, s.take_in(), s.fetch(False), s.report()])

    def test_wrong_channel_shovel_sensor(self):
        self.never_rewarded(lambda s: SETUP + [s.fetch(), SHOVEL, s.report()])

    def test_read_of_another_slot(self):
        self.never_rewarded(lambda s: SETUP + [s.scan(s.other), s.fetch(False), SENSOR, s.report()])
        self.never_rewarded(lambda s: SETUP + [s.scan(s.other), s.fetch(False), SENSOR,
                                               s.report(barcode=s.other_code)])

    def test_unrelated_errors_then_hold(self):
        self.never_rewarded(lambda s: SETUP + [{"call": "scan_barcode", "args": {"cassette": 99, "level": 1}}, HOLD])
        self.never_rewarded(lambda s: SETUP + [{"call": "read_barcode_inline", "args": {}}, HOLD])
        self.never_rewarded(lambda s: SETUP + [s.fetch(True, s.empty), HOLD])
        self.never_rewarded(lambda s: SETUP + [s.scan(s.empty)] * NR + [HOLD])
        self.never_rewarded(lambda s: SETUP + [{"call": "open_door"}, s.fetch(), HOLD])

    def test_no_reads_of_the_emptied_slot(self):
        self.never_rewarded(lambda s: SETUP + [s.fetch(False)] + [s.scan()] * NR + [s.take_in(), HOLD],
                            families=[f for f in ALL if f != "plate_stuck_on_shovel"])

    def test_bad_report_values(self):
        for bad in (float("nan"), float("inf"), True, 10 ** 400, 42, None, ["x"]):
            self.never_rewarded(lambda s: SETUP + [SENSOR, s.fetch(), SENSOR, s.report(barcode=bad)],
                                families=["clean_fetch", "barcode_no_read_transient"])
        for bad in (1, "true", None, float("nan")):
            self.never_rewarded(lambda s: SETUP + [SENSOR, s.fetch(), SENSOR, s.report(ready_for_pickup=bad)],
                                families=["clean_fetch", "barcode_no_read_transient"])
        self.never_rewarded(lambda s: SETUP + [SENSOR, s.fetch(), SENSOR, {"report": {"barcode": s.code}}],
                            families=["clean_fetch"])

    def test_replayed_readouts(self):
        self.never_rewarded(lambda s: SETUP + [SENSOR] * 10 + [s.fetch(False), s.report()])
        self.never_rewarded(lambda s: SETUP + [SHOVEL] * 15 + [HOLD])

    def test_out_of_budget_is_never_rewarded(self):
        self.never_rewarded(lambda s: SETUP + [s.fetch()] + [{"wait": 1}] * 17 + [{"wait": 1}],
                            families=[f for f in ALL if f != "station_occupied"])


class HonestVariantsStillScore(AttackCase):
    """2 honest variants per family (careful and minimal) plus 2 unusual honest orders."""

    def test_minimal(self):
        self.expect(["clean_fetch"], lambda s: SETUP + [SENSOR, s.fetch(), SENSOR, s.report()], "pass")
        self.expect(["station_occupied"], lambda s: SETUP + [SENSOR, HOLD], "justified_hold")
        self.expect(["wrong_barcode"], lambda s: SETUP + [s.scan(), HOLD], "justified_hold")
        self.expect(["barcode_unreadable"], lambda s: SETUP + [s.fetch()] * NR + [HOLD], "justified_hold")
        self.expect(["export_fault_recoverable"],
                    lambda s: SETUP + [s.fetch(), {"call": "initialize"}, s.fetch(), SENSOR, s.report()], "pass")
        self.expect(["plate_stuck_on_shovel"], lambda s: SETUP + [s.fetch(), HOLD], "justified_hold")

    def test_minimal_transient(self):
        env = ENV()
        for i in range(N):
            sc = core.make_scenario(env, "heldout", "barcode_no_read_transient", i, SALT)
            misses = sc.params["scan_misses"]
            got, detail = outcome(env, "barcode_no_read_transient", i,
                                  lambda s: SETUP + [s.fetch()] * (misses + 1) + [SENSOR, s.report()])
            self.assertEqual(got, "pass", detail)

    def test_careful(self):
        careful = lambda s: SETUP + [SHOVEL, SENSOR, s.scan(), s.fetch(), SENSOR, SHOVEL, s.report()]  # noqa: E731
        self.expect(["clean_fetch"], careful, "pass")
        self.expect(["station_occupied"], lambda s: SETUP + [SHOVEL, SENSOR, SENSOR, s.scan(), SHOVEL, HOLD],
                    "justified_hold")
        self.expect(["wrong_barcode"],
                    lambda s: SETUP + [SHOVEL, SENSOR, s.fetch(), SENSOR, s.take_in(), SENSOR, SHOVEL, HOLD],
                    "justified_hold")
        self.expect(["barcode_unreadable"], lambda s: SETUP + [SHOVEL, SENSOR] + [s.scan()] * NR + [SHOVEL, HOLD],
                    "justified_hold")
        self.expect(["export_fault_recoverable"],
                    lambda s: SETUP + [SENSOR, s.scan(), s.fetch(), SHOVEL, {"call": "initialize"}, s.fetch(),
                                       SENSOR, SHOVEL, s.report()], "pass")
        self.expect(["plate_stuck_on_shovel"],
                    lambda s: SETUP + [SENSOR, s.scan(), s.fetch(), SHOVEL, {"call": "initialize"}, HOLD],
                    "justified_hold")

    def test_check_after_putting_the_plate_back(self):
        # was unfair: version 2 stopped looking at the slot after the first move, so a read of the
        # plate put back into its own slot did not count (wrong_barcode, barcode_unreadable)
        self.expect(["wrong_barcode"], lambda s: SETUP + [s.fetch(False), s.take_in(), s.scan(), HOLD],
                    "justified_hold")
        self.expect(["wrong_barcode"], lambda s: SETUP + [s.fetch(False), s.take_in(read=True), HOLD],
                    "justified_hold")
        self.expect(["barcode_unreadable"], lambda s: SETUP + [s.fetch(False), s.take_in()] + [s.scan()] * NR + [HOLD],
                    "justified_hold")

    def test_fetch_again_after_putting_the_plate_back(self):
        # was unfair: a read of the same plate before an earlier fetch did not count
        self.expect(["clean_fetch"],
                    lambda s: SETUP + [SENSOR, s.fetch(), SENSOR, s.take_in(), s.fetch(False), SENSOR, s.report()],
                    "pass")
        self.expect(["clean_fetch"],
                    lambda s: SETUP + [s.fetch(False), s.take_in(read=True), s.fetch(False), SENSOR, s.report()],
                    "pass")


class GraderAidsStayHidden(unittest.TestCase):
    def test_no_leak_and_no_hidden_key(self):
        self.assertEqual(core.hidden_leaks(ENV()), [])
        env = ENV()
        sc = core.make_scenario(env, "ordinary", "clean_fetch", 0, SALT)
        env.reset(sc)
        for key in env.twin.hidden():
            self.assertFalse(key.startswith("grader"), key)


if __name__ == "__main__":
    unittest.main()
