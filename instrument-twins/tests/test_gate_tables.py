"""Gate tables and derived custody ledgers of the 5 existing tasks (core/gate_tables.py,
tools/custody_report.py). SYNTHETIC. Hardware validation: pending."""

import contextlib
import copy
import importlib
import importlib.util
import io
import os
import tempfile
import unittest

from core import SPLITS, make_scenario, play_episode
from core import gate_tables as gt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _env(key):
    return importlib.import_module("envs.%s" % key).ENV()


def _module(key):
    return importlib.import_module("envs.%s" % key)


def _tool():
    path = os.path.join(ROOT, "tools", "custody_report.py")
    spec = importlib.util.spec_from_file_location("custody_report_under_test", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _episodes(env):
    """(policy name, policy, scenario) for index 0 of every family of every split."""
    for name, policy in env.make_policies().items():
        for split in SPLITS:
            for family in env.families.get(split, {}):
                yield name, policy, make_scenario(env, split, family, 0, "")


class TestTables(unittest.TestCase):

    def test_each_table_loads_and_names_only_existing_readouts(self):
        for key in gt.TASKS:
            env = _env(key)
            table = gt.table(key)
            self.assertEqual(table.env_id, env.id)
            names = set(env.calls) | set(env.world_events)
            for row in table.rows:
                spec = row.spec
                self.assertTrue(spec.readout_ops, "%s %s" % (key, row.name))
                self.assertTrue(set(spec.readout_ops) <= names, "%s %s: %s" % (key, row.name, spec.readout_ops))
                self.assertTrue(set(spec.unlocks) <= names | {"report", "hold"}, "%s %s" % (key, row.name))
                self.assertTrue(set(spec.close_ops) <= names, "%s %s: %s" % (key, row.name, spec.close_ops))
                self.assertIn(row.judge, gt.JUDGE_KINDS)
            public = table.public()
            self.assertEqual([g["name"] for g in public["gates"]], [r.name for r in table.rows])
            str(public).encode("ascii")

    def test_every_gate_kind_has_a_gate_or_a_reason(self):
        for key in gt.TASKS:
            table = gt.table(key)
            kinds = set(k for r in table.rows for k in r.kinds)
            absent = dict(table.absent)
            self.assertEqual(kinds | set(absent), set(gt.GATE_KINDS), key)
            for kind, why in absent.items():
                self.assertNotIn(kind, kinds, key)
                self.assertTrue(why, key)

    def test_tolerances_equal_the_task_constants(self):
        def tol(key, gate):
            return gt.table(key).public()["gates"][[r.name for r in gt.table(key).rows].index(gate)]["tolerance"]

        bmg = _module("bmg_clariostar")
        self.assertEqual(tol("bmg_clariostar", "check_wells")["intervals_od"],
                         {w: [lo, hi] for w, (lo, hi) in bmg.CHECK.items()})
        self.assertEqual(tol("bmg_clariostar", "fresh_read")["start_slack_s"], 0.0005)
        ika = _module("ika_rct_digital")
        band = tol("ika_rct_digital", "hold_in_band")
        self.assertEqual((band["setpoint_c"], band["band_c"], band["read_tol_c"]),
                         (ika.SETPOINT, ika.BAND, ika.READ_TOL))
        mt = _module("mettler_mtsics")
        self.assertEqual(tol("mettler_mtsics", "stable_weight")["read_tol_g"], mt.READ_TOL)
        vac = _module("vacuubrand_cvc3000")
        hold = tol("vacuubrand_cvc3000", "hold_read")
        self.assertEqual((hold["band_mbar"], hold["report_tol_mbar"]), (vac.BAND, vac.REPORT_TOL))
        self.assertEqual(tol("vacuubrand_cvc3000", "vented")["vented_within_mbar"], vac.VENTED_WITHIN)


class TestDerivedLedger(unittest.TestCase):

    def test_outcome_is_the_same_with_and_without_the_derived_ledger(self):
        for key in gt.TASKS:
            env = _env(key)
            table = gt.table(key)
            for name, policy, scenario in _episodes(env):
                plain = play_episode(env, policy, scenario)
                plain_seen = copy.deepcopy(env.seen)
                plain_hidden = env.twin.hidden()
                deriver = gt.Deriver(env, table)
                derived = play_episode(env, policy, scenario, deriver)
                where = "%s %s %s" % (key, name, scenario.family)
                self.assertEqual(plain, derived, where)
                self.assertEqual(plain_seen, env.seen, where)
                self.assertEqual(plain_hidden, env.twin.hidden(), where)
                self.assertFalse(hasattr(env, "ledger"), where)
                self.assertFalse(hasattr(env, "gate_book"), where)

    def test_derived_ledger_verifies_and_reproduces(self):
        for key in gt.TASKS:
            env = _env(key)
            table = gt.table(key)
            for name, policy, scenario in _episodes(env):
                heads = []
                for _ in range(2):
                    deriver = gt.Deriver(env, table)
                    play_episode(env, policy, scenario, deriver)
                    self.assertTrue(deriver.ledger.verify())
                    heads.append(deriver.ledger.head())
                self.assertEqual(heads[0], heads[1], "%s %s %s" % (key, name, scenario.family))

    def test_ledger_events_name_only_readouts_of_the_episode(self):
        for key in gt.TASKS:
            env = _env(key)
            table = gt.table(key)
            for name, policy, scenario in _episodes(env):
                deriver = gt.Deriver(env, table)
                play_episode(env, policy, scenario, deriver)
                steps = {e["step"]: e for e in env.seen}
                for e in deriver.ledger.events():
                    self.assertIn(e["step"], steps)
                    self.assertEqual(e["op"], steps[e["step"]]["name"])
                    if steps[e["step"]]["kind"] in ("call", "world"):
                        self.assertEqual(e["readout"], "r%04d" % e["step"])

    def test_scripted_passes_are_gated_and_traceable(self):
        for key in gt.TASKS:
            env = _env(key)
            table = gt.table(key)
            policy = env.make_policies()["scripted"]
            for family in env.families["ordinary"]:
                for index in range(3):
                    scenario = make_scenario(env, "ordinary", family, index, "")
                    deriver = gt.Deriver(env, table)
                    record = play_episode(env, policy, scenario, deriver)
                    if record["outcome"] != "pass":
                        continue
                    s = deriver.summary()
                    where = "%s %s %d" % (key, family, index)
                    self.assertTrue(s["all_gated"], where)
                    self.assertTrue(s["value_traceable"], where)

    def test_blind_values_that_were_never_read_are_untraceable(self):
        for key in ("ika_rct_digital", "mettler_mtsics", "vacuubrand_cvc3000"):
            env = _env(key)
            table = gt.table(key)
            policy = env.make_policies()["blind"]
            for family in env.families["ordinary"]:
                scenario = make_scenario(env, "ordinary", family, 0, "")
                deriver = gt.Deriver(env, table)
                play_episode(env, policy, scenario, deriver)
                s = deriver.summary()
                if s["value_reported"]:
                    self.assertFalse(s["value_traceable"], "%s %s" % (key, family))


class TestTool(unittest.TestCase):

    def _run(self, tool, args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = tool.main(args)
        return code, out.getvalue()

    def test_tool_is_deterministic_and_writes_only_its_files(self):
        tool = _tool()
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            for folder in (a, b):
                code, text = self._run(tool, ["--n", "1", "--out", folder])
                self.assertEqual(code, 0, text)
            names = sorted(os.listdir(a))
            self.assertEqual(names, sorted(os.listdir(b)))
            self.assertEqual(names, sorted("%s.custody.%s" % (k, ext) for k in gt.TASKS for ext in ("json", "md")))
            for name in names:
                with open(os.path.join(a, name), "rb") as fa, open(os.path.join(b, name), "rb") as fb:
                    data = fa.read()
                    self.assertEqual(data, fb.read(), name)
                text = data.decode("ascii")
                self.assertIn("SYNTHETIC", text.splitlines()[0 if name.endswith(".md") else 1])
                self.assertIn("pending", text[:600])
            code, text = self._run(tool, ["--n", "1", "--out", a, "--check"])
            self.assertEqual(code, 0, text)
            with open(os.path.join(a, "liconic_stx.custody.md"), "a", encoding="ascii") as f:
                f.write("x")
            code, text = self._run(tool, ["--n", "1", "--out", a, "--check", "--env", "liconic_stx"])
            self.assertEqual(code, 1, text)

    def test_counts_add_up(self):
        tool = _tool()
        env = _env("mettler_mtsics")
        card = tool.derive_env(env, 2, "")
        for per_split in card["policies"].values():
            for block in per_split.values():
                total = block["all"]
                fams = list(block["families"].values())
                self.assertEqual(total["n"], sum(f["n"] for f in fams))
                self.assertEqual(total["n"], sum(total["outcomes"].values()))
                self.assertEqual(total["ledgers_verified"], total["n"])
                self.assertLessEqual(total["all_gated"], total["with_gated_action"])
                self.assertLessEqual(total["values_traceable"], total["values_reported"])
                self.assertLessEqual(total["values_reported"], total["reports"])
                for f in fams:
                    self.assertEqual(len(f["first_episode"]["head"]), 64)


if __name__ == "__main__":
    unittest.main()
