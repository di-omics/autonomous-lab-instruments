"""CLI for the complete, offline OpenRSI instrument fleet."""

import csv
import gzip
import hashlib
import json
import sys
import tempfile
from collections import Counter
from contextlib import ExitStack
from pathlib import Path

from core.scenario import seed_for
from expansion.bench import atomic_file
from .env import ACTIONS, REGISTRY, ROOT, SCENARIOS, FleetEnv, scripted_action

DEFAULT_SALT = "openrsi-fleet-round1"
FIELDS = ("id", "manufacturer", "model", "inventory", "domain", "model_family", "model_scope", "modeled_operation",
          "model_assumptions", "evidence_source", "interface_status", "seeded_episodes", "passed",
          "false_accepts", "unnecessary_holds", "status")


def packed(value):
    return (json.dumps(value, separators=(",", ":"), sort_keys=True, allow_nan=False) + "\n").encode()


def episode(key, case, index, salt):
    seed = seed_for(key, "fleet", case, index, salt)
    env = FleetEnv(key)
    obs = env.reset(seed, case)
    steps = [{"action": "reset", "observation": obs}]
    inspections = 0
    previous = "reset"
    while not env.done:
        action = "inspect" if previous == "advance" else scripted_action(key, env.history, inspections)
        inspections += int(action == "inspect")
        obs, reward, done, info = env.step(action)
        steps.append(dict(action=action, observation=obs, reward=reward))
        previous = action
    return dict(instrument_id=key, scenario=case, index=index, seed=seed, steps=steps, result=info)


def fixed_policy(key, case, seed, policy):
    """Two comparison policies get the same world and budget as the adaptive policy."""
    env = FleetEnv(key)
    env.reset(seed, case)
    if policy == "inspect_once":
        env.step("inspect")
        action = env.package.decide(key, env.history)
    elif policy == "always_accept_after_wait":
        env.step("advance")
        env.step("inspect")
        action = "accept"
    else:
        raise ValueError("unknown policy")
    _, _, _, result = env.step(action)
    return result["evidence_success"]


def counterfactual(key, seed):
    """Check the same latent trajectory with/without elapsed time and fresh evidence."""
    package = REGISTRY[key][2]
    for case in SCENARIOS:
        w = package.make_world(key, seed, case)
        observed = w.step("observe")
        history = [observed]
        if package.decide(key, history) != "hold":
            return False
        history.append(w.step("inspect"))
        if package.decide(key, history) != ("accept" if case == "nominal" else "hold"):
            return False
        for _ in range(2):
            history.append(w.step("advance"))
            if package.decide(key, history) != "hold":
                return False
            history.append(w.step("inspect"))
            if package.decide(key, history) != ("hold" if case == "persistent" else "accept"):
                return False
    return True


def interface_catalog():
    data = json.loads((ROOT / "fleet/interfaces/catalog.json").read_text())["instruments"]
    if set(data) != set(REGISTRY):
        raise ValueError("interface catalog and simulator IDs differ")
    return data


def report_row(key, route, counts):
    i, p, package = REGISTRY[key]
    return dict(id=key, manufacturer=i["manufacturer"], model=i["model"], inventory=i["inventory"], domain=i["domain"],
                model_family=package.__name__.split(".")[-1] + "/" + p["family"],
                model_scope=p.get("fidelity", "family_reference_acquisition" if package.__name__.endswith("additions")
                                  else "inert_mechanical_fixture"), modeled_operation=p["operation"],
                model_assumptions=p["assumption"], evidence_source=p["source_url"], interface_status=route["interface_status"],
                seeded_episodes=counts["episodes"], passed=counts["passed"], false_accepts=counts["false_accepts"],
                unnecessary_holds=counts["unnecessary_holds"], status="pass" if counts["passed"]==counts["episodes"]
                and counts["counterfactual_pass"] else "fail")


