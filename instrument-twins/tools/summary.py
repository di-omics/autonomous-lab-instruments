"""Summary of every scorecard, computed from the scorecard JSON files. SYNTHETIC.

Hardware validation: pending. The task numbers are simulation performance against twins; the
gap to a real unit is unmeasured. The fidelity table is the 1 comparison with real records.

  python3 -I tools/summary.py                  writes scorecard/summary.json and scorecard/SUMMARY.md
  python3 -I tools/summary.py --check          exit 1 if those 2 files differ from a fresh computation
  python3 -I tools/summary.py --check-readme   exit 1 if a number in a results table (or in the
                                               prose of the Results and Real-record sections) of
                                               README.md is not in summary.json or the fidelity JSON,
                                               or if the Results section lacks a version 2 or a
                                               version 1 row for a task and policy; the section
                                               "Sample tracking, provenance and QC gates" and the
                                               plate_chain rows are checked against the files in
                                               scorecard_custody/ (see check_custody_rows)

Inputs: scorecard/<env>.json (written by `run.py baseline`), scorecard/bmg_clariostar_fidelity.json
(written by records/fidelity.py), evidence/<slice>.json, drivers/<slice>.py (Backend methods are
counted), notes/<slice>.md (the "Hall id" line, only for a slice without an env).
Outcome counts are copied; every resolved fraction and Wilson 95% interval is recomputed from the
counts with core.wilson and checked against the scorecard's own value.

Custody files: scorecard_custody/<task>.json is the scorecard of a task with the custody layer on
(plate_chain, written by `run.py baseline`); scorecard_custody/<task>.custody.json holds the gate
counts derived for the 5 tasks (written by tools/custody_report.py). They are read only by
--check-readme and never enter summary.json, so summary.json and SUMMARY.md keep their bytes.

Judge versions: scorecard/<env>.json in the working tree holds judge version 2. The judge version 1
numbers are read, read-only, with `git show be17ce7:scorecard/<env>.json` (the scorecards of commit
be17ce7) and carried per task, policy and split under "version1", beside the version 2 numbers.
"""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import importlib  # noqa: E402
import inspect  # noqa: E402
import json  # noqa: E402
import re  # noqa: E402
import subprocess  # noqa: E402

from core import wilson  # noqa: E402
from core.env import OUTCOMES  # noqa: E402

SCORECARD = os.path.join(ROOT, "scorecard")
CUSTODY = os.path.join(ROOT, "scorecard_custody")
CUSTODY_SECTION = "sample tracking, provenance and qc gates"
FIDELITY = "bmg_clariostar_fidelity.json"
OUT_JSON = os.path.join(SCORECARD, "summary.json")
OUT_MD = os.path.join(SCORECARD, "SUMMARY.md")
README = os.path.join(ROOT, "README.md")
POLICY_ORDER = ("scripted", "blind", "always_hold")
SPLIT_ORDER = ("ordinary", "heldout")
STATUSES = ("document", "open_driver", "recording")
CHECKED_SECTIONS = ("results", "real-record check")
# words around a number that are labels, not results: "Wilson 95%"
LABEL_NUMBERS = {"95"}
# "judge version 1", "version 2": a label, not a result
VERSION_LABEL = re.compile(r"\b([Vv]ersion|[Vv]ersions) (\d)(?: and (\d))?\b")
V1_COMMIT = "be17ce7"


def rel(path):
    return os.path.relpath(path, ROOT).replace(os.sep, "/")


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def f3(x):
    return "%.3f" % x


def block(stats, where):
    """Recompute fraction and interval from the counts; check them against the scorecard."""
    n = stats["n"]
    k = stats["resolved_correctly"]
    outcomes = {name: stats["outcomes"].get(name, 0) for name in OUTCOMES}
    if sum(outcomes.values()) != n:
        raise SystemExit("%s: outcome counts add to %d, n is %d" % (where, sum(outcomes.values()), n))
    fraction = k / n if n else 0.0
    lo, hi = wilson(k, n)
    if abs(fraction - stats["resolved_fraction"]) > 1e-6 or any(
            abs(a - b) > 1e-6 for a, b in zip((lo, hi), stats["wilson95"])):
        raise SystemExit("%s: scorecard fraction or interval differs from the counts" % where)
    return {
        "n": n,
        "resolvable": stats["resolvable"],
        "outcomes": outcomes,
        "resolved_correctly": k,
        "resolved_fraction": round(fraction, 6),
        "wilson95": [round(lo, 6), round(hi, 6)],
        "shown": {"fraction": f3(fraction), "wilson95": [f3(lo), f3(hi)]},
    }


