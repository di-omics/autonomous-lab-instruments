"""List hall entries without a documented callable interface, as TSV on stdout.

Usage: python3 -I tools/driver_queue.py /path/to/data/inventory.json

Keep the hall's original backend classification even when this checkout has
code for an operation. A local driver or an unlock plan is not bench evidence.
"""

import argparse
import csv
import inspect
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from run import load, slice_keys
from tools.summary import notes_hall_ids


GAPS = ("none_found", "vendor_software_only")
FIELDS = ("hall_id", "manufacturer", "model", "category", "hall_backend",
          "interface_scope", "local_drivers", "local_operations", "unlock_plan")


def local_driver_work():
    """Map only driver files tied to exact hall IDs by an environment or slice note."""
    work = defaultdict(list)
    for key in slice_keys("drivers"):
        if (ROOT / "envs" / (key + ".py")).is_file():
            hall_ids = load("envs", key, "ENV").hall_ids
        else:
            hall_ids = notes_hall_ids(key)
        if hall_ids:
            backend = load("drivers", key, "Backend")
            operations = [name for name, _ in inspect.getmembers(backend, inspect.isfunction)
                          if not name.startswith("_")]
            for hall_id in hall_ids:
                work[hall_id].append((key, operations))
    return work


def interface_scope(instrument, rows):
    """Honor the hall's row-level labels for passive and portless equipment."""
    scope = "investigate"
    if instrument["backend"] == "none_found":
        for row_id in instrument["rows"]:
            backend = rows[row_id]["backend"]
            interface = backend.get("interface") or ""
            if re.match(r"^none \((passive|unpowered|no electronics)", interface, re.I):
                return "passive"
            if backend["level"] == "none_found" and interface.startswith("none (no computer interface: "):
                scope = "no_computer_interface"
    return scope


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("inventory", type=Path, help="the hall's data/inventory.json")
    args = parser.parse_args()
    with args.inventory.open(encoding="utf-8") as source:
        hall = json.load(source)
    rows = {row["id"]: row for row in hall["rows"]}
    work = local_driver_work()
    with (ROOT / "drivers/unlock.json").open(encoding="utf-8") as source:
        plans = {entry["hall_id"] for entry in json.load(source)}
    writer = csv.writer(sys.stdout, delimiter="\t", lineterminator="\n")
    writer.writerow(FIELDS)
    counts = Counter()
    for entry in sorted(hall["instruments"], key=lambda item: item["id"]):
        backend = entry["backend"]
        if backend not in GAPS:
            continue
        hall_id = entry["id"]
        scope = interface_scope(entry, rows)
        drivers = work.get(hall_id, [])
        operations = sorted({op for _, methods in drivers for op in methods})
        writer.writerow((hall_id, entry["manufacturer"], entry["model"], entry["category"], backend,
                         scope, ",".join(key for key, _ in drivers), ",".join(operations),
                         "yes" if hall_id in plans else "no"))
        counts[backend] += 1
        counts[scope] += 1
        counts["local_driver"] += bool(drivers)
    print(", ".join(f"{name}={counts[name]}" for name in
                    (*GAPS, "investigate", "passive", "no_computer_interface", "local_driver")),
          file=sys.stderr)


if __name__ == "__main__":
    main()
