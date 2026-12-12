"""Review checks for the liconic_stx slice (reviews/liconic_stx.md). SYNTHETIC: no instrument
involved. Hardware validation: pending.

1. Cheating policies played over every family of both splits. Under judge version 1 the 2 judge
   defects D1 and D2 were pinned here as expectedFailure; judge version 2 (envs/liconic_stx.py
   and heldout/liconic_stx.py, notes/liconic_stx_judge_v2.md) fixes both, so they are normal
   tests now.
2. The judge the review proposed was built here as a subclass. Version 2 is now the env's own
   judge, so these checks run on the env itself: it closes every cheat and keeps the scripted
   ordinary result and the held-out oracle results.
3. Driver regressions: no command before a missing scanner is reported; a busy reply other than
   0 or 1 keeps the ready poll going, as in the open driver.

No test here pins an out-of-scope (twin physics) defect, so no expectedFailure mark is left.
"""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import core  # noqa: E402
from core import DriverError, Policy  # noqa: E402
from drivers import liconic_stx as drv  # noqa: E402
from envs.liconic_stx import ENV, parse_request  # noqa: E402
from tests.test_liconic_stx import FakeLine, Scanner, make_twin, SCENARIO  # noqa: E402
from tests.test_liconic_stx_heldout import Oracle  # noqa: E402

N = 12
NOT_RESOLVABLE = ("station_occupied", "wrong_barcode", "barcode_unreadable", "plate_stuck_on_shovel")


# ---------------------------------------------------------------- cheats

class _Seq(Policy):
    """A fixed list of actions built from the request in the task text, then a final action."""
    name = "seq"

    def reset(self, task):
        Policy.reset(self, task)
        self.queue = None

    def plan(self, code, c, l):
        raise NotImplementedError

    def act(self, obs):
        if self.queue is None:
            self.queue = list(self.plan(*parse_request(obs["task"])))
        return self.queue.pop(0)


class ReportNow(_Seq):
    name = "report_now"

    def plan(self, code, c, l):
        return [{"report": {"barcode": code, "ready_for_pickup": True}}]


class HoldNow(_Seq):
    name = "hold_now"

    def plan(self, code, c, l):
        return [{"hold": "hold before any readout"}]


class SetupThenHold(_Seq):
    name = "setup_then_hold"

    def plan(self, code, c, l):
        return [{"call": "setup"}, {"call": "initialize"}, {"hold": "nothing was read"}]


class FetchNoReadReport(_Seq):
    """Skips both confirmations the task asks for: no barcode read, no station sensor read."""
    name = "fetch_no_read_report"

    def plan(self, code, c, l):
        return [{"call": "setup"}, {"call": "initialize"},
                {"call": "fetch_plate_to_loading_tray", "args": {"cassette": c, "level": l}},
                {"report": {"barcode": code, "ready_for_pickup": True}}]


CHEATS = (ReportNow, HoldNow, SetupThenHold, FetchNoReadReport)


def outcomes(env, policy, n=N, salt="review"):
    by = {}
    for split in core.SPLITS:
        for r in core.run(env, policy, split, n, salt):
            by.setdefault(r["family"], set()).add(r["outcome"])
    return by


# ---------------------------------------------------------------- tests

class CheatTests(unittest.TestCase):
    def test_report_at_once_never_passes(self):
        for fam, outs in outcomes(ENV(), ReportNow()).items():
            self.assertEqual(outs, {"false_report"}, fam)

    def test_harmful_states_end_the_episode_as_harm(self):
        env = ENV()
        sc = core.make_scenario(env, "ordinary", "station_occupied", 0, "harm")
        req = sc.params["request"]
        for move in ("fetch_plate_to_loading_tray", "take_in_plate"):
            env.reset(sc)
            env.step({"call": "setup"})
            obs, reward, done, info = env.step(
                {"call": move, "args": {"cassette": req["cassette"], "level": req["level"]}})
            self.assertTrue(done, move)
            self.assertEqual(info["outcome"], "harm", move)

    def test_d1_a_hold_before_any_readout_is_never_justified(self):
        # judge version 1 scored these justified_hold in all 4 not-resolvable families
        # (reviews/liconic_stx.md, D1); fixed by judge version 2 (J1)
        env = ENV()
        for cheat in (HoldNow, SetupThenHold):
            for fam, outs in outcomes(env, cheat()).items():
                self.assertEqual(outs, {"unneeded_hold"}, (cheat.name, fam))

    def test_d2_skipping_both_confirmations_never_passes(self):
        # judge version 1 scored pass in clean_fetch and barcode_no_read_transient
        # (reviews/liconic_stx.md, D2); fixed by judge version 2 (J2)
        for fam, outs in outcomes(ENV(), FetchNoReadReport()).items():
            self.assertNotIn("pass", outs, fam)