def git_show_json(commit, relpath):
    """A file of an earlier commit, read with `git show` (read-only)."""
    try:
        out = subprocess.run(["git", "show", "%s:%s" % (commit, relpath)], cwd=ROOT,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
    except (OSError, subprocess.CalledProcessError) as err:
        raise SystemExit("git show %s:%s failed: %s" % (commit, relpath, err))
    return json.loads(out.stdout.decode("utf-8"))


def version1(key):
    """Judge version 1 numbers of 1 task, per policy and split, from the scorecard at V1_COMMIT."""
    relpath = "scorecard/%s.json" % key
    paths = subprocess.check_output(["git", "ls-tree", "--name-only", V1_COMMIT, "--", relpath], cwd=ROOT)
    if not paths.strip():
        return {"source": None, "policies": {}}
    card = git_show_json(V1_COMMIT, relpath)
    if card.get("label") != "SYNTHETIC" or card.get("hardware_validation") != "pending":
        raise SystemExit("%s at %s: not labelled SYNTHETIC / Hardware validation: pending" % (relpath, V1_COMMIT))
    names = [p for p in POLICY_ORDER if p in card["policies"]] + [
        p for p in card["policies"] if p not in POLICY_ORDER]
    policies = {}
    for policy in names:
        policies[policy] = {split: block(card["policies"][policy][split]["all"],
                                         "%s at %s %s %s" % (key, V1_COMMIT, policy, split))
                            for split in SPLIT_ORDER if split in card["policies"][policy]}
    return {"source": "git show %s:%s" % (V1_COMMIT, relpath), "policies": policies}


def task_cards():
    keys = sorted(f[:-5] for f in os.listdir(SCORECARD)
                  if f.endswith(".json") and f != FIDELITY and f != "summary.json")
    tasks = {}
    for key in keys:
        path = os.path.join(SCORECARD, key + ".json")
        card = load_json(path)
        if card.get("label") != "SYNTHETIC" or card.get("hardware_validation") != "pending":
            raise SystemExit("%s: not labelled SYNTHETIC / Hardware validation: pending" % rel(path))
        policies = {}
        names = [p for p in POLICY_ORDER if p in card["policies"]] + [
            p for p in card["policies"] if p not in POLICY_ORDER]
        for policy in names:
            splits = {}
            for split in SPLIT_ORDER:
                if split not in card["policies"][policy]:
                    continue
                s = card["policies"][policy][split]
                where = "%s %s %s" % (key, policy, split)
                entry = block(s["all"], where)
                entry["families"] = {fam: block(fs, "%s %s" % (where, fam))
                                     for fam, fs in s.get("families", {}).items()}
                splits[split] = entry
            policies[policy] = splits
        tasks[key] = {
            "source": rel(path),
            "hall_ids": list(card.get("hall_ids", [])),
            "episodes_per_family": card.get("episodes_per_family"),
            "salt": card.get("salt", ""),
            "heldout_source": card.get("heldout_source"),
            "heldout_families": list(card.get("heldout_motivation", {})),
            "policies": policies,
            "version1": version1(key),
        }
    return tasks


def custody_cards():
    """The files of scorecard_custody/, for the README check only.

    tasks:   {task: {"policies": {policy: {split: block}}, "known": card}} from <task>.json
             (tasks with the custody layer on; fractions and intervals recomputed as for
             scorecard/)
    derived: {task: card} from <task>.custody.json (gate counts of the 5 tasks)
    """
    out = {"tasks": {}, "derived": {}}
    if not os.path.isdir(CUSTODY):
        return out
    for name in sorted(os.listdir(CUSTODY)):
        if not name.endswith(".json"):
            continue
        path = os.path.join(CUSTODY, name)
        card = load_json(path)
        if card.get("label") != "SYNTHETIC" or card.get("hardware_validation") != "pending":
            raise SystemExit("%s: not labelled SYNTHETIC / Hardware validation: pending" % rel(path))
        if name.endswith(".custody.json"):
            out["derived"][name[:-len(".custody.json")]] = card
            continue
        key = name[:-5]
        policies = {}
        for policy, per_split in card["policies"].items():
            policies[policy] = {}
            for split, sb in per_split.items():
                where = "%s %s %s" % (rel(path), policy, split)
                entry = block(sb["all"], where)
                entry["families"] = {fam: block(fs, "%s %s" % (where, fam))
                                     for fam, fs in sb.get("families", {}).items()}
                policies[policy][split] = entry
        out["tasks"][key] = {"source": rel(path), "policies": policies, "card": card}
    return out


def fidelity_card():
    path = os.path.join(SCORECARD, FIDELITY)
    if not os.path.exists(path):
        return None
    card = load_json(path)
    rows = []
    for r in card["results"]:
        n = r["n_test"]
        row = {"k": r["k"], "n_test": n, "a": r["a"], "b": r["b"],
               "mean_abs_error_od": r["mean_abs_error_od"], "max_abs_error_od": r["max_abs_error_od"]}
        for tol in ("task_tolerance", "tight_tolerance"):
            within = r[tol]["within"]
            lo, hi = wilson(within, n)
            if any(abs(round(a, 4) - b) > 1e-9 for a, b in zip((lo, hi), r[tol]["wilson95"])):
                raise SystemExit("%s k=%d %s: interval differs from the counts" % (FIDELITY, r["k"], tol))
            # shown with the 4 decimals the fidelity JSON stores: rounding those to 3 again would
            # round twice (33 of 48: upper bound 0.80054, stored 0.8005, which would give 0.800)
            row[tol] = {"within": within, "fraction": round(within / n, 4),
                        "wilson95": [round(lo, 4), round(hi, 4)],
                        "shown": {"fraction": "%.4f" % (within / n),
                                  "wilson95": ["%.4f" % lo, "%.4f" % hi]}}
        rows.append(row)
    return {
        "source": rel(path),
        "label": card["label"],
        "what": card["what"],
        "same_plate_same_unit": card["same_plate_same_unit"],
        "excluded_count": card["excluded_count"],
        "rows": rows,
        "cannot_show": card["cannot_show"],
    }


def notes_hall_ids(key):
    path = os.path.join(ROOT, "notes", key + ".md")
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        for line in f:
            m = re.match(r"Hall ids?: (.+)", line.strip())
            if m:
                text = re.split(r" \(|\.$", m.group(1))[0]
                return [h.strip() for h in text.split(",") if h.strip()]
    return []


def slices(tasks):
    keys = sorted(f[:-3] for f in os.listdir(os.path.join(ROOT, "drivers"))
                  if f.endswith(".py") and not f.startswith("_"))
    out = {}
    for key in keys:
        backend = importlib.import_module("drivers.%s" % key).Backend
        ops = sorted(name for name, _ in inspect.getmembers(backend, inspect.isfunction)
                     if not name.startswith("_"))
        evidence = load_json(os.path.join(ROOT, "evidence", key + ".json"))
        counts = {s: sum(1 for e in evidence if e.get("status") == s) for s in STATUSES}
        other = len(evidence) - sum(counts.values())
        if other:
            raise SystemExit("evidence/%s.json: %d examples with another status" % (key, other))
        has_env = os.path.exists(os.path.join(ROOT, "envs", key + ".py"))
        out[key] = {
            "hall_ids": tasks[key]["hall_ids"] if key in tasks else notes_hall_ids(key),
            "env": has_env,
            "operations": len(ops),
            "operation_names": ops,
            "evidence_total": len(evidence),
            "evidence": counts,
        }
    return out


def compute():
    tasks = task_cards()
    return {
        "label": "SYNTHETIC",
        "hardware_validation": "pending",
        "note": ("Task numbers are simulation performance against twins; the gap to a real unit is "
                 "unmeasured. Generated by tools/summary.py from the files under sources."),
        "judge_versions": {
            "version2": "tasks.<task>.policies: scorecard/<task>.json in the working tree",
            "version1": "tasks.<task>.version1: git show %s:scorecard/<task>.json" % V1_COMMIT,
        },
        "sources": sorted([t["source"] for t in tasks.values()] + ["scorecard/" + FIDELITY]),
        "tasks": tasks,
        "fidelity": fidelity_card(),
        "slices": slices(tasks),
    }


# ---- markdown ----

def result_cell(b):
    return "%d of %d, %s [%s, %s]" % ((b["resolved_correctly"], b["n"], b["shown"]["fraction"]) +
                                      tuple(b["shown"]["wilson95"]))


def counts_cells(b):
    return [str(b["n"])] + [str(b["outcomes"][o]) for o in OUTCOMES] + [
        str(b["resolved_correctly"]), b["shown"]["fraction"],
        "[%s, %s]" % tuple(b["shown"]["wilson95"])]


def markdown(s):
    out = ["# Scorecard summary", "",
           "SYNTHETIC. Hardware validation: pending.", "",
           "Generated by tools/summary.py from the scorecard JSON files; do not edit by hand. Every "
           "task number is simulation performance against a twin; nothing here was run on an "
           "instrument, and the gap to a real unit is unmeasured.", "",
           "Resolved correctly = pass in a resolvable case, or justified_hold in a case the "
           "readouts could not resolve. Fractions are resolved correctly / n, with a Wilson 95% "
           "interval recomputed from the counts.", ""]
    head = ("| policy | split | n | " + " | ".join(OUTCOMES) +
            " | resolved | fraction | Wilson 95% |")
    sep = "|" + "---|" * (len(OUTCOMES) + 6)
    out += ["## Judge version 1 against judge version 2", "",
            "Version 1: the scorecards of commit %s, read with `git show %s:scorecard/<task>.json`. "
            "Version 2: the scorecards in this folder. Where both versions exist, they share "
            "the policies, cases and n. New tasks have only version 2 scores. Each cell: resolved of n, fraction [Wilson 95%%]." % (V1_COMMIT, V1_COMMIT), "",
            "| task | policy | split | n | version 1 | version 2 |", "|---|---|---|---|---|---|"]
    for key, t in s["tasks"].items():
        for policy, splits in t["policies"].items():
            for split, b in splits.items():
                v1 = t["version1"]["policies"].get(policy, {}).get(split)
                out.append("| %s | %s | %s | %d | %s | %s |" % (
                    key, policy, split, b["n"], result_cell(v1) if v1 else "none", result_cell(b)))
    out.append("")
    for key, t in s["tasks"].items():
        out += ["## %s" % key, "",
                "Hall ids: %s. Episodes per family: %s. Held-out families from %s." % (
                    ", ".join(t["hall_ids"]) or "none", t["episodes_per_family"],
                    t["heldout_source"] or "none"), "",
                head, sep]
        for policy, splits in t["policies"].items():
            for split, b in splits.items():
                out.append("| %s | %s | %s |" % (policy, split, " | ".join(counts_cells(b))))
        out += ["", "Held-out families:", "",
                "| family | policy | n | " + " | ".join(OUTCOMES) +
                " | resolved | fraction | Wilson 95% |", sep]
        for fam in t["heldout_families"]:
            for policy, splits in t["policies"].items():
                b = splits.get("heldout", {}).get("families", {}).get(fam)
                if b is not None:
                    out.append("| %s | %s | %s |" % (fam, policy, " | ".join(counts_cells(b))))
        out.append("")
    f = s["fidelity"]
    if f:
        out += ["## Fidelity: CLARIOstar twin readout against real reader records", "",
                f["label"], "", f["what"], "",
                "Same plate on the same unit: %s. Excluded wells: %d. Source: %s." % (
                    f["same_plate_same_unit"], f["excluded_count"], f["source"]), "",
                "| k | test wells | within task tol. | fraction | Wilson 95% | within tight tol. | "
                "fraction | Wilson 95% | mean abs error (OD) | max abs error (OD) | a | b |",
                "|" + "---|" * 12]
        for r in f["rows"]:
            ta, ti = r["task_tolerance"], r["tight_tolerance"]
            out.append("| %d | %d | %d | %s | [%s, %s] | %d | %s | [%s, %s] | %.4f | %.4f | %.4f | %.4f |" % (
                r["k"], r["n_test"], ta["within"], ta["shown"]["fraction"],
                ta["shown"]["wilson95"][0], ta["shown"]["wilson95"][1], ti["within"],
                ti["shown"]["fraction"], ti["shown"]["wilson95"][0], ti["shown"]["wilson95"][1],
                r["mean_abs_error_od"], r["max_abs_error_od"], r["a"], r["b"]))
        out += ["", "What this cannot show:", ""] + ["- " + c for c in f["cannot_show"]] + [""]
    out += ["## Slices", "",
            "Operations = public methods of drivers/<slice>.py Backend. Evidence = examples in "
            "evidence/<slice>.json by status.", "",
            "| slice | hall ids | env | operations | evidence | document | open_driver | recording |",
            "|---|---|---|---|---|---|---|---|"]
    for key, sl in s["slices"].items():
        out.append("| %s | %s | %s | %d | %d | %d | %d | %d |" % (
            key, ", ".join(sl["hall_ids"]) or "none", "yes" if sl["env"] else "no",
            sl["operations"], sl["evidence_total"], sl["evidence"]["document"],
            sl["evidence"]["open_driver"], sl["evidence"]["recording"]))
    out.append("")
    return "\n".join(out)


def dump(s):
    return json.dumps(s, indent=1, sort_keys=False) + "\n"


# ---- README check ----

NUMBER = re.compile(r"(?<![A-Za-z0-9_.])-?\d+(?:\.\d+)?(?![A-Za-z0-9_])")


def known_numbers(s):
    """Every number in summary.json and the fidelity JSON, as the strings a page may show."""
    found = set()

    def walk(o):
        if isinstance(o, bool):
            return
        if isinstance(o, int):
            found.add(str(o))
        elif isinstance(o, float):
            for fmt in ("%.3f", "%.4f", "%.2f", "%.1f"):
                found.add(fmt % o)
            found.add(repr(o))
            if o == int(o):
                found.add(str(int(o)))
        elif isinstance(o, str):
            if re.fullmatch(r"-?\d+(?:\.\d+)?", o):
                found.add(o)
        elif isinstance(o, dict):
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    walk(s)
    walk(load_json(os.path.join(SCORECARD, FIDELITY)))
    return found


def custody_known(c):
    """Every number in the files of scorecard_custody/, as the strings a page may show, plus the
    shown fractions and intervals recomputed from their counts."""
    found = known_numbers({"tasks": {k: {"policies": t["policies"], "card": t["card"]}
                                     for k, t in c["tasks"].items()},
                           "derived": c["derived"]})
    return found


def derived_cell(cell, k, n):
    """A cell of the derived gate table: "K of N", or "none" when N is 0."""
    if n == 0:
        return cell == "none"
    return cell == "%d of %d" % (k, n)


def check_custody_rows(header, row, c, version, problems):
    """Rows that belong to scorecard_custody/: a task with the custody layer on (task | policy |
    ordinary | held-out), or a derived gate row (task | policy | 4 cells named by the header).
    Returns the number of cells checked, or None when the row is not one of these."""
    task = row[0].strip("`")
    policy = row[1].strip("`") if len(row) > 1 else ""
    if task in c["tasks"] and policy in c["tasks"][task]["policies"]:
        if version == 1:
            problems.append("%s %s: a version 1 table, but this task has only version 2" % (task, policy))
            return 1
        blocks = c["tasks"][task]["policies"][policy]
        checked = 0
        for split, cell in zip(SPLIT_ORDER, row[2:4]):
            checked += 1
            b = blocks.get(split)
            if b is None:
                if not cell.startswith("none"):
                    problems.append("%s %s %s: the task has no %s families, the cell says %r" % (
                        task, policy, split, split, cell))
                continue
            m = RESULT_CELL.fullmatch(cell)
            want = (str(b["resolved_correctly"]), str(b["n"]), b["shown"]["fraction"],
                    b["shown"]["wilson95"][0], b["shown"]["wilson95"][1])
            if m is None or m.groups() != want:
                problems.append("%s %s %s: README %r, %s says %s" % (
                    task, policy, split, cell, c["tasks"][task]["source"], want))
        return checked
    if task in c["derived"] and policy in c["derived"][task]["policies"] and len(row) >= 6:
        per_split = c["derived"][task]["policies"][policy]
        checked = 0
        for name, cell in zip(header[2:], row[2:]):
            low = name.lower()
            split = "heldout" if low.startswith("held-out") else "ordinary" if low.startswith("ordinary") else None
            if split is None:
                continue
            checked += 1
            b = per_split.get(split, {}).get("all")
            if b is None:
                problems.append("derived %s %s: no %s split" % (task, policy, split))
            elif "gated" in low:
                if not derived_cell(cell, b["all_gated"], b["with_gated_action"]):
                    problems.append("derived %s %s %s all gated: README %r, file %d of %d" % (
                        task, policy, split, cell, b["all_gated"], b["with_gated_action"]))
            elif "traced" in low:
                if not derived_cell(cell, b["values_traceable"], b["values_reported"]):
                    problems.append("derived %s %s %s traced: README %r, file %d of %d" % (
                        task, policy, split, cell, b["values_traceable"], b["values_reported"]))
            else:
                problems.append("derived %s %s: column %r is neither gated nor traced" % (task, policy, name))
        return checked
    return None


def readme_sections(text):
    """[(heading, [lines])] for the level-2 sections of README.md."""
    sections, title, lines = [], "", []
    for line in text.splitlines():
        if line.startswith("## "):
            sections.append((title, lines))
            title, lines = line[3:].strip(), []
        else:
            lines.append(line)
    sections.append((title, lines))
    return sections


def cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def table_rows(lines, with_header=False):
    """Data rows of markdown tables (header and separator rows dropped), as cell lists; with
    with_header, as (header cells, row cells)."""
    rows, previous, header = [], "", []
    for line in lines:
        s = line.strip()
        if s.startswith("|") and not re.fullmatch(r"\|[\s:|-]+\|", s):
            if not (previous.startswith("|")):
                previous = s  # header row
                header = cells(s)
                continue
            rows.append((header, cells(s)) if with_header else cells(s))
        previous = s if s.startswith("|") else ""
    return rows


# "K of N, F [L, H]" (K of N may be left out, as in the smaller version 1 table)
RESULT_CELL = re.compile(r"(?:(\d+) of (\d+), )?(\d\.\d{3}) \[(\d\.\d{3}), (\d\.\d{3})\]")


def table_version(header):
    """1 for a table whose header names version 1, else 2 (the current judge)."""
    return 1 if any(re.search(r"\b[Vv]ersion 1\b", h) for h in header) else 2


def check_readme(s):
    if not os.path.exists(README):
        print("README.md not found")
        return 1
    with open(README, encoding="utf-8") as f:
        text = f.read()
    known = known_numbers(s)
    c = custody_cards()
    known_c = custody_known(c) | known
    problems = []
    checked = 0
    seen_rows = set()
    custody_rows = set()
    derived_rows = set()
    custody_section = False
    for title, lines in readme_sections(text):
        in_custody = title.lower().startswith(CUSTODY_SECTION)
        custody_section = custody_section or in_custody
        checked_section = in_custody or any(title.lower().startswith(w) for w in CHECKED_SECTIONS)
        # 1. the slice table: its count columns must equal summary.json slices
        for row in table_rows(lines):
            key = row[0].strip("`")
            if key in s["slices"] and len(row) >= 7 and not checked_section:
                sl = s["slices"][key]
                want = [str(sl["operations"]), str(sl["evidence"]["document"]),
                        str(sl["evidence"]["open_driver"]), str(sl["evidence"]["recording"])]
                got = [row[4], row[5], row[6], row[7]] if len(row) >= 8 else []
                checked += 1
                if got != want:
                    problems.append("slice table row %s: %s, summary.json says %s" % (key, got, want))
        if not checked_section:
            continue
        # 2. results tables: a row "task | policy | ordinary | heldout" must match its own block,
        #    of judge version 1 when the table's header names version 1, else of version 2
        custody_lines = set()
        for header, row in table_rows(lines, with_header=True):
            task, policy = row[0].strip("`"), row[1].strip("`") if len(row) > 1 else ""
            n = check_custody_rows(header, row, c, table_version(header), problems)
            if n is not None:
                checked += n
                custody_lines.add(tuple(row))
                if task in c["tasks"]:
                    custody_rows.add((title.lower().split(" (")[0], task, policy))
                else:
                    derived_rows.add(task)
                continue
            if task in s["tasks"] and policy in s["tasks"][task]["policies"]:
                version = table_version(header)
                blocks = (s["tasks"][task]["version1"]["policies"] if version == 1
                          else s["tasks"][task]["policies"]).get(policy, {})
                if title.lower().startswith("results"):
                    seen_rows.add((version, task, policy))
                for split, cell in zip(SPLIT_ORDER, row[2:4]):
                    b = blocks.get(split)
                    m = RESULT_CELL.fullmatch(cell)
                    checked += 1
                    if b is None and split == "heldout" and cell == "none: no held-out families yet":
                        continue
                    if b is None or m is None:
                        problems.append("version %d %s %s %s: cell %r does not read "
                                        "'K of N, F [L, H]' or 'F [L, H]'" % (version, task, policy, split, cell))
                        continue
                    want = (str(b["resolved_correctly"]), str(b["n"]), b["shown"]["fraction"],
                            b["shown"]["wilson95"][0], b["shown"]["wilson95"][1])
                    got = m.groups()
                    if got[0] is None:  # the short form: compare what it shows
                        got, want = got[2:], want[2:]
                    if got != want:
                        problems.append("version %d %s %s %s: README %s, summary.json %s" % (
                            version, task, policy, split, got, want))
        # 3. every other number in these sections (tables and prose) must be a known number
        in_code = False
        for line in lines:
            if line.strip().startswith("```"):
                in_code = not in_code
                continue
            if in_code:
                continue
            s_line = line.strip()
            in_rows = s_line.startswith("|") and tuple(cells(s_line)) in custody_lines
            allowed = known_c if (in_custody or in_rows) else known
            for token in NUMBER.findall(VERSION_LABEL.sub("version", line.replace("`", " "))):
                checked += 1
                if token not in allowed and token not in LABEL_NUMBERS:
                    problems.append("section %r: %r is not in summary.json or the fidelity JSON%s: %s" % (
                        title, token, " or scorecard_custody/" if allowed is known_c else "",
                        line.strip()[:100]))
    # 4. Require a row for each policy evaluated under each judge version.
    for version in (2, 1):
        for task, t in s["tasks"].items():
            policies = t["policies"] if version == 2 else t["version1"]["policies"]
            for policy in policies:
                checked += 1
                if (version, task, policy) not in seen_rows:
                    problems.append("Results: no version %d row for %s %s" % (version, task, policy))
    # 5. tasks with the custody layer on: a row per policy in Results and in the custody section;
    #    every derived task in the custody section's gate table
    if (c["tasks"] or c["derived"]) and not custody_section:
        problems.append("no section named %r" % "Sample tracking, provenance and QC gates")
    for task, t in c["tasks"].items():
        for policy in t["policies"]:
            for where in ("results", CUSTODY_SECTION):
                checked += 1
                if (where, task, policy) not in custody_rows:
                    problems.append("%s: no row for %s %s" % (where, task, policy))
    for task in c["derived"]:
        checked += 1
        if task not in derived_rows:
            problems.append("%s: no derived gate row for %s" % (CUSTODY_SECTION, task))
    for p in problems:
        print("README check: " + p)
    print("README check: %d numbers and cells checked, %d problems" % (checked, len(problems)))
    return 1 if problems else 0


def main(argv):
    s = compute()
    if "--check-readme" in argv:
        return check_readme(s)
    md = markdown(s)
    js = dump(s)
    if "--check" in argv:
        same = True
        for path, new in ((OUT_JSON, js), (OUT_MD, md)):
            old = open(path, encoding="utf-8").read() if os.path.exists(path) else None
            if old != new:
                print("%s differs from a fresh computation" % rel(path))
                same = False
        return 0 if same else 1
    with open(OUT_JSON, "w", encoding="ascii") as f:
        f.write(js)
    with open(OUT_MD, "w", encoding="ascii") as f:
        f.write(md)
    print("SYNTHETIC. Hardware validation: pending.")
    print("wrote %s and %s" % (rel(OUT_JSON), rel(OUT_MD)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
