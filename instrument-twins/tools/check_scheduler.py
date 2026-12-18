"""Replay metadata checks with the real software adapter and an in-memory service."""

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
from drivers.readbacks.cellario import MODELS
from fleet.backends import BackendRegistry
from tests.scheduler_fixtures import PATHS, fixture

TABLE = ROOT / "fleet/results/scheduler_checks.tsv"
# Expected comparison and request count. Stop at the first conflicting record.
CASES = {
    "original": ("match", 5), "swapped": ("hold", 1), "wrong_driver": ("hold", 2),
    "disabled": ("hold", 3), "simulated": ("hold", 3), "reassigned": ("hold", 4),
    "state_changed": ("hold", 5), "timeout": ("timeout", 3),
    "drift": ("hold", 3), "updated": ("match", 5), "rollback": ("hold", 3),
}


def replay(reg, key):
    route = reg.scheduler(key)
    row = dict(hall_id=key, primary_coverage=reg.describe(key)["coverage"], driver=route.driver_name,
               reference=route.reference)
    for fault, (wanted, calls) in CASES.items():
        client, args = fixture(route, fault)
        try:
            report = route.read_status(client, **args)
        except TransportTimeout:
            status = "timeout"
        except ProtocolError:
            status = "hold"
        else:
            expected = dict(hall_id=key, scope="scheduler_report", driver_name=route.driver_name,
                            driver_version=args["pins"].version, reported_state="Connected", hardware_verified=False)
            if report != expected:
                raise AssertionError((key, fault, "wrong result"))
            status = "match"
        replies = calls - int(fault == "timeout")
        if status != wanted or tuple(client.calls) != PATHS[:calls] or client.closed != list(range(replies)):
            raise AssertionError((key, fault, status, len(client.calls)))
        row[fault] = status
    return row


def build():
    reg = BackendRegistry()
    rows = [replay(reg, key) for key in sorted(MODELS)]
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(rows[0]), delimiter="\t", lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    stats = dict(evidence="synthetic_scheduler_metadata", entries=len(rows),
                 driver_names=len(set(r["driver"] for r in rows)),
                 primary_coverage=Counter(r["primary_coverage"] for r in rows),
                 scenarios=len(rows) * len(CASES), results=Counter(r[k] for r in rows for k in CASES),
                 network_requests=0, firmware_installs=0, hardware_runs=0)
    return out.getvalue().encode(), stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--id", choices=sorted(MODELS), metavar="HALL_ID")
    mode.add_argument("--write", action="store_true")
    opts = parser.parse_args()
    if opts.id:
        result = replay(BackendRegistry(), opts.id)
    else:
        data, result = build()
        if opts.write:
            TABLE.write_bytes(data)
        elif data != TABLE.read_bytes():
            raise SystemExit("stale scheduler matrix")
    print(json.dumps(result, indent=2))
