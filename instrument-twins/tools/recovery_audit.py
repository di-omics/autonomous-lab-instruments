"""Audit stored synthetic scorecards without importing their runner or running a policy.

The selected cases form a retrospective development set. Freeze the selection rule
before any new evaluation. Blind replay is one negative control, not every possible
observation-independent policy.
"""
from collections import Counter
import hashlib
import json
import subprocess
from pathlib import Path

BASELINE = "06dcdf4673539335cf4292edef4181094d1f0658"
REVISED = "8d251dad77f7ab6b14a2cc008c671b59b3b71998"
POLICIES = ("scripted", "blind", "always_hold")
OUTCOMES = {"pass", "false_report", "harm", "justified_hold", "unneeded_hold", "out_of_budget"}


def require(ok, label):
    if not ok:
        raise ValueError(label)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def combined(files):
    return digest("".join(f"{key} {files[key]}\n" for key in sorted(files)).encode())


def classify(nominal, recovery, scripted_nominal, scripted_recovery, n):
    """Return one label for one environment/family pair across all seeds."""
    require(type(n) is int and n > 0, "invalid sample count")
    require(all(type(x) is int and 0 <= x <= n for x in
                (nominal, recovery, scripted_nominal, scripted_recovery)), "invalid count")
    if scripted_nominal != n or scripted_recovery != n:
        return "reference_failed"
    if recovery:
        return "blind_pass"
    if nominal != n:
        return "weak_control"
    return "candidate"


def verified_counts(block, resolvable, seeds):
    raw = block["outcomes"]
    require(set(raw) == OUTCOMES and all(type(x) is int and x >= 0 for x in raw.values()),
            "incomplete outcome counts")
    require(block["n"] == sum(raw.values()) == seeds and
            block["resolvable"] == (seeds if resolvable else 0), "family denominator mismatch")
    success = raw["pass"] if resolvable else raw["justified_hold"]
    require(success == block["resolved_correctly"], "incorrect success count")
    return Counter(raw)


def verify_card(card, task, entry, seeds, salt):
    key = entry["hall_id"]
    require(card["label"] == "SYNTHETIC" and card["hardware_validation"] == "pending"
            and card["salt"] == salt and card["episodes_per_family"] == seeds,
            f"wrong evidence or seed setting for {key}")
    require(task["hall_id"] == key and card["hall_ids"] == [key] and
            card["spec_file"] == f"specs/{key}.json" and card["task_file"] == f"tasks/{key}.json"
            and card["operation"] == task["operation"] == entry["operation"],
            f"wrong identity or operation for {key}")
    require(set(card["policies"]) == set(POLICIES), "unexpected policy set")
    expected = {part for part in ("ordinary", "heldout") if entry[part]}
    require("nominal" in entry["ordinary"] and set(task["families"]) == {"ordinary", "heldout"},
            "missing nominal control or unexpected task split")
    scores = {}
    for part in ("ordinary", "heldout"):
        required = task["families"][part]
        require(len(entry[part]) == len(required) and set(required) == set(entry[part]),
                "index family mismatch")
        if not required:
            continue
        for name, item in required.items():
            require(item["resolvable"] is (part == "ordinary") and
                    (part == "heldout" or name == "nominal" or name.startswith("recover_")),
                    "unrecognized family")
            scores[part, name] = {}
        for policy in POLICIES:
            results = card["policies"][policy]
            require(set(results) == expected, "policy split mismatch")
            block = results[part]
            require(set(block["families"]) == set(required), "policy family mismatch")
            totals = Counter()
            for name, fam in block["families"].items():
                totals.update(verified_counts(fam, required[name]["resolvable"], seeds))
                scores[part, name][policy] = fam["resolved_correctly"]
            require(verified_counts(block["all"], part == "ordinary", seeds * len(required))
                    == totals, "inconsistent split totals")
    return scores


