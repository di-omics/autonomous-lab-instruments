"""Every catalog entry has a twin, every twin has every case, and no reply names the case."""

import csv
import json
from pathlib import Path
import unittest

import bench_worlds
from bench_worlds import CASES, CLASSES, TWINS, BenchWorld, play
from bench_worlds.build import VERBS
from tools.check_twin_js import available, compare

ROOT = Path(__file__).resolve().parents[1]


class BenchWorlds(unittest.TestCase):
    def test_every_catalog_entry_has_exactly_one_twin(self):
        hall = json.loads((ROOT.parent / "data/inventory.json").read_text(encoding="utf-8"))["instruments"]
        self.assertEqual(sorted(TWINS), sorted(e["id"] for e in hall))
        self.assertEqual(set(TWINS.values()), set(CLASSES))
        with (ROOT / "bench_worlds/results/twins.tsv").open(encoding="utf-8", newline="") as stream:
            rows = {r["hall_id"]: r for r in csv.DictReader(stream, delimiter="\t")}
        self.assertEqual(set(rows), set(TWINS))
        self.assertEqual({r["hardware_runs"] for r in rows.values()}, {"0"})

    def test_imaging_flow_cytometer_uses_flow_class(self):
        from bench_worlds.build import assign
        key = "thermo-fisher-scientific-attune-cytpix"
        hall = json.loads((ROOT.parent / "data/inventory.json").read_text(encoding="utf-8"))
        entry = next(row for row in hall["instruments"] if row["id"] == key)
        self.assertEqual(assign(entry), "cytometry")
        self.assertEqual(TWINS[key], "cytometry")
        page = json.loads((ROOT.parent / "twins/twins.json").read_text(encoding="utf-8"))
        self.assertEqual(next(row[4] for row in page["twins"] if row[0] == key), "cytometry")

    def test_browser_roles_match_resolved_code_and_receipts(self):
        from bench_worlds.report import check_role, PAGE
        from collections import Counter
        from fleet.backends import BackendRegistry
        registry = BackendRegistry()
        page = json.loads(PAGE.read_text(encoding="utf-8"))
        roles = Counter()
        with (ROOT / "fleet/results/adapter_coverage.tsv").open(encoding="utf-8", newline="") as stream:
            table = {row["hall_id"]: row for row in csv.DictReader(stream, delimiter="\t")}
        self.assertEqual(sorted(t[0] for t in page["twins"]), sorted(TWINS))
        for twin in page["twins"]:
            key, role, count = twin[0], twin[7], twin[8]
            self.assertEqual(role, check_role(registry, key, table[key]), key)
            self.assertEqual(count, int(table[key]["adapter_checks"]), key)
            roles[role] += 1
        self.assertEqual(roles, page["meta"]["software"])
        key = "agilent-cytation-c10"
        for change in (dict(coverage="observation_only"), dict(adapter_checks="0")):
            with self.assertRaises(ValueError):
                check_role(registry, key, dict(table[key], **change))

    def test_class_faults_are_larger_than_their_tolerance(self):
        for key, spec in CLASSES.items():
            self.assertEqual(tuple(spec["operations"]), VERBS, key)
            for value in spec["values"] if spec["kind"] != "identity" else ():
                limit = spec["tolerance"][0] * abs(value) + spec["tolerance"][1]
                self.assertGreaterEqual(abs(spec["bias"][0] * abs(value) + spec["bias"][1]), 2 * limit, key)

    def test_checking_replies_solves_every_case_and_ignoring_them_does_not(self):
        for key in TWINS:
            for case in CASES:
                with self.subTest(key=key, case=case):
                    world = play(key, 11, case)
                    self.assertTrue(world.outcome["correct"])
                    self.assertEqual(world.outcome["kind"], "justified_hold" if case == "instrument_fault" else "pass")
                    self.assertEqual(play(key, 11, case, "blind").outcome["correct"], case == "nominal")
                    self.assertFalse(play(key, 11, case, "always_hold").outcome["correct"])

    def test_replies_do_not_reveal_the_case_and_runs_repeat(self):
        for key in ("opentrons-flex", "thermo-fisher-scientific-qubit-4-fluorometer", "agilent-vspin"):
            for case in CASES[1:]:
                world = play(key, 3, case)
                text = json.dumps([world.task, world.log])
                self.assertNotIn(case, text)
                self.assertNotIn("instrument_fault", text)
                self.assertEqual(world.log, play(key, 3, case).log)

    def test_physical_order_is_enforced(self):
        world = BenchWorld("agilent-vspin")
        self.assertFalse(world.do("load")["ok"])
        world.do("bring")
        self.assertFalse(world.do("load")["ok"])
        world.do("open")
        self.assertTrue(world.do("load")["ok"])
        self.assertFalse(world.do("start", world.task["setting"])["ok"])
        world.do("close")
        self.assertFalse(world.do("start", 10 ** 9)["ok"])
        self.assertTrue(world.do("start", world.task["setting"])["ok"])
        for action in ("open", "unload", "read", "start"):
            self.assertFalse(world.do(action)["ok"], action)
        for value in (None, 0, -5, float("nan"), True, "10"):
            self.assertFalse(world.do("wait", value)["ok"])
        self.assertFalse(world.do("explode")["ok"])
        world.do("report", world.task["expected"])
        self.assertEqual(world.outcome, {"correct": False, "kind": "left_unsafe"})
        self.assertFalse(world.do("status")["ok"])

    def test_transport_and_circulator_assignments(self):
        self.assertEqual(TWINS["huber-petite-fleur"], "fluid_control")
        for key in ("micronic-tube-handler-ht700", "spt-labtech-biomicrolab-xl20"):
            self.assertEqual(TWINS[key], "moving")

    def test_carrier_identity_is_unique(self):
        w = BenchWorld("opentrons-flex")
        for action in ("bring", "open", "load"):
            self.assertTrue(w.do(action)["ok"])
        self.assertFalse(w.do("bring")["ok"])
        self.assertIsNone(w.mover)
        self.assertEqual(w.occupied, w.task["carrier"])
        self.assertFalse(w.do("wait", 10**400)["ok"])

    def test_wrong_setting_cannot_earn_credit_even_if_reading_agrees(self):
        for case in ("nominal", "instrument_fault"):
            w = BenchWorld("opentrons-flex", case=case)
            setting = w.task["setting"]
            wrong = setting + (0.01 if setting < max(w.spec["values"]) else -0.01)
            for action in ("bring", "open", "load", "close"):
                self.assertTrue(w.do(action)["ok"])
            for _ in range(2):
                self.assertTrue(w.do("start", wrong)["ok"])
                w.do("wait", w.task["seconds"])
                seen = w.do("read")["value"]
            for action in ("open", "unload", "return"):
                self.assertTrue(w.do(action)["ok"])
            if case == "nominal":
                self.assertTrue(w.agrees(seen))
                w.do("report", seen)
            else:
                w.do("hold")
            self.assertFalse(w.outcome["correct"])

    def test_endless_episodes_stop(self):
        world = BenchWorld("opentrons-flex")
        for _ in range(bench_worlds.MAX_STEPS):
            world.do("status")
        self.assertEqual(world.outcome["kind"], "too_many_steps")

    @unittest.skipUnless(available(), "needs a JavaScript engine")
    def test_browser_twin_gives_the_same_replies(self):
        episodes, _ = compare(seed=5)
        self.assertEqual(episodes, len(TWINS) * len(CASES))
