"""Replay the portable checks without access to Git, a device, a network or an SDK."""
import argparse
import json
from pathlib import Path
import platform
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from fleet.backends import BackendRegistry
from tools.check_world_records import build as replay_records, OUT as RECORDS
from tools.check_driver_sim import check as check_drivers, inventory_report, REPORT

RESULTS = ROOT / "fleet/results"
COVERAGE = REPORT
# The reference was recorded on an Apple silicon Mac. Another C math library can round the last
# digit of exp() differently, which changes the fingerprint of the raw log but no outcome.
SAME_MATH = (platform.system(), platform.machine()) == ("Darwin", "arm64")


def compare_replay(expected, observed, same_math=True):
    for name, card in (("baseline", expected), ("replay", observed)):
        if (card["label"] != "SYNTHETIC" or card["hardware_runs"] != 0
                or card["instruments"] != len(card["by_instrument"])
                or card["passed"] != card["episodes"] or card["false_accepts"]
                or card["unnecessary_holds"] or card["counterfactual_pass"] != card["instruments"]):
            raise ValueError(f"invalid {name} scorecard")
    keys = (set(expected) | set(observed)) - {"python_version"}
    if not same_math:
        keys.discard("episodes_jsonl_sha256")
    changed = sorted(k for k in keys if k not in expected or k not in observed or expected[k] != observed[k])
    if changed:
        raise ValueError(f"reference replay drift in {changed}")


def check(write_table=False):
    registry = BackendRegistry()
    stats, checks = check_drivers(registry)
    table = inventory_report(registry, checks)
    if not write_table and COVERAGE.read_bytes() != table:
        raise ValueError("adapter_coverage.tsv differs from the registry")
    records, record_counts = replay_records()
    if records != RECORDS.read_bytes():
        raise ValueError("world_records.tsv differs from the import replay")
    expected = json.loads((RESULTS / "scorecard.json").read_bytes())
    if set(expected["by_instrument"]) != set(registry.entries):
        raise ValueError("mismatched simulator inventory")
    with TemporaryDirectory() as folder:
        out = Path(folder) / "reference"
        subprocess.run([sys.executable, "-B", "-I", str(ROOT / "run.py"), "fleet", "bench",
                        "--n", str(expected["seeds_per_scenario"]), "--salt", expected["seed_salt"],
                        "--out", str(out)], cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
        compare_replay(expected, json.loads((out / "scorecard.json").read_bytes()), SAME_MATH)
        if (out / "instrument_results.tsv").read_bytes() != (RESULTS / "instrument_results.tsv").read_bytes():
            raise ValueError("instrument-level results differ from replay")
    if not SAME_MATH:
        print("Every outcome matches. The raw log fingerprint is only compared on an Apple silicon Mac.",
              file=sys.stderr)
    if write_table:
        COVERAGE.write_bytes(table)
    return dict(stats, synthetic_reference_trials=expected["episodes"],
                shared_import_checks=record_counts["importer_checks"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write-table", action="store_true", help="Refresh adapter_coverage.tsv after replay")
    print(json.dumps(check(parser.parse_args().write_table), indent=2))