def simulate_all(args):
    if args.n < 1:
        raise SystemExit("--n must be positive")
    target = args.out
    if target.exists():
        raise SystemExit(f"choose a new output directory: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".fleet-run-", dir=target.parent) as staging:
        out = Path(staging) / "results"
        out.mkdir()
        status = write_benchmark(args, out)
        out.rename(target)
    return status


def environment_digest():
    """Hash the executable sources and model tables used by these worlds."""
    sources = {ROOT / name for name in (
        "fleet/env.py", "fleet/run.py", "drivers/metrohm_899.py", "twins/metrohm_899.py",
        "fleet/analytical/models.tsv", "fleet/mechanical/models.tsv", "expansion/core_lab/models.json",
    )}
    for directory in ("core", "expansion", "fleet/additions", "fleet/analytical", "fleet/mechanical"):
        sources.update(path for path in (ROOT / directory).rglob("*.py") if not path.name.startswith("test_"))
    digest = hashlib.sha256()
    for path in sorted(sources):
        digest.update(path.relative_to(ROOT).as_posix().encode() + b"\0" + path.read_bytes() + b"\0")
    return digest.hexdigest()


def write_benchmark(args, out):
    routes = interface_catalog()
    counts = Counter()
    checks = {}
    by_entity = []
    digest = hashlib.sha256()
    with ExitStack() as stack:
        gz = None
        if args.traces:
            raw = stack.enter_context(atomic_file(out / "episodes.jsonl.gz", "wb"))
            gz = stack.enter_context(gzip.GzipFile(filename="", mode="wb", mtime=0, fileobj=raw, compresslevel=4))
        for key in REGISTRY:
            stats = Counter()
            per_case = {}
            for case in SCENARIOS:
                case_counts = Counter()
                for idx in range(args.n):
                    rec = episode(key, case, idx, args.salt)
                    result = rec["result"]
                    case_counts.update(dict(episodes=1, passed=int(result["evidence_success"]),
                                            false_accepts=int(result.get("false_accept", False)),
                                            unnecessary_holds=int(result.get("unnecessary_hold", False)),
                                            inspections=sum(s["action"] == "inspect" for s in rec["steps"])))
                    for policy in ("inspect_once", "always_accept_after_wait"):
                        case_counts[policy + "_passed"] += int(fixed_policy(key, case, rec["seed"], policy))
                    content = packed(rec)
                    digest.update(content)
                    if gz is not None:
                        gz.write(content)
                stats.update(case_counts)
                per_case[case] = dict(case_counts)
            stats["counterfactual_pass"] = int(counterfactual(key, seed_for(key,"fleet","action-check",0,args.salt)))
            counts.update(stats)
            checks[key] = {"scenarios": per_case, "counterfactual_pass": bool(stats["counterfactual_pass"])}
            by_entity.append(report_row(key, routes[key], stats))
    with atomic_file(out / "instrument_results.tsv", "w") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(by_entity)
    summary = dict(label="SYNTHETIC", hardware_runs=0, seed_salt=args.salt, seeds_per_scenario=args.n,
                   environment_sources_sha256=environment_digest(),
                   input_inventory_sha256=hashlib.sha256((ROOT/"expansion/results/coverage.tsv").read_bytes()).hexdigest(),
                   interface_catalog_sha256=hashlib.sha256((ROOT/"fleet/interfaces/catalog.json").read_bytes()).hexdigest(),
                   episodes_jsonl_sha256=digest.hexdigest(), instruments=len(checks), **counts,
                   fixture_families=len({r["model_family"] for r in by_entity}),
                   scenarios=list(SCENARIOS), passed_instruments=sum(row["status"]=="pass" for row in by_entity),
                   python_version=sys.version.split()[0])
    with atomic_file(out / "scorecard.json", "w") as f:
        json.dump(dict(summary, by_instrument=checks), f, indent=2, sort_keys=True)
        f.write("\n")
    print(json.dumps(summary, indent=2))
    return int(summary["passed_instruments"] != len(REGISTRY))


def list_fleet(args):
    for key, (row,p,package) in REGISTRY.items():
        print("\t".join([key, row["manufacturer"],row["model"],p["family"],p["operation"]]))
    return 0


def demo(args):
    if args.id not in REGISTRY:
        raise SystemExit("unknown instrument ID; see run.py fleet list")
    if not args.actions:
        output = episode(args.id, args.scenario, args.index, args.salt)
    else:
        env = FleetEnv(args.id)
        steps = [{"action": "reset", "observation": env.reset(seed_for(args.id,"fleet",args.scenario,args.index,args.salt),
                                                              args.scenario)}]
        for action in args.actions:
            if env.done:
                raise SystemExit("action after terminal decision or timeout")
            obs,reward,done,info = env.step(action)
            steps.append(dict(action=action,observation=obs,reward=reward,done=done,info=info))
        output = dict(instrument_id=args.id, scenario=args.scenario, steps=steps)
    print(json.dumps(output, indent=2, allow_nan=False))
    return 0


def add_cli(commands):
    from .backends import add_cli as add_backend_cli

    fleet = commands.add_parser("fleet", help="interactive offline environments for the entire catalog")
    sub = fleet.add_subparsers(dest="fleet_command", required=True)
    add_backend_cli(sub)
    sub.add_parser("list", help="list every instrument ID and its modeled operation").set_defaults(func=list_fleet)
    p = sub.add_parser("demo", help="run the reference policy or a custom action sequence")
    p.add_argument("id")
    p.add_argument("--scenario", choices=SCENARIOS, default="nominal")
    p.add_argument("--index", type=int, default=0)
    p.add_argument("--salt", default=DEFAULT_SALT)
    p.add_argument("--actions", nargs="+", choices=ACTIONS)
    p.set_defaults(func=demo)
    p = sub.add_parser("bench", help="run all instruments; output directory must be new")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--n", type=int, default=16)
    p.add_argument("--salt", default=DEFAULT_SALT)
    p.add_argument("--traces", action="store_true")
    p.set_defaults(func=simulate_all)