def load_verified(root, spec_pin, revision=BASELINE):
    """Read a single, hash-checked sweep. No files in the input checkout are modified."""
    root = Path(root)
    # The runner was new at run time. The subsequent commit must contain the
    # same receipt and source bytes, so the parent alone is insufficient.
    require(revision in (BASELINE, REVISED), "unknown scorecard revision")
    # The second run reused the specifications unchanged but revised the
    # fault schedule. Its tool recorded the earlier HEAD while building.
    parent = BASELINE if revision == REVISED else spec_pin
    if revision == REVISED:
        changed_specs = subprocess.check_output(["git", "--no-replace-objects", "diff", "--name-only",
                                                  spec_pin, revision, "--", "specs"], cwd=root)
        require(not changed_specs, "the updated run uses different specs")
    recorded = (root / "records/spec_baselines.json").read_bytes()
    committed = subprocess.check_output(["git", "--no-replace-objects", "show",
                                         revision + ":records/spec_baselines.json"], cwd=root)
    require(recorded == committed, "receipt differs from the pinned baseline")
    changed = subprocess.check_output(["git", "--no-replace-objects", "diff", "--name-only", revision,
                                       "--", "core", "tools/spec_baselines.py", "tasks", "specs"], cwd=root)
    require(not changed, "baseline inputs differ from the saved revision")
    receipt = json.loads(recorded)
    require(receipt["source_commit"] == parent and receipt["schema"] == "spec-baselines-receipt/1"
            and receipt["hardware_runs"] == receipt["model_tokens"] == 0 and
            receipt["label"] == "SYNTHETIC", "wrong source or evidence")
    code = [root / "tools/spec_baselines.py", *(root / "core").glob("*.py")]
    require({str(p.relative_to(root)): digest(p.read_bytes()) for p in code} == receipt["code_sha256"],
            "runner differs from the recorded code")
    cards = root / "scorecard_spec"
    raw = (cards / "SUMMARY.json").read_bytes()
    require(digest(raw) == receipt["summary_json_sha256"] and
            digest((cards / "SUMMARY.md").read_bytes()) == receipt["summary_md_sha256"],
            "summary digest mismatch")
    summary = json.loads(raw)
    seeds = receipt["seeds_per_family"]
    require(summary["label"] == "SYNTHETIC" and summary["hardware_validation"] == "pending"
            and seeds == summary["seeds_per_family"] and receipt["salt"] == summary["salt"],
            "wrong summary evidence")
    index = json.loads((root / "tasks/INDEX.json").read_bytes())
    refs = {r["hall_id"]: r for r in summary["envs"]}
    require(len(refs) == len(summary["envs"]) == index["envs"] == len(index["list"])
            == receipt["environments"] == summary["environments"], "wrong environment count")
    inputs, hashes, rows = {}, {}, {}
    for entry in index["list"]:
        key = entry["hall_id"]
        require(key in refs and key not in rows and Path(key).name == key, "duplicate or unknown ID")
        env = refs[key]["env"]
        require(Path(env).name == env and env.startswith("spec_") and env + ".json" not in hashes,
                "invalid or duplicate environment")
        for folder in ("tasks", "specs"):
            filename = f"{folder}/{key}.json"
            data = (root / filename).read_bytes()
            inputs[filename] = digest(data)
            source = json.loads(data)
            require(source["hall_id"] == key, "source identity mismatch")
            if folder == "tasks":
                task = source
        filename = env + ".json"
        raw = (cards / filename).read_bytes()
        hashes[filename] = digest(raw)
        card = json.loads(raw)
        require(card["env"] == env and card["operation"] == refs[key]["operation"], "wrong card")
        score = verify_card(card, task, entry, seeds, receipt["salt"])
        for policy in POLICIES:
            require([sum(x[policy] for x in score.values()), seeds * len(score)]
                    == refs[key]["policies"][policy], f"score mismatch for {key} / {policy}")
        rows[key] = score
    require(combined(hashes) == receipt["cards_sha256"] and combined(inputs) == receipt["inputs_sha256"],
            "scorecard or input digest mismatch")
    require(set(hashes) == {p.name for p in cards.glob("*.json") if p.name != "SUMMARY.json"},
            "unexpected scorecard")
    require(sum(map(len, rows.values())) == index["families"] == summary["families"]
            == receipt["families"] and summary["episodes"] == receipt["episodes"]
            == seeds * len(POLICIES) * index["families"], "wrong total episodes")
    for policy in POLICIES:
        scores = [v[policy] for row in rows.values() for v in row.values()]
        require(receipt["resolved"][policy] == [sum(scores), seeds * len(scores)]
                == [summary["totals"][policy][f] for f in ("resolved", "episodes")],
                "aggregate score mismatch")
    return rows, seeds, receipt


def audit(root, spec_pin, revision=BASELINE):
    rows, n, receipt = load_verified(root, spec_pin, revision)
    groups = Counter()
    totals = {}
    detail = {}
    for key, scores in rows.items():
        base = scores["ordinary", "nominal"]
        cases = []
        for (part, name), values in scores.items():
            group = "hold" if part == "heldout" else "nominal" if name == "nominal" else "recovery"
            counts = totals.setdefault(group, Counter())
            counts.update(values)
            counts["n"] += n
            if group == "recovery":
                result = classify(base["blind"], values["blind"], base["scripted"], values["scripted"], n)
                cases.append(dict(family=name, group=result, blind=values["blind"], scripted=values["scripted"]))
                groups[result] += 1
        detail[key] = dict(nominal=base["blind"], cases=cases)
    return dict(revision=revision, receipt=receipt["cards_sha256"], seeds=n, totals=totals,
                groups=groups, by_id=detail)
