"""Join existing OpenRSI evidence by exact catalog ID and assign the next action."""

import argparse
from collections import Counter
import csv
import hashlib
import io
import json
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from fleet.backends import BackendRegistry
from fleet.specs import manufacturer_key

ROUTES = {"device_route_listed", "device_readback"}
LIMITED = {"monitoring_api", "host_exchange", "results_api", "result_file_only"}
FIELDS = (
    "id", "manufacturer", "model", "owner", "next_action", "interface_status",
    "reference_result", "source_backed_spec", "codex_adapter", "claude_wire_slice",
    "claude_sim_receipt", "physical_evidence", "gap_in_tolerance", "reference_url",
    "backend_coverage", "observation_backend", "adapter_scope", "readback_kind",
    "readback_function", "readback_scope", "readback_notes", "interface_prerequisite",
    "standalone_interface_unresolved", "candidate_reference", "claude_loopback",
    "driver_review", "review_receipt_sha256",
    "ledger_readiness", "research_note", "bench_evidence_type",
)


def tsv_index(data, field):
    rows = csv.DictReader(io.StringIO(data.decode("utf-8")), delimiter="\t")
    result = {}
    for row in rows:
        key = row[field]
        if None in row or None in row.values():
            raise ValueError(f"incomplete or malformed record for {key!r}")
        if not key or key in result:
            raise ValueError(f"empty or duplicate instrument ID in {field}: {key!r}")
        result[key] = row
    return result


def assignment(entry, ledger, readback):
    status = entry["interface_status"]
    if status == "no_native_interface":
        return "Codex", "Define an external fixture check"
    if ledger["driver_on_simulator"] or ledger["wire_slice"]:
        return "Claude", "Reproduce and review the existing simulator or wire evidence"
    if readback:
        if readback["kind"] == "tcp_readback":
            return "Claude", "Confirm the installed server build, host identity and independent TCP capture"
        if readback["kind"] == "serial_readback":
            return "Claude", "Check framing and identity against an independent exact-unit serial capture"
        if readback["kind"] == "sdk_readback":
            return "Claude", "Verify the exact SDK method, supported variant and host identity check"
        return "Claude", "Confirm the export format and test with an independent host capture"
    if entry["local_adapter"]:
        return "Claude", "Check the local adapter's exact operation and replay a fixture"
    if status in LIMITED:
        return "Codex", "Verify the limits of the readback or export"
    if status in ROUTES:
        return "Codex", "Pick one documented operation and build a command fixture"
    return "Codex", "Confirm the exact-model interface with a source or host"


def attach_reviews(rows, batch, folder):
    """Apply only document reviews traceable to the current driver and twin."""
    indexed = {row["id"]: row for row in rows}
    seen = set()
    labels = {"gap_recorded": "pending_evidence", "review_passes": "document_match_only"}
    for item in batch["slices"]:
        key = item["hall_id"]
        if key in seen or key not in indexed:
            raise ValueError(f"duplicate or unknown review ID {key!r}")
        seen.add(key)
        row = indexed[key]
        adapter = row["codex_adapter"]
        if not adapter.isidentifier() or item["adapter"] != adapter:
            raise ValueError(f"review adapter mismatch for {key}")
        ref = item["receipt"]
        if ref["path"] != f"loopbacks/receipts/{key}.json":
            raise ValueError(f"wrong exchange receipt path for {key}")
        data = (folder / "receipts" / f"{key}.json").read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        if digest != ref["sha256"]:
            raise ValueError(f"receipt digest mismatch for {key}")
        receipt = json.loads(data)
        if (receipt["hall_id"] != key or receipt["schema"] != "exchange-receipt/1"
                or receipt["source"]["commit"] != batch["source"]["commit"]):
            raise ValueError(f"wrong exchange receipt for {key}")
        for name in (f"drivers/{adapter}.py", f"twins/{adapter}.py"):
            sha = hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
            if sha != receipt["source"]["files_sha256"][name] or sha != item["files_sha256"][name]:
                raise ValueError(f"outdated review for {name}")
        row["driver_review"] = labels[item["review_verdict"]]
        row["review_receipt_sha256"] = digest
        if row["driver_review"] == "pending_evidence":
            row["next_action"] = "Hold for exact-model evidence. Treat the loopback as synthetic only."
        else:
            row["next_action"] = "Document match only. Obtain an independent check on the exact unit."


def bench_evidence_type(key, review):
    """Keep a third-party result pair distinct from local runs and endpoint QC."""
    if not review["physical"]:
        return "none"
    if key in {"bmg-labtech-clariostar", "bmg-labtech-clariostar-plus"} and (
        "published record pair" in review["physical"] and "unit is not stated" in review["physical"]
    ):
        return "shared_public_record_model_unknown"
    if key == "opentrons-flex" and "9 distinct Flex runs" in review["physical"]:
        return "local_controller_log"
    return "needs_review"


