"""Recompute the reference suite and independently aggregate the archived recovery table."""
from collections import Counter, defaultdict
import csv
import hashlib
import json

from . import CASES, HERE, PROFILES, SHAPES, SimReader, decide, read_report
from .secura import PROFILE, read_secura

COVERAGE = HERE.parent / "fleet/results/adapter_coverage.tsv"
RECEIPT = HERE / "receipt.json"
SEEDS = 8


def trial(key, case, seed):
    reader = SimReader(key, case, seed)
    frame = read_report(reader)
    return {"profile": key, "case": case, "seed": seed, "polls": reader.polls, "frame": frame,
            "expect": CASES[case], "per_channel": decide(key, seed, frame),
            "mean_only": decide(key, seed, frame, mean_only=True)}


def recovery_totals(hall):
    """Count recorded decisions. No claim of rerunning the spec twins here."""
    with (HERE / "recovery.tsv").open(encoding="ascii") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    groups = defaultdict(Counter)
    ids = {r["hall_id"] for r in rows}
    if len(ids) != 19 or not ids <= hall or len(rows) != 58:
        raise ValueError("Recovery sample differs")
    for n, row in enumerate(rows, 1):
        if row["case"] != "case-%02d" % n or row["group"] not in ("nominal", "delayed", "at_reset", "heldout"):
            raise ValueError("Invalid recovery cell")
        counts = {k: int(v) for k, v in row.items() if k not in ("case", "hall_id", "group")}
        if counts["seeds"] != 5 or any(not 0 <= v <= 5 for v in counts.values()):
            raise ValueError("Counts outside recorded range")
        groups[row["group"]].update(counts)
        groups["total"].update(counts)
    return {"profiles": len(ids), "families": len(rows), "scores": dict(groups),
            "source_audit_sha256": "224ccf292ab36814628d413cbd6b3126c5267487fdc2effc147c9c46d58e05ad"}


def run():
    with COVERAGE.open(encoding="utf-8") as f:
        hall = {r["hall_id"] for r in csv.DictReader(f, delimiter="\t")}
    if any(r["hall_candidate"] and r["hall_candidate"] not in hall for r in PROFILES.values()):
        raise ValueError("Invalid Hall cross-reference")
    if set(SHAPES) != {r["fixture"] for r in PROFILES.values()}:
        raise ValueError("Unexercised fixture")
    if read_secura(b"N     +   123.56 g  \r\n", host_confirmed_profile=PROFILE)["grams"] != "123.56":
        raise ValueError("Static decimal fixture differs")
    try:
        read_secura(b"N     +   123.56 kg \r\n", host_confirmed_profile=PROFILE)
    except ValueError:
        pass
    else:
        raise ValueError("Wrong unit was accepted")
    digest = hashlib.sha256()
    matched = Counter()
    false_accepts = Counter()
    for key in sorted(PROFILES):
        for case in CASES:
            for seed in range(SEEDS):
                sample = trial(key, case, seed)
                if sample["per_channel"] != sample["expect"]:
                    raise ValueError(f"Unexpected decision for {key}, {case}, seed {seed}")
                if sample["expect"] == "hold" and sample["mean_only"] == "accept":
                    false_accepts[case] += 1
                matched[case] += 1
                digest.update((json.dumps(sample, sort_keys=True, separators=(",", ":")) + "\n").encode())
    paths = ("__init__.py", "secura.py", "bench.py", "models.tsv", "recovery.tsv")
    return {"schema": "core-lab-reference/1", "label": "SYNTHETIC", "hardware_runs": 0,
            "model_calls": 0, "profiles": len(PROFILES), "shapes": len(SHAPES),
            "seeds": SEEDS, "cases": len(CASES), "correct": sum(matched.values()),
            "per_channel_matches": matched, "mean_only_false_accepts": false_accepts,
            "profile_relations": Counter(r["match"] for r in PROFILES.values()),
            "stream_sha256": digest.hexdigest(), "recorded_recovery": recovery_totals(hall),
            "sha256": {name: hashlib.sha256((HERE / name).read_bytes()).hexdigest() for name in paths}}


def encoded(result):
    return (json.dumps(result, indent=2, sort_keys=True) + "\n").encode("ascii")
