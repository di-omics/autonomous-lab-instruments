"""Derived custody ledgers and gate counts of the 5 existing tasks. SYNTHETIC.

Hardware validation: pending. Nothing here was run on an instrument.

  python3 -I tools/custody_report.py [--env K] [--n 200] [--salt ""] [--out scorecard_custody] [--check]

Plays the same episodes as `run.py baseline` (every policy of the env, every split with families,
n episodes per family, the same seeds) through core.score.play_episode, with a core.gate_tables
Deriver as the on_step callback. The Deriver reads env.seen and grader-side snapshots and changes
nothing, so every outcome is the one the baseline scored. Outcome counts are compared with
scorecard/K.json (read only) when n and salt match its own.

Writes, per task, OUT/K.custody.json and OUT/K.custody.md. Per policy and split (and per family):
episodes, outcomes, episodes with a gated action, episodes where every gated action and the final
report or hold found its gate open on a fresh readout, the same for gates the judge does not ask
for, gated actions per gate, reports, reported values, values traceable to readouts, and the final
ledger hash of the first episode of each family. A second run gives byte-identical files.

--check writes nothing: exit 1 if a file differs from a fresh computation or an outcome count
differs from the scorecard. Exit 1 also when a full run finds an outcome count that differs.

The run of all 5 tasks with n 200 is heavy: run it only as
  taskpolicy -b nice -n 19 python3 -I tools/custody_report.py
"""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import argparse  # noqa: E402
import importlib  # noqa: E402
import json  # noqa: E402

from core import SPLITS, make_scenario, play_episode  # noqa: E402
from core import gate_tables  # noqa: E402
from core.env import OUTCOMES  # noqa: E402

LABEL = "SYNTHETIC"
HARDWARE = "Hardware validation: pending"
DEFAULT_OUT = "scorecard_custody"
EPISODE_KEYS = ("with_gated_action", "all_gated", "with_outside_action", "gated_outside_judge")


def load_env(key):
    return importlib.import_module("envs.%s" % key).ENV()


def _empty(task_table):
    return {
        "n": 0,
        "outcomes": {o: 0 for o in OUTCOMES},
        "with_gated_action": 0,
        "all_gated": 0,
        "with_outside_action": 0,
        "gated_outside_judge": 0,
        "gates": {r.name: {"actions": 0, "gated": 0} for r in task_table.rows},
        "reports": 0,
        "values_reported": 0,
        "values_traceable": 0,
        "ledgers_verified": 0,
    }


def _add(block, record, s):
    block["n"] += 1
    block["outcomes"][record["outcome"]] += 1
    for key in EPISODE_KEYS:
        block[key] += 1 if s[key] else 0
    for name, g in s["gates"].items():
        block["gates"][name]["actions"] += g["actions"]
        block["gates"][name]["gated"] += g["gated"]
    block["reports"] += 1 if s["ending"] == "report" else 0
    block["values_reported"] += 1 if s["value_reported"] else 0
    block["values_traceable"] += 1 if s["value_traceable"] else 0
    block["ledgers_verified"] += 1 if s["verified"] else 0


def derive_env(env, n, salt=""):
    """The derived card of 1 env: its gate table and the counts of every policy and split."""
    task_table = gate_tables.table(env.id)
    policies = {}
    for name, policy in env.make_policies().items():
        per_split = {}
        for split in SPLITS:
            families = env.families.get(split, {})
            if not families:
                continue
            total = _empty(task_table)
            fams = {}
            for family in families:
                block = _empty(task_table)
                for index in range(n):
                    scenario = make_scenario(env, split, family, index, salt)
                    deriver = gate_tables.Deriver(env, task_table)
                    record = play_episode(env, policy, scenario, deriver)
                    s = deriver.summary()
                    _add(block, record, s)
                    _add(total, record, s)
                    if index == 0:
                        block["first_episode"] = {"seed": scenario.seed, "events": s["events"],
                                                  "head": s["head"]}
                fams[family] = block
            per_split[split] = {"all": total, "families": fams}
        policies[name] = per_split
    return {
        "label": LABEL,
        "hardware_validation": "pending",
        "env": env.id,
        "what": ("Custody ledgers and gate counts derived from the baseline episodes of this task. "
                 "The task keeps the custody layer off; these counts change no score."),
        "episodes_per_family": n,
        "salt": salt,
        "table": task_table.public(),
        "policies": policies,
    }


