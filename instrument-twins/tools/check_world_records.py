"""Replay synthetic reports and stops through the shared importer for every ID.

Run from instrument-twins with python3 -B -I tools/check_world_records.py.
No device-specific driver or transport is invoked.
"""
import argparse
from collections import Counter
import csv
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import io
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bench_worlds import TWINS, play
from fleet.backends import BackendRegistry
from fleet.observations import CAPTURE_FIELDS, template


OUT = ROOT / "bench_worlds/results/world_records.tsv"
FORMATS = (".json", ".csv", ".tsv")
FAULTS = ("other_id", "other_unit", "other_run", "other_plan", "late", "wrong_units",
          "false_reading", "duplicate_field")
START = datetime(2026, 1, 1, tzinfo=timezone.utc)


def _payload(record, fmt, duplicate=False):
    if fmt == ".json":
        raw = json.dumps(record, sort_keys=True, allow_nan=False, separators=(",", ":"))
        return (raw[:-1] + ',"status":"observed"}' if duplicate else raw).encode()
    out = io.StringIO(newline="")
    writer = csv.writer(out, delimiter={".csv": ",", ".tsv": "\t"}[fmt], lineterminator="\n")
    keys = list(reversed(CAPTURE_FIELDS)) + (["status"] if duplicate else [])
    writer.writerow(["field_" + name for name in keys])
    writer.writerow([record[name] for name in keys])
    return out.getvalue().encode()


def _sample(registry, key, case):
    """Bind separate synthetic runs before using a single final decision from each."""
    plan = template(registry.entry(key))
    plan.update(source="synthetic", configuration="class-v1/" + TWINS[key],
                unit_id="fixture-" + sha256(key.encode()).hexdigest()[:12],
                run_id="sim-" + case, step_id="final-decision", operation="synthetic_report",
                columns={k: "field_" + k for k in CAPTURE_FIELDS}, start=START.isoformat(),
                end=(START + timedelta(days=1)).isoformat())
    world = play(key, 0, case)
    stop = case == "instrument_fault"
    expected = "justified_hold" if stop else "pass"
    last = world.log[-1]
    if (world.task["instrument"] != key or world.outcome != {"kind": expected, "correct": True}
            or last["action"] != ("hold" if stop else "report") or not last["reply"]["ok"]
            or ((last["value"] is None) != stop)):
        raise ValueError(f"unexpected simulator decision on {key} {case}")
    plan.update(unit=world.task["unit"], value_type="text" if world.task["tolerance"] is None else "number")
    raw = json.dumps(plan, sort_keys=True).encode()
    backend = registry.observation(key, raw, pin=sha256(raw).hexdigest())
    record = dict(backend.capture_template(), observed_at=(START + timedelta(seconds=last["time_s"])).isoformat(),
                  status="failed" if stop else "observed", value=last["value"],
                  error="synthetic hold" if stop else "")
    return backend, record


def _exercise(backend, record, fmt, name, reason, trace):
    payload = _payload(record, fmt, duplicate=name == "duplicate_field")
    try:
        receipt = backend.read_payload(payload, suffix=fmt)
    except ValueError as error:
        if not reason or reason not in str(error):
            raise AssertionError(f"{fmt} {name} rejected unexpectedly") from error
        disposition = "rejected"
    else:
        if reason:
            raise AssertionError(f"accepted invalid {fmt} {name}")
        if (any(receipt[k] != v for k, v in record.items()) or receipt["hardware_verified"] is not False
                or receipt["raw_content_verified"] is not False or receipt["raw_digest_matched"] is not False
                or receipt["capture_sha256"] != sha256(payload).hexdigest()):
            raise AssertionError(f"incorrect receipt for {fmt} {name}")
        disposition = receipt["status"]
    trace.update(json.dumps([fmt, name, sha256(payload).hexdigest(), disposition]).encode())
    return disposition


def exercise(registry, key, other):
    if key == other or other not in registry.entries:
        raise ValueError("the negative control needs a different catalog entry")
    valid, good = _sample(registry, key, "nominal")
    stopped, hold = _sample(registry, key, "instrument_fault")
    counts, trace = Counter(), sha256()
    for fmt in FORMATS:
        controls = [
            (valid, dict(good, hall_id=other), "capture hall_id"),
            (valid, dict(good, unit_id="different-unit"), "capture unit_id"),
            (valid, dict(good, run_id=hold["run_id"]), "capture run_id"),
            (valid, dict(good, plan_sha256=stopped.sha256), "different plan"),
            (valid, dict(good, observed_at="2026-01-02T00:00:00.000001Z"), "outside the planned"),
            (valid, dict(good, unit="unrelated-units"), "capture unit "),
            (stopped, dict(hold, value=good["value"]), "failed capture cannot include"),
            (valid, good, "duplicate JSON field" if fmt == ".json" else "duplicate export headers"),
        ]
        if len(controls) != len(FAULTS):
            raise AssertionError("control set changed")
        for name, backend, record in (("report", valid, good), ("stop", stopped, hold)):
            counts[_exercise(backend, record, fmt, name, None, trace)] += 1
        for name, (backend, record, reason) in zip(FAULTS, controls):
            counts[_exercise(backend, record, fmt, name, reason, trace)] += 1
    return counts, trace.hexdigest()


def build():
    registry = BackendRegistry()
    keys = sorted(TWINS)
    hall = json.loads((ROOT.parent / "data/inventory.json").read_bytes())["instruments"]
    if keys != sorted(registry.entries) or keys != sorted(row["id"] for row in hall) or len(keys) < 2:
        raise ValueError("catalog, registry and worlds must match exactly")
    out = io.StringIO()
    writer = csv.writer(out, delimiter="\t", lineterminator="\n")
    writer.writerow(["hall_id", "class", "reports", "holds", "rejected", "hardware_runs", "trace_sha256"])
    totals = Counter()
    for index, key in enumerate(keys):
        counts, digest = exercise(registry, key, keys[(index + 1) % len(keys)])
        if counts != {"observed": 3, "failed": 3, "rejected": 24}:
            raise AssertionError(f"missing or unexpected decision for {key}")
        totals.update(counts)
        writer.writerow([key, TWINS[key], counts["observed"], counts["failed"], counts["rejected"], 0, digest])
    return out.getvalue().encode(), dict(label="SYNTHETIC", entries=len(keys), hardware_runs=0,
                                        reports=totals["observed"], holds=totals["failed"],
                                        rejected=totals["rejected"], importer_checks=sum(totals.values()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Refresh the public receipt after a full replay")
    args = parser.parse_args()
    data, counts = build()
    if args.write:
        OUT.write_bytes(data)
    elif data != OUT.read_bytes():
        raise SystemExit("world_records.tsv does not match the replay")
    print(json.dumps(counts, indent=2))


if __name__ == "__main__":
    main()
