"""Replay scheduler metadata checks with the registered adapter and in-memory services."""

import argparse
from collections import Counter
import csv
import io
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core import ProtocolError, TransportTimeout
from drivers.readbacks import cellario, momentum
from fleet.backends import BackendRegistry
from tests import scheduler_fixtures, momentum_fixtures

TABLE = ROOT / "fleet/results/scheduler_checks.tsv"
MOMENTUM_TABLE = ROOT / "fleet/results/momentum_checks.tsv"
# Expected comparison and request count. Stop at the first conflicting record.
CASES = {
    "original": ("match", 5), "swapped": ("hold", 1), "wrong_driver": ("hold", 2),
    "disabled": ("hold", 3), "simulated": ("hold", 3), "reassigned": ("hold", 4),
    "state_changed": ("hold", 5), "timeout": ("timeout", 3),
    "drift": ("hold", 3), "updated": ("match", 5), "rollback": ("hold", 3),
}
MOMENTUM_CASES = {
    "original": ("match", 6), "suite_change": ("hold", 1), "global_sim": ("hold", 2),
    "unit_sim": ("hold", 3), "missing": ("hold", 3), "different_model": ("hold", 3),
    "duplicate": ("hold", 3), "reassigned": ("hold", 4), "changed_software": ("hold", 4),
    "swapped": ("hold", 4), "status_change": ("hold", 5), "suite_end": ("hold", 6),
    "timeout": ("timeout", 4), "drift": ("hold", 3), "updated": ("match", 6),
    "rollback": ("hold", 3),
}
PLATFORMS = {
    "cellario": (cellario.MODELS, scheduler_fixtures, CASES, TABLE),
    "momentum": (momentum.MODELS, momentum_fixtures, MOMENTUM_CASES, MOMENTUM_TABLE),
}


def replay(reg, key, platform="cellario"):
    _, fixtures, cases, _ = PLATFORMS[platform]
    route = reg.scheduler(key, platform=platform)
    name = route.driver_name if platform == "cellario" else route.documented_name
    row = dict(hall_id=key, primary_coverage=reg.describe(key)["coverage"], driver=name,
               reference=route.reference)
    for fault, (wanted, calls) in cases.items():
        client, args = fixtures.fixture(route, fault)
        try:
            report = route.read_status(client, **args)
        except TransportTimeout:
            status = "timeout"
        except ProtocolError:
            status = "hold"
        else:
            expected = dict(hall_id=key, scope="scheduler_report", hardware_verified=False)
            if platform == "cellario":
                expected.update(driver_name=name, driver_version=args["pins"].version, reported_state="Connected")
            else:
                expected.update(suite="7.3.0", reported_state="Idle", model_match=True, serial_match=True,
                                firmware_match=True, software_match=True)
            if report != expected:
                raise AssertionError((key, fault, "wrong result"))
            status = "match"
        replies = calls - int(fault == "timeout")
        if status != wanted or tuple(client.calls) != fixtures.PATHS[:calls] or client.closed != list(range(replies)):
            raise AssertionError((key, fault, status, len(client.calls)))
        row[fault] = status
    return row


def build(platform="cellario"):
    models, _, cases, _ = PLATFORMS[platform]
    reg = BackendRegistry()
    rows = [replay(reg, key, platform) for key in sorted(models)]
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(rows[0]), delimiter="\t", lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    stats = dict(evidence="synthetic_scheduler_metadata", entries=len(rows),
                 primary_coverage=Counter(r["primary_coverage"] for r in rows),
                 scenarios=len(rows) * len(cases), results=Counter(r[k] for r in rows for k in cases),
                 network_requests=0, firmware_installs=0, hardware_runs=0)
    if platform == "cellario":
        stats["driver_names"] = len(set(r["driver"] for r in rows))
    else:
        stats["documentation_topics"] = len(set(r["reference"] for r in rows))
    return out.getvalue().encode(), stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--platform", choices=sorted(PLATFORMS), default="cellario")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--id", metavar="HALL_ID")
    mode.add_argument("--write", action="store_true")
    opts = parser.parse_args()
    models, _, _, table = PLATFORMS[opts.platform]
    if opts.id is not None:
        if opts.id not in models:
            parser.error("no mapping for this scheduler and Hall ID")
        result = replay(BackendRegistry(), opts.id, opts.platform)
    else:
        data, result = build(opts.platform)
        if opts.write:
            table.write_bytes(data)
        elif data != table.read_bytes():
            raise SystemExit("stale scheduler matrix")
    print(json.dumps(result, indent=2))