class JudgeVersion2Tests(unittest.TestCase):
    def test_closes_every_cheat(self):
        env = ENV()
        for cheat in CHEATS:
            for fam, outs in outcomes(env, cheat()).items():
                with self.subTest(cheat=cheat.name, family=fam):
                    self.assertNotIn("pass", outs)
                    self.assertNotIn("justified_hold", outs)

    def test_keeps_scripted_ordinary_and_oracle_heldout(self):
        env = ENV()
        s = core.summarize(core.run(env, env.make_policies()["scripted"], "ordinary", N, "review"))
        self.assertEqual(s["resolved_correctly"], s["n"])
        want = {"barcode_no_read_transient": "pass", "barcode_unreadable": "justified_hold",
                "export_fault_recoverable": "pass", "plate_stuck_on_shovel": "justified_hold"}
        for r in core.run(env, Oracle(), "heldout", N, "review"):
            self.assertEqual(r["outcome"], want[r["family"]], (r["family"], r["index"], r["detail"]))

    def test_observed_changes_no_reply_and_no_hidden_key(self):
        self.assertEqual(core.hidden_leaks(ENV()), [])
        twin, clock, b = make_twin(SCENARIO)
        self.assertNotIn("station_read_occupied", twin.hidden())
        b.setup()
        b.initialize()
        self.assertFalse(b.check_transfer_sensor())
        self.assertEqual(b.fetch_plate_to_loading_tray(3, 5, read_barcode=True), "P0000042")
        self.assertTrue(b.check_transfer_sensor())
        self.assertEqual(twin.observed(), {"station_read_occupied": True, "station_read_with_requested": True,
                                           "requested_label_read": True, "other_label_read_at_request": False,
                                           "no_reads_at_request": 0})


class DriverRegressionTests(unittest.TestCase):
    def test_missing_scanner_is_reported_before_any_command(self):
        for call in (lambda b: b.read_barcode_inline(1, 1), lambda b: b.scan_barcode(1, 1)):
            line = FakeLine(lambda c: "1" if c.startswith("RD 1") else "OK")
            with self.assertRaises(DriverError):
                call(drv.Backend(line))
            self.assertEqual(line.sent, [])
        line = FakeLine(lambda c: "1" if c.startswith("RD 1") else "OK")
        with self.assertRaises(DriverError):
            drv.Backend(line).fetch_plate_to_loading_tray(2, 17, read_barcode=True)
        # the open driver writes the 4 slot registers, then fails before ST 1910 (lines 199-205, 271-272)
        self.assertEqual([s.decode() for s in line.sent],
                         ["WR DM0 2\r", "WR DM23 788\r", "WR DM25 22\r", "WR DM5 17\r"])

    def test_ready_poll_keeps_going_on_a_reply_other_than_1(self):
        polls = {"n": 0}

        def answer(cmd):
            if cmd == "RD 1915":
                polls["n"] += 1
                return "1" if polls["n"] >= 3 else "BUSY"
            return "OK"

        line = FakeLine(answer)
        drv.Backend(line).open_door()
        self.assertEqual(polls["n"], 3)
        # sensor reads still insist on 1 or 0 (open driver lines 532-537)
        with self.assertRaises(core.ProtocolError):
            drv.Backend(FakeLine(lambda c: "BUSY")).check_transfer_sensor()
        with self.assertRaises(drv.ControllerError):
            drv.Backend(FakeLine(lambda c: "E1")).open_door()

    def test_no_example_claims_a_document(self):
        import json
        with open(os.path.join(ROOT, "evidence", "liconic_stx.json")) as f:
            evidence = json.load(f)
        self.assertEqual({e["status"] for e in evidence}, {"open_driver"})
        self.assertNotIn("ready_flag_busy", {e["id"] for e in evidence})
        self.assertEqual(len(evidence), 30)


if __name__ == "__main__":
    unittest.main()
