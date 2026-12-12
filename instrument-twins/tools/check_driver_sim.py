"""Run the offline registry simulations and compare or export the per-entry coverage table."""

import argparse
import csv
import io
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from drivers.readbacks import DEVICE_KINDS, supported_ids
from fleet.backends import BackendRegistry
from fleet.test_backends import BackendTests
from tests.test_device_bindings import DeviceBindings, paired_ids
from tools.verify_inventory import run, RECEIPT
from tests.test_catalog_routes import synthetic_ids as probe_catalog, FAMILIES, OCEAN
from tests.test_result_routes import synthetic_ids as probe_results, CSV_IDS


REPORT = ROOT / "fleet/results/adapter_coverage.tsv"


COUNTS = ("matched", "rejected", "error")


def inventory_report(registry, checks):
    if not checks.keys() <= registry.entries.keys():
        raise ValueError("adapter receipt contains unknown IDs")
    paired = paired_ids(registry)
    catalog_ids = {key for group in FAMILIES.values() for key in group}
    out = io.StringIO()
    writer = csv.writer(out, delimiter="\t", lineterminator="\n")
    writer.writerow(("hall_id", "manufacturer", "model", "coverage", "interface_status",
                     "observation_sim", "default_method", "adapter_scope", "readback_notes", "paired_sim",
                     "inventory_method", "inventory_scope", "inventory_notes", "batch_synthetic_matches",
                     "batch_expected_rejections", "batch_handled_errors",
                     "next_evidence", "interface_source", "offline_scope", "adapter_checks"))
    for key in sorted(registry.entries):
        item = registry.describe(key)
        extra = item["additional_readback"] or {}
        scope = " ".join(filter(None, (item["local_scope"], extra.get("scope"))))
        if bool(scope) != (item["coverage"] != "observation_only"):
            raise ValueError(f"coverage mismatch for {key}")
        inventory = item["inventory_readback"] or {}
        if key in checks and checks[key]["adapter"] != inventory.get("name"):
            raise ValueError(f"unexpected tested method for {key}")
        evidence = []
        n = 0
        if key in paired:
            evidence.append("readback")
            n += 2
        if key in checks:
            evidence.append("inventory")
            n += sum(checks[key][name] for name in COUNTS)
        if key in catalog_ids:
            evidence.append("serial_guard" if key in FAMILIES[OCEAN] else "catalog")
            n += 2
        if item["coverage"] == "data_only":
            evidence.append("data")
            n += 4 if key in CSV_IDS else 2
        if bool(n) != bool(scope):
            raise ValueError(f"missing tests or unexpected coverage for {key}")
        row = [key, item["manufacturer"], item["model"], item["coverage"], item["interface_status"],
               "match_and_wrong_id_pass", extra.get("name") or item["local_adapter"] or "",
               scope, extra.get("notes") or item.get("adapter_notes", ""),
               "reply_and_fault_pass" if key in paired else "outside_pair_suite",
               inventory.get("name", ""), inventory.get("scope", ""), inventory.get("notes", ""),
               *(checks.get(key, {}).get(name, "") for name in COUNTS),
               item["next_evidence"], item["interface_source"], "+".join(evidence) or "observation_only", n]
        for value in row:
            if isinstance(value, str) and (value.lstrip().startswith(("=", "+", "-", "@"))
                                          or any(c in value for c in "\t\n\r")):
                raise ValueError(f"unsafe TSV value on {key}")
        writer.writerow(row)
    return out.getvalue().encode("utf-8")


def check(registry):
    stats = registry.check()
    # Both tests check set completeness. A failure or skip prevents any export.
    suite = unittest.TestSuite([
        BackendTests("test_every_id_reads_a_bound_record_and_rejects_another_id"),
        DeviceBindings("test_every_supplemental_device_binding"),
    ])
    result = unittest.TextTestRunner().run(suite)
    if not result.wasSuccessful() or result.skipped or result.testsRun != 2:
        raise SystemExit("No report. Registry simulations incomplete.")
    tested = paired_ids(registry)
    inventory = run()
    if inventory != json.loads(RECEIPT.read_bytes()):
        raise ValueError("inventory adapter receipt differs from replay")
    sdk = set(inventory["by_id"])
    devices = {k for k in supported_ids() if registry.readback(k).kind in DEVICE_KINDS}
    if tested | sdk != devices or len(tested & sdk) != stats["alternate_inventory_routes"]:
        raise ValueError("missing or incorrectly assigned device controls")
    catalog = probe_catalog(registry)
    results = probe_results(registry)
    expected = {k for k in registry.entries if registry.describe(k)["coverage"] == "device_facing"}
    files = {k for k in registry.entries if registry.describe(k)["coverage"] == "data_only"}
    if devices & catalog or devices | catalog != expected or results != files:
        raise ValueError("missing, overlapping or incorrectly assigned adapter checks")
    if not CSV_IDS <= results:
        raise ValueError("unrecognized additional file readers")
    supplemental = len(tested) * 2 + inventory["checks"]
    data_checks = (len(results) + len(CSV_IDS)) * 2
    summary = dict(evidence="synthetic", hardware_runs=0, entries=stats["entries"],
                   coverage=stats["coverage"], observation_pairs=stats["entries"],
                   readback_pairs=len(tested), inventory_checks=inventory["checks"],
                   inventory_ids=len(sdk), overlapping_ids=len(tested & sdk),
                   supplemental_checks=supplemental, supplemental_ids=len(devices),
                   catalog_checks=len(catalog) * 2, catalog_ids=len(catalog),
                   device_checks=supplemental + len(catalog) * 2, device_ids=len(expected),
                   data_checks=data_checks, data_ids=len(results),
                   adapter_checks=supplemental + len(catalog) * 2 + data_checks,
                   adapter_ids=len(expected | results))
    return summary, inventory["by_id"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="create a new TSV instead of comparing the checked-in report")
    args = parser.parse_args()
    registry = BackendRegistry()
    summary, checks = check(registry)
    data = inventory_report(registry, checks)
    if args.out:
        with args.out.open("xb") as stream:
            stream.write(data)
    elif REPORT.read_bytes() != data:
        raise SystemExit("Coverage changed. Review a fresh --out table before replacing the checked-in report.")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
