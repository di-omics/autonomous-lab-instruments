"""Run every twin through every case and write the shareable report.

    python3 -B -I bench_worlds/report.py            # compare with the committed report
    python3 -B -I bench_worlds/report.py --write    # refresh it after a change
"""

import argparse
from collections import Counter
import csv
import hashlib
import io
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from bench_worlds import CASES, CLASSES, HERE, POLICIES, TWINS, play
from fleet.backends import BackendRegistry

SEEDS = 4
COVERAGE = {"observation_only": 0, "data_only": 1, "device_facing": 2}
PAGE = ROOT.parent / "twins/twins.json"


def check_role(registry, key, row):
    """Check software claims by resolving the actual callable without creating a device."""
    item = registry.describe(key)
    if item["coverage"] != row["coverage"]:
        raise ValueError(f"stale coverage for {key}")
    try:
        operation = registry.adapter(key)
    except LookupError:
        operation = None
    has_code = row["coverage"] != "observation_only"
    if callable(operation) != has_code or (int(row["adapter_checks"]) > 0) != has_code:
        raise ValueError(f"adapter or synthetic evidence mismatch for {key}")
    if item["local_role"] == "local_device_adapter":
        return "adapter"
    return {"device_facing": "readback", "data_only": "data", "observation_only": "gap"}[row["coverage"]]


def read_results(path, column):
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream, delimiter="\t"))
    if sorted(row[column] for row in rows) != sorted(TWINS):
        raise ValueError(f"missing, extra or duplicate IDs in {path.name}")
    return {row[column]: row for row in rows}


def evidence(key, reference, record):
    if (reference["id"] != key or reference["status"] != "pass" or reference["false_accepts"] != "0"
            or reference["unnecessary_holds"] != "0" or reference["seeded_episodes"] != "48"
            or reference["passed"] != reference["seeded_episodes"]):
        raise ValueError(f"unexpected reference result for {key}")
    if (record["hall_id"] != key or record["class"] != TWINS[key] or record["hardware_runs"] != "0"
            or [record[c] for c in ("reports", "holds", "rejected")] != ["3", "3", "24"]
            or len(bytes.fromhex(record["trace_sha256"])) != 32):
        raise ValueError(f"unexpected import result for {key}")
    return int(reference["passed"]), sum(int(record[c]) for c in ("reports", "holds", "rejected"))


def build():
    hall = json.loads((ROOT.parent / "data/inventory.json").read_text(encoding="utf-8"))
    entries = {e["id"]: e for e in hall["instruments"]}
    catalog = json.loads((ROOT / "fleet/interfaces/catalog.json").read_text(encoding="utf-8"))["instruments"]
    by_id = read_results(ROOT / "fleet/results/adapter_coverage.tsv", "hall_id")
    references = read_results(ROOT / "fleet/results/instrument_results.tsv", "id")
    imports = read_results(HERE / "results/world_records.tsv", "hall_id")
    registry = BackendRegistry()
    coverage = {k: row["coverage"] for k, row in by_id.items()}
    roles = {key: check_role(registry, key, row) for key, row in by_id.items()}
    if not set(TWINS) == set(entries) == set(catalog) == set(coverage):
        raise ValueError("twins, hall, catalog and driver table name different instruments")
    totals = {p: {c: 0 for c in CASES} for p in POLICIES}
    digest, rows, page = hashlib.sha256(), [], []
    aisles = hall["meta"]["aisle_order"]
    for key in sorted(TWINS):
        entry, spec, won = entries[key], CLASSES[TWINS[key]], Counter()
        for case in CASES:
            for seed in range(SEEDS):
                for policy in POLICIES:
                    world = play(key, seed, case, policy)
                    won[policy] += world.outcome["correct"]
                    totals[policy][case] += world.outcome["correct"]
                    digest.update(json.dumps([key, case, seed, policy, world.log, world.outcome], sort_keys=True).encode())
        adapter = catalog[key]["local_adapter"]
        wire = bool(adapter) and adapter.isidentifier() and (ROOT / "twins" / (adapter + ".py")).is_file()
        trials = len(CASES) * SEEDS
        ref_passed, import_checks = evidence(key, references[key], imports[key])
        rows.append([key, entry["manufacturer"], entry["model"], hall["meta"]["category_names"][entry["category"]], spec["name"],
                     spec["carrier"], spec["quantity"], spec["unit"], " ".join(spec["operations"].values()),
                     f"{won['scripted']}/{trials}", f"{won['blind']}/{trials}", "yes" if wire else "no", coverage[key], 0, roles[key], by_id[key]["adapter_checks"],
                     ref_passed, import_checks])
        page.append([key, entry["manufacturer"], entry["model"], aisles.index(entry["category"]), TWINS[key], COVERAGE[coverage[key]], int(wire),
                     roles[key], int(by_id[key]["adapter_checks"]), won["scripted"], trials, ref_passed, import_checks])
    out = io.StringIO()
    writer = csv.writer(out, delimiter="\t", lineterminator="\n")
    writer.writerow(["hall_id", "manufacturer", "model", "aisle", "twin_class", "carrier", "quantity", "unit", "operations",
                     "scripted_correct", "blind_correct", "protocol_twin", "driver_coverage", "hardware_runs", "software_role", "adapter_checks",
                     "reference_passed", "import_checks"])
    writer.writerows(rows)
    trials = len(TWINS) * len(CASES) * SEEDS
    card = {"label": "SYNTHETIC", "hardware_runs": 0, "instruments": len(TWINS), "instruments_with_a_twin": len(rows),
            "classes": len(set(TWINS.values())), "cases": list(CASES), "seeds": SEEDS, "trials_per_policy": trials,
            "correct": {p: sum(v.values()) for p, v in totals.items()}, "correct_by_case": totals,
            "software": dict(Counter(roles.values())), "protocol_twins": sum(r[11] == "yes" for r in rows), "episodes_sha256": digest.hexdigest()}
    site = {"meta": {k: card[k] for k in ("instruments", "classes", "trials_per_policy", "correct", "protocol_twins", "software")},
            "aisles": [hall["meta"]["category_names"][a] for a in aisles], "twins": page}
    return {HERE / "results/twins.tsv": out.getvalue(), HERE / "results/scorecard.json": json.dumps(card, indent=2) + "\n",
            PAGE: json.dumps(site, separators=(",", ":"), ensure_ascii=True) + "\n"}, card


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    files, card = build()
    for path, text in files.items():
        if args.write:
            path.parent.mkdir(exist_ok=True)
            path.write_text(text, encoding="utf-8")
        elif path.read_text(encoding="utf-8") != text:
            raise SystemExit(f"{path.name} differs from a fresh run")
    print(json.dumps({k: v for k, v in card.items() if k != "correct_by_case"}, indent=2))


if __name__ == "__main__":
    main()
