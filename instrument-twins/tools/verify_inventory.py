"""Exercise offline inventory adapters and check the committed synthetic receipt.

Usage from a clean source checkout:
    python3 -B -I tools/verify_inventory.py
Use --write only when deliberately refreshing the readback test receipt.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from drivers.readbacks import extra_identity, hettich_identity, fleet_identity, module_identity, potentiostat_identity, reader_identity, robot_identity
from fleet.backends import BackendRegistry
from tests import (test_hettich_identity, test_extra_identity, test_fleet_identity, test_module_identity, test_potentiostat_identity,
                   test_robot_identity, test_reader_identity)

BATCH = ((hettich_identity, test_hettich_identity),
         (extra_identity, test_extra_identity), (fleet_identity, test_fleet_identity), (module_identity, test_module_identity),
         (potentiostat_identity, test_potentiostat_identity), (robot_identity, test_robot_identity),
         (reader_identity, test_reader_identity))
RECEIPT = ROOT / "fleet/results/inventory_checks.json"


def checked_counts(items, expected):
    counts = {key: Counter() for key in expected}
    for key, event in items:
        if key not in counts or event not in ("matched", "rejected", "error"):
            raise ValueError(f"unexpected result for {key}: {event}")
        counts[key][event] += 1
    for key, row in counts.items():
        if row["matched"] != 1 or not row["rejected"] or not row["error"]:
            raise ValueError(f"missing control or duplicate positive for {key}")
    return counts


def run():
    registry = BackendRegistry()
    results = {}
    total = Counter()
    paths = [Path(__file__), ROOT / "drivers/readbacks/__init__.py", ROOT / "fleet/backends.py",
             ROOT / "drivers/readbacks/_identifiers.py", ROOT / "drivers/readbacks/plr_status.py",
             ROOT / "fleet/interfaces/catalog.json"]
    for module, suite in BATCH:
        # Exercise public bound callables, including the captured Hall ID, even
        # for test helpers that normally call the underlying function directly.
        async def via_registry(handle, *, hall_id, **kwargs):
            return await registry.readback(hall_id, inventory=True).operation(handle, **kwargs)

        paths.extend([Path(module.__file__), Path(suite.__file__)])
        with patch.object(suite, "read_identity", via_registry, create=True):
            rows = checked_counts(suite.iter_checks(), module.MODELS)
        for key, counts in rows.items():
            item = registry.describe(key)
            route = registry.readback(key, inventory=True)
            if (key in results or route.kind != "sdk_readback" or item["local_adapter"]
                    or route.source_function is not module.read_identity
                    or item["coverage"] != "device_facing"):
                raise ValueError(f"ambiguous or missing readback binding: {key}")
            results[key] = {"adapter": route.describe()["name"], **counts}
            total.update(counts)
    return {"schema": "inventory-adapter-checks/1", "label": "SYNTHETIC", "hardware_runs": 0,
            "evidence": "In-memory SDK doubles only. Rejection and error counts are expected negative controls.",
            "entries": len(results), "checks": sum(total.values()), "counts": total,
            "sha256": {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
            "by_id": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    data = run()
    expected = (json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    if args.write:
        RECEIPT.write_bytes(expected)
    elif RECEIPT.read_bytes() != expected:
        raise SystemExit("Replayed evidence differs from the committed inventory receipt.")
    print(json.dumps({k: data[k] for k in ("label", "entries", "checks", "counts", "hardware_runs")}))


if __name__ == "__main__":
    main()