def make_queue(catalog, ledger, reference):
    ids = set(catalog)
    if not ids or ids != set(ledger) or ids != set(reference):
        raise ValueError(
            "catalog, Claude ledger and reference results must have the same exact model IDs "
            f"(catalog {len(ids)}, ledger {len(ledger)}, reference {len(reference)}; "
            f"ledger only {len(set(ledger) - ids)}, missing from ledger {len(ids - set(ledger))}, "
            f"reference only {len(set(reference) - ids)}, missing from reference {len(ids - set(reference))})"
        )
    rows = []
    registry = BackendRegistry(catalog=catalog)
    for key, entry in catalog.items():
        if entry["id"] != key:
            raise ValueError(f"catalog ID does not match its record key: {key!r}")
        review = ledger[key]
        for label, row in (("ledger", review), ("reference", reference[key])):
            if (row["model"] != entry["model"]
                    or manufacturer_key(row["manufacturer"]) != manufacturer_key(entry["manufacturer"])):
                raise ValueError(f"{label} model or manufacturer mismatch for {key!r}")
        backend = registry.describe(key)
        readback = backend["additional_readback"] or {}
        owner, action = assignment(entry, review, readback)
        rows.append({
            "id": key,
            "manufacturer": entry["manufacturer"],
            "model": entry["model"],
            "owner": owner,
            "next_action": action,
            "interface_status": entry["interface_status"],
            "reference_result": reference[key]["status"],
            "source_backed_spec": review["spec_twin"],
            "codex_adapter": entry["local_adapter"],
            "claude_wire_slice": review["wire_slice"],
            "claude_sim_receipt": review["driver_on_simulator"],
            "physical_evidence": review["physical"],
            "bench_evidence_type": bench_evidence_type(key, review),
            "ledger_readiness": review.get("readiness", ""),
            "research_note": review.get("unlock_dossier", ""),
            "gap_in_tolerance": review["gap_in_tolerance"],
            "reference_url": entry["source_url"],
            "backend_coverage": backend["coverage"],
            "observation_backend": backend["observation_backend"],
            "adapter_scope": backend["local_scope"],
            "readback_kind": readback.get("kind", ""),
            "readback_function": readback.get("name", ""),
            "readback_scope": readback.get("scope", ""),
            "readback_notes": readback.get("notes", ""),
            "interface_prerequisite": backend["next_evidence"],
            "standalone_interface_unresolved": backend["device_interface_unresolved"],
            "candidate_reference": backend["proposed_reference_artifact"],
            "claude_loopback": review.get("codex_loopback", ""),
            "driver_review": "",
            "review_receipt_sha256": "",
        })
    return sorted(rows, key=lambda row: (row["owner"], row["next_action"], row["id"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--claude-ledger", required=True, type=Path)
    parser.add_argument("--loopback-review", type=Path, help="optional review batch beside receipts/")
    parser.add_argument("--catalog", type=Path, default=ROOT / "fleet/interfaces/catalog.json")
    parser.add_argument("--reference", type=Path, default=ROOT / "fleet/results/instrument_results.tsv")
    parser.add_argument("--out", required=True, type=Path, help="new TSV path for private review")
    args = parser.parse_args()
    try:
        snapshots = {key: path.read_bytes() for key, path in (
            ("catalog", args.catalog), ("claude_ledger", args.claude_ledger), ("reference", args.reference))}
        rows = make_queue(
            json.loads(snapshots["catalog"])["instruments"],
            tsv_index(snapshots["claude_ledger"], "hall_id"),
            tsv_index(snapshots["reference"], "id"),
        )
        if args.loopback_review:
            snapshots["loopback_review"] = args.loopback_review.read_bytes()
            attach_reviews(rows, json.loads(snapshots["loopback_review"]), args.loopback_review.parent)
            rows.sort(key=lambda row: (row["owner"], row["next_action"], row["id"]))
        with args.out.open("x", encoding="utf-8", newline="") as output:
            writer = csv.DictWriter(output, FIELDS, delimiter="\t")
            writer.writeheader()
            writer.writerows(rows)
    except (OSError, KeyError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps({
        "entries": len(rows),
        "backend_coverage": dict(Counter(row["backend_coverage"] for row in rows)),
        "driver_reviews": dict(Counter(row["driver_review"] for row in rows if row["driver_review"])),
        "proposed_owners": dict(Counter(row["owner"] for row in rows)),
        "next_actions": dict(Counter(row["next_action"] for row in rows)),
        "input_sha256": {key: hashlib.sha256(raw).hexdigest() for key, raw in snapshots.items()},
    }, indent=2))


if __name__ == "__main__":
    main()