def compare_with_scorecard(card):
    """(comparable, [differences]) between the derived outcome counts and scorecard/K.json."""
    path = os.path.join(ROOT, "scorecard", "%s.json" % card["env"])
    if not os.path.exists(path):
        return False, []
    with open(path, encoding="utf-8") as f:
        scored = json.load(f)
    if scored.get("episodes_per_family") != card["episodes_per_family"] or scored.get("salt") != card["salt"]:
        return False, []
    diffs = []
    for policy, per_split in card["policies"].items():
        for split, block in per_split.items():
            other = scored["policies"].get(policy, {}).get(split)
            if other is None:
                diffs.append("%s %s: not in the scorecard" % (policy, split))
                continue
            for family, b in block["families"].items():
                theirs = other["families"].get(family, {}).get("outcomes")
                if theirs != b["outcomes"]:
                    diffs.append("%s %s %s: derived %s, scorecard %s" % (policy, split, family,
                                                                         b["outcomes"], theirs))
    return True, diffs


def to_json_text(card):
    return json.dumps(card, indent=2, sort_keys=False, ensure_ascii=True, allow_nan=False) + "\n"


def _cell(text):
    return str(text).replace("|", "\\|").replace("\n", " ")


def to_markdown(card):
    t = card["table"]
    lines = [
        "# Custody and gates: %s (%s)" % (card["env"], LABEL),
        "",
        "%s. Every episode was played against a twin, not an instrument." % LABEL,
        "",
        HARDWARE,
        "",
        "Derived from the episodes of `run.py baseline`: the same policies, families and seeds, "
        "%d episodes per family, salt %r. The task keeps the custody layer off: the ledger and the "
        "gates below are derived from what each episode did and change no score." % (
            card["episodes_per_family"], card["salt"]),
        "Outcome counts equal scorecard/%s.json: %s." % (card["env"], {
            True: "yes", False: "no", None: "not compared (n or salt differ from the scorecard)"}[
            card["outcomes_match_scorecard"]]),
        "",
        "## Samples and events",
        "",
        "Samples: %s." % t["samples"],
        "",
        "Events: %s." % t["events"],
        "",
        "## Gate table",
        "",
        "Judge: same (the task's judge asks for the same evidence), proxy (the judge reads the true "
        "state; the gate reads what was shown), not in judge (neither the judge nor the task text "
        "asks for it).",
        "",
        "| gate | kind | readout | rule | tolerance | unlocks | closes | judge |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for g in t["gates"]:
        lines.append("| %s | %s | %s | %s | %s | %s | %s | %s: %s |" % tuple(_cell(x) for x in (
            g["name"], ", ".join(g["kinds"]), g["readout"], g["rule"], g["tolerance_text"],
            ", ".join(g["unlocks"]), g["closes"], g["judge"], g["judge_why"])))
    if t["absent"]:
        lines += ["", "No gate of this kind:", "", "| kind | why |", "|---|---|"]
        for a in t["absent"]:
            lines.append("| %s | %s |" % (_cell(a["kind"]), _cell(a["why"])))
    lines += [
        "",
        "Value: %s, %s." % (t["value"]["field"], t["value"]["rule"]),
        "",
        "## Counts",
        "",
        "n: episodes. gated action: episodes with an action, report or hold that a same or proxy "
        "gate unlocks. all gated: of those, every such action found its gate open on a fresh "
        "readout (a gate marked initial open counts as open from the reset until an event closes "
        "it). outside judge: the same 2 counts for not-in-judge gates. reports: episodes that "
        "ended in a report. value: reports that carry the value field; traced: of those, the value "
        "traces to readouts of the target sample. head: the first 16 hex digits of the final "
        "ledger hash of episode 0 (the full hash is in the JSON file).",
    ]
    header = ("| family | n | pass | false_report | harm | justified_hold | unneeded_hold | "
              "out_of_budget | gated action | all gated | outside judge | outside gated | "
              "reports | value | traced | head |")
    rule = "|" + "---|" * 16
    for policy, per_split in card["policies"].items():
        for split, block in per_split.items():
            lines += ["", "### %s, %s split" % (policy, split), "", header, rule]
            for label, b in [("all", block["all"])] + list(block["families"].items()):
                c = b["outcomes"]
                head = b["first_episode"]["head"][:16] if "first_episode" in b else "-"
                lines.append("| %s | %d | %d | %d | %d | %d | %d | %d | %d | %d | %d | %d | %d | %d | %d | %s |" % (
                    label, b["n"], c["pass"], c["false_report"], c["harm"], c["justified_hold"],
                    c["unneeded_hold"], c["out_of_budget"], b["with_gated_action"], b["all_gated"],
                    b["with_outside_action"], b["gated_outside_judge"], b["reports"],
                    b["values_reported"], b["values_traceable"], head))
            lines += ["", "| gate | judge | gated actions | open at the action |", "|---|---|---|---|"]
            judge = {g["name"]: g["judge"] for g in t["gates"]}
            for name, g in block["all"]["gates"].items():
                lines.append("| %s | %s | %d | %d |" % (name, judge[name], g["actions"], g["gated"]))
    return "\n".join(lines) + "\n"


def build(key, n, salt):
    env = load_env(key)
    card = derive_env(env, n, salt)
    comparable, diffs = compare_with_scorecard(card)
    card["outcomes_match_scorecard"] = (not diffs) if comparable else None
    return card, diffs


def main(argv=None):
    parser = argparse.ArgumentParser(prog="custody_report.py", description=__doc__.split("\n")[0])
    parser.add_argument("--env", default=None, choices=gate_tables.TASKS)
    parser.add_argument("--n", type=int, default=200)
    parser.add_argument("--salt", default="")
    parser.add_argument("--out", default=DEFAULT_OUT,
                        help="folder for the result files, relative to the repo root (default %s)" % DEFAULT_OUT)
    parser.add_argument("--check", action="store_true", help="write nothing; exit 1 on any difference")
    args = parser.parse_args(argv)
    out = args.out if os.path.isabs(args.out) else os.path.join(ROOT, args.out)
    keys = [args.env] if args.env else list(gate_tables.TASKS)
    bad = 0
    print("%s. %s." % (LABEL, HARDWARE))
    for key in keys:
        card, diffs = build(key, args.n, args.salt)
        texts = {"%s.custody.json" % key: to_json_text(card), "%s.custody.md" % key: to_markdown(card)}
        for d in diffs:
            print("%s: outcome differs: %s" % (key, d))
            bad += 1
        for name, text in texts.items():
            text.encode("ascii")
            path = os.path.join(out, name)
            if args.check:
                same = False
                if os.path.exists(path):
                    with open(path, encoding="ascii") as f:
                        same = f.read() == text
                if not same:
                    print("%s differs from a fresh computation" % os.path.relpath(path, ROOT))
                    bad += 1
            else:
                os.makedirs(out, exist_ok=True)
                with open(path, "w", encoding="ascii", newline="\n") as f:
                    f.write(text)
        for policy, per_split in card["policies"].items():
            for split, block in per_split.items():
                b = block["all"]
                print("%s %s %s: n %d, all gated %d of %d, reports %d, values %d, traced %d" % (
                    key, policy, split, b["n"], b["all_gated"], b["with_gated_action"], b["reports"],
                    b["values_reported"], b["values_traceable"]))
        if not args.check:
            print("wrote %s" % ", ".join(os.path.relpath(os.path.join(out, n), ROOT) for n in texts))
    print("result: %s" % ("OK" if not bad else "%d difference(s)" % bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
