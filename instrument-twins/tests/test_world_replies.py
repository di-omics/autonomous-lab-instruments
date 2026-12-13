"""Controls and negative cases for the synthetic result-channel challenge."""

import json
import shutil
import subprocess
import unittest
from collections import Counter

from bench_worlds import BenchWorld, CASES, CLASSES, HERE, TWINS, scripted
from bench_worlds.fixed_control import fixed
from bench_worlds.challenge import FAULTS, NEW_SEEDS, RESULTS, ReplyChallenge

KEYS = {spec["kind"]: next(k for k, t in TWINS.items() if t == name)
        for name, spec in CLASSES.items() if name in TWINS.values()}


class WorldReplies(unittest.TestCase):

    def test_fixed_work_has_one_prefix_and_no_refusals(self):
        for key in KEYS.values():
            paths = set()
            for case in CASES:
                world = BenchWorld(key, case=case)
                fixed(world)
                self.assertTrue(world.outcome["correct"])
                self.assertTrue(all(s["reply"]["ok"] for s in world.log))
                self.assertEqual(world.run, 2)
                paths.add(tuple((s["action"], s["value"]) for s in world.log[:-1]))
            self.assertEqual(len(paths), 1)

    def test_recheck_a_reply_without_restarting(self):
        for kind, key in KEYS.items():
            for fault in FAULTS:
                for persistent in (False, True):
                    with self.subTest(kind=kind, fault=fault, persistent=persistent):
                        world = ReplyChallenge(key, 40, fault, persistent)
                        scripted(world)
                        self.assertEqual((world.run, world.attempts), (1, 3))
                        self.assertEqual(world.outcome, {"correct": True,
                                                       "kind": "inconclusive" if persistent else "pass"})
                        self.assertEqual(world.log[-1]["action"], "hold" if persistent else "report")

    def test_early_hold_and_plausible_old_report_both_fail(self):
        for action in ("hold", "report"):
            world = ReplyChallenge(KEYS["sample"], 41, "wrong_run", True)
            for step in ("bring", "open", "load", "close"):
                world.do(step)
            world.do("start", world.task["setting"])
            world.do("wait", world.task["seconds"])
            for _ in range(2):
                reply = world.do("read")
            self.assertTrue(world.agrees(reply["value"]))
            self.assertNotEqual(world.run, reply["run"])
            for step in ("open", "unload", "return"):
                world.do(step)
            world.do(action, reply["value"] if action == "report" else None)
            self.assertFalse(world.outcome["correct"])

    def test_hold_from_missing_evidence_is_not_a_completed_reading(self):
        data = json.loads(RESULTS.read_text(encoding="utf-8"))
        self.assertEqual(data["entries"], len(TWINS))
        self.assertEqual(data["hardware_runs"], 0)
        for name, block in data["reply_challenge"].items():
            self.assertEqual(set(block), set(FAULTS))
            for record in block.values():
                n = len(NEW_SEEDS) * len(TWINS)
                primary = "inconclusive" if name == "persistent" else "reports"
                self.assertEqual(+Counter(record), Counter({"trials": n, primary: n, "passed": n}))

    @unittest.skipUnless(shutil.which("node"), "needs Node for the browser fault injection")
    def test_browser_uses_the_same_read_budget(self):
        source = (HERE.parents[1] / "twins" / "engine.js").read_text(encoding="utf-8")
        source += "\nconst spec = " + json.dumps(CLASSES[TWINS[KEYS["sample"]]]) + ";\n"
        source += """
for (const persistent of [true, false]) {
  for (const mutation of ['run', 'carrier', 'value', 'ok', false, null, 'bad', NaN]) {
    const w = new BenchTwin.World('demo', spec, 40, 'nominal');
    const call = w.do.bind(w);
    let reads = 0, last = null;
    w.do = function(action, value) {
      last = action;
      if (action === 'read' && (++reads <= 2 || persistent)) {
        const reply = {ok:true, run:w.run, carrier:w.task.carrier, value:w.task.expected};
        if (Object.prototype.hasOwnProperty.call(reply, mutation)) delete reply[mutation];
        else reply.value = mutation;
        return reply;
      }
      return call(action, value);
    };
    BenchTwin.scripted(w);
    if (reads !== 3 || w.run !== 1 || last !== (persistent ? 'hold' : 'report'))
      throw Error('unexpected browser decision: ' + mutation);
  }
}
"""
        subprocess.run(["node", "-"], input=source, text=True, check=True)
