"""List, exercise and score the offline instrument expansion using Python's standard library."""

import csv
import gzip
import hashlib
import json
import os
import re
import sys
import tempfile
from collections import Counter
from contextlib import ExitStack, contextmanager
from pathlib import Path

from core.scenario import seed_for
from . import biophysics, chemistry, circulators, core_lab, cytometry, gap_readback, imaging, monitoring, plate_readers

PACKAGES = (biophysics, chemistry, circulators, core_lab, cytometry, gap_readback, imaging, monitoring, plate_readers)
ROOT = Path(__file__).resolve().parents[1]
HALL_PIN = "72eed81a29aa6abeb9f336df4bef75f9e5cb73cb"
HALL_URL = "https://github.com/di-omics/autonomous-lab-instruments/blob/" + HALL_PIN + "/data/inventory.json"
DEFAULT_SALT = "openrsi-round1-dec11"
DECISIONS = {"accept", "hold"}
METRICS = ("correct_accept", "correct_hold", "false_accept", "false_hold")


def registry():
    entries = {}
    identities = set()
    for package in PACKAGES:
        for p in package.PROFILES:
            key = p["id"]
            if not re.fullmatch("[a-z0-9]+(?:-[a-z0-9]+)*", key) or key in entries:
                raise ValueError("invalid or repeated instrument id: " + key)
            identity = normalized(p["manufacturer"]), normalized(p["model"])
            if identity in identities:
                raise ValueError("repeated manufacturer and model: " + key)
            identities.add(identity)
            scenarios = package.SCENARIOS[p["family"]]
            if set(scenarios.values()) != DECISIONS:
                raise ValueError("each family needs positive and negative cases: " + key)
            if p["api_status"] not in ("unverified", "documented"):
                raise ValueError("unknown API status: " + key)
            if p["api_status"] == "documented" and (
                not p["api_url"].startswith("https://") or p.get("api_kind") not in ("instrument_control", "data_export")
            ):
                raise ValueError("documented API needs its scope and source: " + key)
            entries[key] = (p, package)
    return dict(sorted(entries.items()))


def json_line(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"


def one_trial(p, package, scenario, index, salt):
    seed = seed_for(p["id"], "synthetic-qc", scenario, index, salt)
    observation = package.simulate(p, scenario, seed)
    decision = package.decide(p, observation)
    if decision not in DECISIONS:
        raise ValueError(f'invalid decision for {p["id"]}: {decision}')
    return {"model_id": p["id"], "scenario": scenario, "index": index, "seed": seed,
            "observation": observation, "expected": package.SCENARIOS[p["family"]][scenario],
            "decision": decision}


def metric(expected, decision):
    if decision == expected:
        return "correct_" + decision
    return "false_" + decision


def package_digest():
    digest = hashlib.sha256()
    for path in sorted([*(ROOT / "expansion").rglob("*.py"), core_lab.MODELS]):
        digest.update(path.relative_to(ROOT).as_posix().encode() + b"\0" + path.read_bytes() + b"\0")
    return digest.hexdigest()


@contextmanager
def atomic_file(path, mode):
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = tempfile.NamedTemporaryFile(mode=mode, dir=path.parent, delete=False,
                                         encoding="utf-8" if mode == "w" else None)
    try:
        with handle:
            yield handle
        os.replace(handle.name, path)
    finally:
        Path(handle.name).unlink(missing_ok=True)


def catalog(args):
    for p, pkg in registry().values():
        print(json_line(dict(p, domain=pkg.__name__.split(".")[-1],
                             scenarios=pkg.SCENARIOS[p["family"]])), end="")
    return 0


def demo(args):
    entry = registry().get(args.model_id)
    if entry is None:
        raise SystemExit("unknown model id; run profiles list")
    p, pkg = entry
    cases = pkg.SCENARIOS[p["family"]]
    scenario = args.scenario or next(iter(cases))
    if scenario not in cases:
        raise SystemExit("choose a scenario from " + ", ".join(cases))
    record = one_trial(p, pkg, scenario, args.index, args.salt)
    print(json.dumps(record, indent=2, allow_nan=False))
    return 0


def benchmark(args):
    if args.n < 1:
        raise SystemExit("--n must be a positive number of trials per scenario")
    if args.traces and args.scorecard and args.traces.resolve() == args.scorecard.resolve():
        raise SystemExit("trace and scorecard must have different paths")
    records = {}
    totals = Counter(dict.fromkeys(METRICS, 0))
    data_hash = hashlib.sha256()
    cases = 0
    with ExitStack() as stack:
        traces = None
        if args.traces:
            raw = stack.enter_context(atomic_file(args.traces, "wb"))
            traces = stack.enter_context(gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0, compresslevel=4))
        for key, (p, pkg) in registry().items():
            by_case = {}
            for scenario in pkg.SCENARIOS[p["family"]]:
                outcomes = Counter()
                for index in range(args.n):
                    trial = one_trial(p, pkg, scenario, index, args.salt)
                    outcomes[metric(trial["expected"], trial["decision"])] += 1
                    line = json_line(trial).encode("utf-8")
                    data_hash.update(line)
                    if traces:
                        traces.write(line)
                totals.update(outcomes)
                by_case[scenario] = dict(outcomes)
                cases += 1
            records[key] = {"family": p["family"], "scenarios": by_case}
    summary = {"evidence": "synthetic", "policy": "family QC rules", "hardware_runs_in_batch": 0,
               "profiles": len(records), "model_scenarios": cases, "episodes": sum(totals.values()),
               "seeds_per_model_scenario": args.n, "salt": args.salt, "outcomes": dict(totals),
               "constant_policy_correct": {
                   "always_accept": totals["correct_accept"] + totals["false_hold"],
                   "always_hold": totals["correct_hold"] + totals["false_accept"]},
               "observation_records_sha256": data_hash.hexdigest(),
               "expansion_python_sha256": package_digest(), "python_version": sys.version.split()[0]}
    if args.scorecard:
        with atomic_file(args.scorecard, "w") as output:
            json.dump(dict(summary, instruments=records), output, indent=2, sort_keys=True)
            output.write("\n")
    print(json.dumps(summary, indent=2))
    return int(bool(totals["false_accept"] or totals["false_hold"]))


