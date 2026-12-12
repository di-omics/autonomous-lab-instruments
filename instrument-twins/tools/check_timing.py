"""Offline matched comparison of inspection schedules. No device or model calls."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.scenario import seed_for
from fleet.env import FleetEnv, REGISTRY, SCENARIOS, scripted_action
from fleet.run import environment_digest

RESULTS = ROOT / "fleet/results"
RECEIPT = RESULTS / "timing.json"
SALT = "openrsi-fleet-timing-v1"
POLICIES = ("recheck_once", "wait_once", "recheck_twice", "wait_twice")


def decision(key, history, policy, waits, inspections):
    """Use only visible history and action counts. Inspect again after a wait."""
    if policy not in POLICIES:
        raise ValueError("unknown policy")
    limit = 2 if policy.endswith("twice") else 1
    if policy.startswith("wait_"):
        if waits < limit:
            return "advance"
        return REGISTRY[key][2].decide(key, history) if inspections else "inspect"
    if inspections == waits:
        return "inspect"
    if limit == 1:
        return scripted_action(key, history, inspections)
    verdict = REGISTRY[key][2].decide(key, history)
    return "advance" if verdict == "hold" and waits < limit else verdict


def run_one(key, condition, seed, policy):
    # A delayed trial repeats the same transient fixture with one stalled clock
    # interval. The first wait yields the current tick again, never a new sample.
    delayed = condition == "delayed"
    env = FleetEnv(key)
    history = [env.reset(seed, "transient" if delayed else condition)]
    waits = inspections = 0
    while True:
        action = decision(key, history, policy, waits, inspections)
        actual = action
        if action == "advance":
            if delayed and waits == 0:
                actual = "observe"
            waits += 1
        inspections += int(action == "inspect")
        observation, _, done, info = env.step(actual)
        if done:
            break
        history.append(observation)
    if info.get("timed_out") or not info["current_inspection"]:
        raise ValueError(f"missing current inspection for {key} {condition} {policy}")
    return dict(trials=1, passed=int(info["evidence_success"]), waits=waits,
                inspections=inspections, false_accepts=int(info["false_accept"]),
                unnecessary_holds=int(info["unnecessary_hold"]))


def compare(salt, n, conditions, policies):
    counts = {p: {s: Counter() for s in conditions} for p in policies}
    anchor = hashlib.sha256()
    for key in REGISTRY:
        for case in conditions:
            for i in range(n):
                # Pair normal and stalled transient episodes using identical seeds.
                label = "transient" if case == "delayed" else case
                seed = seed_for(key, "fleet", label, i, salt)
                for p in policies:
                    result = run_one(key, case, seed, p)
                    counts[p][case].update(result)
                    anchor.update((json.dumps([key, case, i, seed, p, result], sort_keys=True) + "\n").encode())
    totals = {p: dict(sum_by_field(c.values())) for p, c in counts.items()}
    return dict(seed_salt=salt, seeds_per_condition=n, trials_per_script=n*len(conditions)*len(REGISTRY),
                outcomes_sha256=anchor.hexdigest(), totals=totals, by_condition=counts)


def sum_by_field(counters):
    result = Counter()
    for counter in counters:
        result.update(counter)
    return result


def evaluate():
    original = json.loads((RESULTS / "scorecard.json").read_bytes())
    digest = environment_digest()
    if (set(original["by_instrument"]) != set(REGISTRY) or original["environment_sources_sha256"] != digest
            or original["scenarios"] != list(SCENARIOS) or original["seed_salt"] == SALT):
        raise ValueError("inspect reference inventory, source or seeds before comparison")
    replay = compare(original["seed_salt"], original["seeds_per_scenario"], SCENARIOS, POLICIES[:2])
    base = replay["totals"]["recheck_once"]
    if (base["trials"] != original["episodes"] or
            any(base[k] != original[k] for k in ("passed", "false_accepts", "unnecessary_holds", "inspections"))):
        raise ValueError("reference decisions changed")
    challenge = compare(SALT, 16, SCENARIOS + ("delayed",), POLICIES)
    return dict(label="SYNTHETIC", hardware_runs=0, trained_agents=0, entries=len(REGISTRY),
                environment_sources_sha256=digest, evaluator_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                reference=replay, timing_challenge=challenge)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="write a new receipt for review")
    args = parser.parse_args()
    result = evaluate()
    if args.write:
        RECEIPT.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    elif json.loads(RECEIPT.read_bytes()) != result:
        raise SystemExit("timing results differ from the published receipt")
    for item in ("reference", "timing_challenge"):
        print(item, json.dumps(result[item]["totals"], sort_keys=True))
