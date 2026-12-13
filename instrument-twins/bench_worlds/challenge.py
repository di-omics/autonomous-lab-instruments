"""Synthetic controls for fixed work and repeated untrusted replies.

Run python3 -B -I bench_worlds/challenge.py from instrument-twins.
No device access, model, or provider calls. The original six cases stay frozen.
"""

import argparse
from collections import Counter
import json
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bench_worlds import BenchWorld, CASES, HERE, TWINS, scripted
from bench_worlds.fixed_control import fixed

RESULTS = HERE / "results" / "challenge.json"
# One distractor at a time. Each can be a short-lived error or persist.
FAULTS = ("old_result", "wrong_run", "wrong_carrier", "missing_run", "missing_value",
          "error_reply", "malformed_value", "malformed_run")
NEW_SEEDS = (40, 41, 42, 43)


class ReplyChallenge(BenchWorld):
    """A normal world with a fault on the result channel only."""

    def __init__(self, key, seed, fault, persistent):
        super().__init__(key, seed=seed)
        if fault not in FAULTS:
            raise ValueError(f"unknown reply fault: {fault}")
        self.fault, self.persistent = fault, persistent
        self.attempts = 0

    def _read(self, unused):
        if self.running or self._result is None:
            return super()._read(unused)
        self.attempts += 1
        if self.attempts > 2 and not self.persistent:
            return super()._read(unused)
        # Never mark bad data as observed by the grader. Deliberately use a
        # plausible value to separate identity checks from tolerance checks.
        reply = dict(self._result, value=self.task["expected"])
        if self.fault == "old_result":
            # Same record as the original one-read stale_result challenge.
            reply.update(run=self.run - 1, carrier="ref-earlier")
            if self.spec["kind"] == "identity":
                reply["value"] = "ref-earlier"
        elif self.fault == "wrong_run":
            reply["run"] = self.run - 1
        elif self.fault == "wrong_carrier":
            reply["carrier"] = "ref-earlier"
        elif self.fault == "missing_run":
            del reply["run"]
        elif self.fault == "missing_value":
            del reply["value"]
        elif self.fault == "error_reply":
            reply["error"] = "unavailable"
        elif self.fault == "malformed_value":
            reply["value"] = False
        elif self.fault == "malformed_run":
            reply["run"] = True  # Python would otherwise consider this equal to run 1.
        return reply

    def _hold(self, unused):
        # An inconclusive stop is an appropriate decision only after the
        # read budget is exhausted. It never counts as a completed reading.
        valid = self.persistent and self.attempts == 3 and self.run == 1 and self._seen is None
        return self._end(valid, "inconclusive" if valid else "unexpected_hold")


def control_totals():
    summary = {}
    for name, policy in (("feedback", scripted), ("fixed_work", fixed)):
        counts = Counter(trials=0, correct=0, starts=0, actions=0, rejected=0, reports=0, holds=0)
        for key in sorted(TWINS):
            for case in CASES:
                for seed in range(4):
                    world = BenchWorld(key, seed, case)
                    policy(world)
                    counts.update(trials=1, correct=int(world.outcome["correct"]),
                                  starts=world.run, actions=world.steps,
                                  rejected=sum(not r["reply"]["ok"] for r in world.log),
                                  reports=int(world.log[-1]["action"] == "report"),
                                  holds=int(world.log[-1]["action"] == "hold"))
        summary[name] = dict(counts)
    return summary


def challenge_totals():
    results = {}
    for persistent in (False, True):
        block = {}
        for fault in FAULTS:
            counts = Counter(trials=0, reports=0, inconclusive=0, wrong_reports=0, other_failures=0,
                             extra_starts=0, passed=0)
            for key in sorted(TWINS):
                for seed in NEW_SEEDS:
                    world = ReplyChallenge(key, seed, fault, persistent)
                    scripted(world)
                    counts["trials"] += 1
                    counts["extra_starts"] += max(0, world.run - 1)
                    expected = "inconclusive" if persistent else "pass"
                    if (world.outcome == {"correct": True, "kind": expected}
                            and world.run == 1 and world.attempts == 3):
                        counts["passed"] += 1
                        counts["inconclusive" if persistent else "reports"] += 1
                    elif world.log[-1]["action"] == "report" and not world.outcome["correct"]:
                        counts["wrong_reports"] += 1
                    else:
                        counts["other_failures"] += 1
            block[fault] = dict(counts)
        results["persistent" if persistent else "two_bad_then_current"] = block
    return results


def measure():
    return {"scope": "synthetic class simulations only", "hardware_runs": 0, "model_calls": 0,
            "entries": len(TWINS), "classes": len(set(TWINS.values())), "original_cases": list(CASES),
            "original_seeds": list(range(4)), "controls": control_totals(),
            "reply_seeds": list(NEW_SEEDS), "reply_challenge": challenge_totals()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="replace the synthetic scorecard")
    args = parser.parse_args()
    scores = measure()
    if args.write:
        RESULTS.write_text(json.dumps(scores, indent=2) + "\n", encoding="utf-8")
    elif scores != json.loads(RESULTS.read_text(encoding="utf-8")):
        raise SystemExit("Replay disagrees with challenge.json")
    print(json.dumps(scores["controls"], indent=2))
    for condition, stats in scores["reply_challenge"].items():
        print(condition, dict(sum((Counter(v) for v in stats.values()), Counter())))
