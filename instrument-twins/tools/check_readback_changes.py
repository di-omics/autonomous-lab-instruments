"""Replay simulated version changes through registered readbacks and isolated twins.

These are not device sessions. Only the fixture table can nominate transitions.
No hardware, file from an instrument or installed SDK is needed.
"""

import argparse
import asyncio
from collections import Counter
import csv
import io
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core import ProtocolError, TransportTimeout
from fleet.backends import BackendRegistry
from fleet.session import NEXT
from fleet.version_pin import VersionPin
from tests.revision_examples import cases, fixture
from tests import legacy_readbacks as legacy
from tests.test_device_bindings import invoke

RECEIPT = ROOT / "fleet/results/readback_changes.tsv"


async def probe(registry, pin, observed, *, fault=False):
    """Keep rejection at the adapter boundary distinct from a version mismatch."""
    key = pin.hall_id
    if key in legacy.KEYS:
        pending = legacy.read(registry, key, fault=fault, version=observed)
    else:
        route = registry.readback(key)
        handle, args = fixture(key, observed=observed, pinned=pin.expected, fault=fault)
        pending = invoke(route, key, handle, args)
    try:
        report = await pending
    except TransportTimeout:
        return "timeout"
    except (ProtocolError, ValueError):
        return "reader_rejected"
    if type(report) is not dict or report.get("hardware_verified", False) is not False:
        raise AssertionError("invalid synthetic readback")
    return pin.compare(report)


async def replay(registry, key):
    """One allowed direction only. Keep each profile separate from actual firmware."""
    case = cases()[key]
    old = VersionPin(key, case.field, case.original)
    new = VersionPin(key, case.field, case.candidate)
    session = registry.session(key)
    start = session.active
    target = NEXT[start]
    results = []

    async def test(label, pin, observed, fault=False):
        verdict = await probe(registry, pin, observed, fault=fault)
        results.append((label, verdict))
        return verdict

    if await test("original", old, case.original) != "match":
        raise AssertionError((key, "original read failed"))
    if session.refresh()["reason"] != "confirmed":
        raise AssertionError((key, "initial profile unavailable"))
    if await test("bad_original", old, case.original, True) != "reader_rejected":
        raise AssertionError((key, "bad original read not rejected"))

    # A change interrupts the offline session. Only predeclared fixture pairs are eligible.
    drift = await test("changed", old, case.candidate)
    session.hold_for_readback_change()
    if not session.held or session.active != start:
        raise AssertionError((key, "drift did not pause the session"))
    rejected = {"reader_rejected", "version_changed"}
    if drift not in rejected:
        raise AssertionError((key, "unexpected change verdict", drift))
    if case.listed:
        if await test("candidate", new, case.candidate) != "match":
            raise AssertionError((key, "candidate unavailable"))
        if await test("bad_candidate", new, case.candidate, True) != "reader_rejected":
            raise AssertionError((key, "bad candidate not rejected"))
        if await test("rollback", new, case.original) not in rejected:
            raise AssertionError((key, "rollback accepted"))
        if await test("fresh_candidate", new, case.candidate) != "match":
            raise AssertionError((key, "candidate confirmation failed"))
        update = session.refresh(target)
        if update["reason"] != "updated" or update["regression_passes"] != 3 or session.held:
            raise AssertionError((key, "class regression failed"))
        outcome = "virtual_profile_updated"
    else:
        if await test("unsupported", new, case.candidate) != "reader_rejected":
            raise AssertionError((key, "unsupported version accepted by the reader"))
        if not session.held or session.active != start:
            raise AssertionError((key, "unsupported version changed the profile"))
        outcome = "held"

    return dict(hall_id=key, version_scope=case.scope, field=case.field, change_observed=drift,
                virtual_outcome=outcome, synthetic_reads=len(results), checks=dict(results))


def render(rows):
    out = io.StringIO()
    fields = ("hall_id", "version_scope", "field", "change_observed", "virtual_outcome", "synthetic_reads")
    writer = csv.DictWriter(out, fieldnames=fields, extrasaction="ignore", delimiter="\t", lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


async def run(keys):
    reg = BackendRegistry()
    return [await replay(reg, key) for key in sorted(keys)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true", help="refresh the synthetic matrix")
    mode.add_argument("--id", choices=sorted(cases()), metavar="HALL_ID", help="inspect one case")
    opts = parser.parse_args()
    if opts.id:
        print(json.dumps(asyncio.run(run([opts.id]))[0], indent=2))
        return
    rows = asyncio.run(run(cases()))
    data = render(rows).encode()
    if opts.write:
        RECEIPT.write_bytes(data)
    elif RECEIPT.read_bytes() != data:
        raise SystemExit("stale synthetic version matrix")
    print(json.dumps(dict(evidence="synthetic", entries=len(rows), hardware_runs=0, firmware_installs=0,
                          reads=sum(r["synthetic_reads"] for r in rows),
                          scope=Counter(r["version_scope"] for r in rows),
                          changed=Counter(r["change_observed"] for r in rows),
                          outcome=Counter(r["virtual_outcome"] for r in rows)), indent=2))


if __name__ == "__main__":
    main()
