"""Verify every virtual session, both reply layouts and fail-closed version selection."""

import argparse
from collections import Counter
import csv
import io
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bench_worlds import CASES, TWINS, scripted
from fleet.backends import BackendRegistry
from fleet.session import NEXT, HOST, Profile

RECEIPT = ROOT / "fleet/results/session_checks.tsv"


def require(condition, key, case):
    if not condition:
        raise AssertionError((key, case))


def check(registry, key):
    session = registry.session(key)
    start = session.active
    patch = NEXT[start]

    def verify(reply, reason, active):
        result = session.observe(reply)
        require(result["reason"] == reason and session.active == active and
                session.held is result["held"] and result["held"] == (reason not in ("confirmed", "updated")), key, reason)
        if session.held:
            try:
                session.do("status")
            except RuntimeError:
                return
            raise AssertionError("session ran while held")

    verify(session.sample(), "confirmed", start)
    verify(session.sample(patch), "updated", patch)
    require(session.events[-1]["regression_passes"] == 3, key, "regression")
    verify(session.sample(start), "unknown_profile", patch)
    verify(session.sample(Profile(patch.firmware, "unknown")), "unknown_profile", patch)
    verify(session.sample(Profile("unknown", patch.api)), "unknown_profile", patch)
    verify(dict(session.sample(), hall_id="another"), "identity_mismatch", patch)
    verify(dict(session.sample(), payload={}), "invalid_reply", patch)
    stale = session.sample()
    session.sample()
    verify(stale, "identity_mismatch", patch)
    session.sample()
    verify(None, "timeout", patch)
    verify(session.sample(), "confirmed", patch)
    passed = holds = 0
    for profile in (start, patch):
        for case in CASES:
            twin = registry.session(key, case=case)
            require(not twin.refresh(profile)["held"] and twin.active == profile, key, case)
            scripted(twin)
            hold = case == "instrument_fault"
            require(twin.outcome == {"kind": "justified_hold" if hold else "pass",
                                     "correct": True}, key, case)
            holds += int(hold)
            passed += int(not hold)
    return dict(hall_id=key, twin_class=session.kind, simulated_version_scope=(
        "host_only" if start == HOST else "virtual_firmware_and_api"),
        version_checks=len(session.events), expected_reports=passed, justified_holds=holds)


def build(registry):
    if set(registry.entries) != set(TWINS):
        raise ValueError("catalog and class twin IDs differ")
    rows = [check(registry, key) for key in sorted(registry.entries)]
    out = io.StringIO()
    writer = csv.DictWriter(out, delimiter="\t", fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue(), dict(evidence="synthetic", hardware_runs=0, firmware_installs=0,
        sessions=len(rows), classes=len({r["twin_class"] for r in rows}),
        scopes=dict(Counter(r["simulated_version_scope"] for r in rows)),
        **{field: sum(row[field] for row in rows)
           for field in ("version_checks", "expected_reports", "justified_holds")})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--write", action="store_true")
    group.add_argument("--id", help="trace a single hall ID")
    args = parser.parse_args()
    registry = BackendRegistry()
    if args.id:
        summary = check(registry, args.id)
        print(json.dumps(summary, indent=2))
    else:
        data, summary = build(registry)
        if args.write:
            RECEIPT.write_bytes(data.encode())
        elif RECEIPT.read_bytes() != data.encode():
            sys.exit("Session receipt differs from replay")
        print(json.dumps(summary, indent=2))