def normalized(s):
    return re.sub("[^a-z0-9]", "", s.casefold().replace("+", "plus"))


def coverage_rows(hall):
    from tools.driver_queue import interface_scope, local_driver_work
    from run import load_env, slice_keys

    catalog_entries = registry()
    base = {p["id"]: p for p in hall["instruments"]}
    names = {(normalized(p["manufacturer"]), normalized(p["model"])): k for k, p in base.items()}
    public_rows = {r["id"]: r for r in hall["rows"]}
    drivers = local_driver_work()
    envs = {h: key for key in slice_keys("envs") if key != "plate_chain" for h in load_env(key).hall_ids}
    profiles = {}
    for key, (p, pkg) in catalog_entries.items():
        hall_key = p.get("hall_id")
        identity = normalized(p["manufacturer"]), normalized(p["model"])
        if hall_key:
            if hall_key not in base or hall_key in profiles:
                raise ValueError("missing or repeated linked hall instrument: " + hall_key)
        elif key in base or identity in names:
            raise ValueError("new profile matches an unlinked hall entry: " + key)
        row_key = hall_key or key
        if row_key in profiles:
            raise ValueError("duplicate canonical profile: " + row_key)
        profiles[row_key] = (p, pkg)
    rows = []
    for key in sorted(base.keys() | profiles.keys()):
        b = base.get(key, {})
        p, pkg = profiles.get(key, ({}, None))
        refs = [public_rows[r] for r in b.get("rows", ())]
        source = next((url for r in refs for url in r.get("sources", ()) if url), "")
        backend_sources = sorted({d["url"] for r in refs if r["backend"]["level"] == b["backend"]
                                  for d in r["backend"].get("drivers", []) if d.get("url")})
        rows.append(dict(
            id=key, model=b.get("model") or p["model"], manufacturer=b.get("manufacturer") or p["manufacturer"],
            inventory="public_hall" if b else "local_addition", domain=b.get("category") or p.get("domain") or pkg.__name__.split(".")[-1],
            hall_backend=b.get("backend", ""), hall_backend_sources=" ".join(backend_sources),
            hall_twin_class=b.get("twin", ""), hall_hardware_class=b.get("hardware", ""),
            hall_gap_scope=interface_scope(b, public_rows) if b.get("backend") in ("none_found","vendor_software_only") else "",
            previous_local_driver=" ".join(k for k, methods in drivers.get(key, ())),
            previous_local_environment=envs.get(key, ""), batch_profile=p.get("id", ""),
            batch_family=p.get("family", ""), batch_operation=p.get("operation", ""),
            batch_api_status=p.get("api_status", ""), batch_api_kind=p.get("api_kind", "unverified" if p else ""),
            batch_api_scope=p.get("api_scope", ""), batch_api_url=p.get("api_url", ""),
            batch_vendor_driver_url=p.get("vendor_driver_url", ""),
            batch_vendor_driver_scope=p.get("vendor_driver_scope", ""), batch_local_adapter=p.get("local_adapter", ""),
            family_api_lead=p.get("family_api_url", ""), api_lead_url=p.get("api_lead_url", ""),
            source_url=p.get("source_url") or source))
    return rows


def coverage(args):
    raw = args.inventory.read_bytes()
    rows = coverage_rows(json.loads(raw))
    writer = csv.DictWriter(sys.stdout, fieldnames=rows[0].keys(), delimiter="\t", lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    print(f'{len(rows)} union entries; hall SHA256 {hashlib.sha256(raw).hexdigest()}', file=sys.stderr)
    return 0


def add_cli(commands):
    root = commands.add_parser("profiles", help="catalog and benchmark the synthetic instrument expansion")
    sub = root.add_subparsers(dest="profile_command", required=True)
    sub.add_parser("list", help="list all profiles with evidence as JSON lines").set_defaults(func=catalog)
    p = sub.add_parser("demo", help="replay a single synthetic record")
    p.add_argument("model_id")
    p.add_argument("--scenario")
    p.add_argument("--index", type=int, default=0)
    p.add_argument("--salt", default=DEFAULT_SALT)
    p.set_defaults(func=demo)
    p = sub.add_parser("bench", help="exercise every model and scenario")
    p.add_argument("--n", type=int, default=32)
    p.add_argument("--salt", default=DEFAULT_SALT)
    p.add_argument("--traces", type=Path, help="optional complete observation corpus as JSONL.GZ")
    p.add_argument("--scorecard", type=Path, help="optional per-model and scenario results as JSON")
    p.set_defaults(func=benchmark)
    p = sub.add_parser("coverage", help="join the hall and the expansion by model; print TSV")
    p.add_argument("inventory", type=Path, help="hall inventory JSON, pinned source " + HALL_URL)
    p.set_defaults(func=coverage)
