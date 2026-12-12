"""Reconcile local Hall, Claude and Codex by model and render a private offline review."""
import argparse
import csv
import hashlib
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from drivers.readbacks import binding_for, gen5_identity, plr_status, fleet_identity, module_identity, potentiostat_identity, reader_identity
from drivers.readbacks import highres_identity, inheco_status, ot2_modules, vantastar_status
from fleet.backends import BackendRegistry
from fleet.observations import template
from fleet.specs import SPEC_COMMIT
from tools.qualification_queue import bench_evidence_type
from tools import recovery_audit


def ensure(test, why):
    if not test:
        raise ValueError(why)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def table(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def maker(text):
    alias = {"agilent (biotek)": "agilent biotek",
             "proteinsimple (bio-techne)": "bio-techne (proteinsimple)"}
    return alias.get(text.casefold(), text.casefold())


def reconcile(items, column, entries, label):
    by_key = {r[column]: r for r in items}
    ensure(len(by_key) == len(items), f"duplicate identity in {label}")
    ensure(by_key.keys() == entries.keys(), f"{label} IDs differ: {by_key.keys() ^ entries.keys()}")
    for key, record in by_key.items():
        expected = entries[key]
        ensure(maker(record["manufacturer"]) == maker(expected["manufacturer"])
               and record["model"] == expected["model"], f"{label} identity mismatch: {key}")
    return by_key


# These observations apply to the specific reviewed source files. The receipt
# check below rejects use against a revised driver or twin.
REVIEW_HOLDS = {
    "keyence-bl-1300": "Synthetic only. The exact manual or an authorized recording must establish the command and four counter fields. A sibling model uses a different layout.",
    "ika-rv-10": "Confirm the digital V-C nameplate, firmware, reply ending and channel field. The sources disagree about the speed range. A matching session needs an independent tachometer.",
    "keyence-sr-1000": "Confirm the nameplate and firmware response on the selected variant. The series token alone cannot identify the exact unit.",
    "sartorius-entris-ii": "Confirm the host's after-stability setting, frame length and port configuration. The value does not contain an independent stability flag.",
}


def compare_review(checks, plans):
    labels = {"gap_recorded": "pending_evidence", "review_passes": "document_match_only"}
    expected = {k for k, row in plans.items() if row["driver_review"] or row["review_receipt_sha256"]}
    ensure(checks.keys() == expected, "different review IDs in Claude and the queue")
    for key, (verdict, digest) in checks.items():
        ensure(verdict in labels and labels[verdict] == plans[key]["driver_review"],
               f"review mismatch on {key}")
        ensure(digest == plans[key]["review_receipt_sha256"], f"stale receipt on {key}")
        ensure((key in REVIEW_HOLDS) == (verdict == "gap_recorded"), f"review note mismatch on {key}")


def receipt_checks(checkout, entries):
    # Trust neither a CLI status nor a hash in isolation. Bind the same driver and
    # twin in both checkouts and look for explicit nominal and failed records.
    saved = json.loads((checkout / "loopbacks/codex-dec12-driver-batch.json").read_text())
    checks = {}
    for item in saved["slices"]:
        key = item["hall_id"]
        ensure(key in entries and key not in checks, f"invalid receipt ID {key}")
        name = entries[key]["local_adapter"]
        ensure(item["adapter"] == name, f"unexpected adapter on {key}")
        path = checkout / "loopbacks/receipts" / (key + ".json")
        ensure(sha(path) == item["receipt"]["sha256"], f"changed receipt {key}")
        record = json.loads(path.read_text())
        ensure(record["hall_id"] == key and record["source"]["commit"] == saved["source"]["commit"],
               f"receipt does not match {key}")
        for folder in ("drivers", "twins"):
            rel = f"{folder}/{name}.py"
            actual = sha(ROOT / rel)
            ensure(actual == record["source"]["files_sha256"][rel]
                   and actual == item["files_sha256"][rel], f"changed code {rel}")
        ensure("returned" in record["good"]["outcome"] and "raised" in record["failed"]["outcome"],
               f"incomplete exchange pair {key}")
        checks[key] = (item["review_verdict"], item["receipt"]["sha256"])
    return checks


def verify_dossiers(claude, partners):
    folder = claude / "dossiers"
    index = json.loads((folder / "INDEX.json").read_bytes())
    seen = set()
    for row in index["dossiers"]:
        key = row["hall_id"]
        ensure(key in partners and key not in seen, f"unexpected dossier {key}")
        seen.add(key)
        rel = f"dossiers/{key}.json"
        ensure(partners[key]["unlock_dossier"].split(" ", 1)[0] == rel,
               f"ledger dossier mismatch on {key}")
        record = json.loads((claude / rel).read_bytes())
        for field in ("hall_id", "model", "manufacturer", "hall_access"):
            ensure(record[field] == row[field] == partners[key][field],
                   f"dossier {key} has conflicting {field}")
    expected = {k for k, row in partners.items() if row["unlock_dossier"].startswith("dossiers/")}
    ensure(seen == expected and len(seen) == index["count"], "different dossier coverage")
    return seen


def check_snapshot(claude):
    # Compare the actual files to Git. Do not import code from the sibling branch.
    def git(*args):
        return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=claude)
    # The separate recovery checkout adds evaluation code only. The file comparison
    # below must still match the exact pin, and the audit verifies all scorecards.
    allowed = {SPEC_COMMIT, recovery_audit.BASELINE, recovery_audit.REVISED, "a717c61aae3793f6509c7b7c9185ee87b118227d"}
    head = git("rev-parse", "HEAD").decode().strip()
    ensure(head in allowed,
           "the Claude snapshot changed, review its new revision before updating")
    ledger_pin = recovery_audit.REVISED if head == recovery_audit.REVISED else SPEC_COMMIT
    ensure(not git("diff", "--name-only", ledger_pin, "--", "LEDGER.tsv"), "ledger has changed")
    ensure(not git("diff", "--name-only", SPEC_COMMIT, "--", "dossiers",
                   "specs", "loopbacks"), "uncommitted evidence in the pinned checkout")
    return head


def readback_link(key, spec):
    """Match names only. Do not dynamically call methods or infer support for other operations."""
    if not spec:
        return ""
    if key == "agilent-biotek-epoch-2" and "Gen5Interface" in spec["api"]:
        if "get_reader_status" in spec["commands"]:
            return "GetReaderStatus (Gen5) / get_reader_status (spec)"
    if key in potentiostat_identity.MODELS and "pypalmsens" in spec["api"].lower():
        return "get_instrument_serial" if "get_instrument_serial" in spec["commands"] else ""
    if "PyLabRobot" not in spec["api"]:
        return ""
    methods = set()
    for module in (plr_status, inheco_status, fleet_identity, reader_identity, module_identity):
        query = module.MODELS.get(key)
        if query and not query.cls.startswith("controllably.") and query.method != "hid.Device.serial":
            methods.add(query.method)
    if key in gen5_identity._READER_TYPES:
        methods.add("request_serial_number")
    if key in highres_identity.MODELS:
        methods.add("request_version")
    if key in ot2_modules.MODELS:
        methods.add("list_connected_modules")
    if key == vantastar_status.HALL_ID:
        methods.add("request_status")
    return ", ".join(sorted(methods.intersection(spec["commands"])))


def audit(registry, hall, claude, queue):
    check_snapshot(claude)
    from tools.check_driver_sim import check as check_drivers
    from tests.test_device_bindings import paired_ids
    _, replay = check_drivers(registry)
    paired = paired_ids(registry)
    entries = registry.entries
    ensure(len(entries) == 669, "review the scope if the Hall changes")
    reconcile(json.loads(hall.read_text())["instruments"], "id", entries, "Hall")
    partners = reconcile(table(claude / "LEDGER.tsv"), "hall_id", entries, "Claude")
    notes = verify_dossiers(claude, partners)
    plans = reconcile(table(queue), "id", entries, "qualification queue")
    checks = receipt_checks(claude, entries)
    compare_review(checks, plans)
    draft_ids = {p.stem for p in (claude / "specs").glob("*.json") if p.name != "INDEX.json"}
    published_ids = set(registry.specs)
    ensure(published_ids <= draft_ids <= entries.keys(), "unexpected difference in Claude's spec IDs")
    rows = []
    for key, e in sorted(entries.items()):
        item, partner = registry.describe(key), partners[key]
        ensure(partner["hall_access"] == plans[key]["interface_status"] == e["interface_status"],
               f"different interface classification for {key}")
        ensure(partner["readiness"] == plans[key]["ledger_readiness"] and
               partner["unlock_dossier"] == plans[key]["research_note"] and
               partner["spec_twin"] == plans[key]["source_backed_spec"] and
               partner["physical"] == plans[key]["physical_evidence"] and
               bench_evidence_type(key, partner) == plans[key]["bench_evidence_type"],
               f"outdated evidence on {key}")
        if key in published_ids:
            ensure(sha(claude / "specs" / (key + ".json")) == registry.specs[key]["sha256"],
                   f"spec differs from pin on {key}")
        # Independently account for the overlap between local code and new checks.
        roles = [r["role"] for r in e["routes"] if r["origin"] in ("local_driver", "local_adapter")]
        extra = binding_for(key)
        if extra:
            roles.append(extra.kind)
        device = {"local_readback", "local_device_adapter", "sdk_readback", "serial_readback", "tcp_readback"}
        files = {"file_parser", "capture_parser", "results_reader", "export_identity", "captured_result"}
        ensure(set(roles) <= device | files, f"unknown adapter role for {key}")
        kind = "device_facing" if device.intersection(roles) else "data_only" if roles else "observation_only"
        ensure(item["coverage"] == kind, f"registry disagrees on {key}")
        ensure(plans[key]["backend_coverage"] == kind, f"stale qualification queue for {key}")
        ensure(plans[key]["standalone_interface_unresolved"] == str(e["exact_external_contract_unresolved"]),
               f"unresolved flag mismatch on {key}")
        ensure(plans[key]["source_backed_spec"] == ("yes" if key in published_ids else ""),
               f"pinned spec mismatch on {key}")
        if e["interface_status"] == "no_native_interface":
            ensure(not roles and template(e)["source"] == "external_observer", f"passive item {key}")
        if roles:
            ensure(callable(registry.adapter(key)), f"unresolved adapter {key}")
        if kind == "observation_only":
            try:
                registry.adapter(key)
            except LookupError:
                pass
            else:
                raise ValueError(f"unsubstantiated device binding {key}")
        scopes = [item["local_scope"]] if e["local_adapter"] else []
        methods = [e["local_adapter"]] if e["local_adapter"] else []
        if extra:
            scopes.append(extra.scope)
            methods.append(extra.describe()["name"])
        inventory = item["inventory_readback"]
        if inventory and inventory != item["additional_readback"]:
            scopes.append("Optional inventory method. " + inventory["scope"])
            methods.append(inventory["name"])
        url = item["interface_source"]
        ensure(urlparse(url).scheme in ("https", "http"), f"invalid source link {key}")
        row = dict(id=key, maker=e["manufacturer"], model=e["model"], category=e["domain"],
                   kind=kind, status=e["interface_status"], unresolved=e["exact_external_contract_unresolved"],
                   scope=" ".join(scopes) if scopes else "Capture and check a host record. No model-specific adapter here.",
                   method=", ".join(methods), plan=e["plan"]["prerequisite"],
                   artifact=e["plan"]["reference_artifact"], url=url,
                   spec="pinned" if key in published_ids else "draft" if key in draft_ids else "none",
                   inventory_checks=replay.get(key), paired_check=key in paired,
                   shared_method=readback_link(key, registry.specs.get(key)) if extra else "",
                   ledger=partner["readiness"], note=key in notes, bench=plans[key]["bench_evidence_type"],
                   review=plans[key]["driver_review"], owner=plans[key]["owner"], action=plans[key]["next_action"],
                   hold=REVIEW_HOLDS.get(key, ""),
                   source=extra.describe()["notes"] if extra else "")
        rows.append(row)
    return rows


def render(rows, out, pin=None, sweep=None):
    anchor = "/*RECORDS*/null"
    body = (ROOT / "tools/backend_review.html").read_text(encoding="utf-8")
    if pin:
        # A revision label applies only to the same adapter and registry files.
        sha1 = subprocess.check_output(["git", "rev-parse", "--verify", pin + "^{commit}"],
                                       text=True, cwd=ROOT).strip()
        subprocess.run(["git", "diff", "--exit-code", "--quiet", sha1, "--",
                        "drivers", "fleet", "twins", "specs", "tools/qualification_queue.py"],
                       cwd=ROOT, check=True)
        body = body.replace("<!--PIN-->", "Integration " + sha1 + ". ")
    ensure(body.count(anchor) == 1, "expected one data anchor")
    data = json.dumps(rows, separators=(",", ":"), ensure_ascii=True, allow_nan=False).replace("<", r"\u003c")
    sweep_json = json.dumps(sweep, separators=(",", ":"), ensure_ascii=True, allow_nan=False).replace("<", r"\u003c")
    body = body.replace("/*SWEEP*/null", sweep_json)
    out.write_text(body.replace("<!--SPECPIN-->", SPEC_COMMIT).replace(anchor, data), encoding="utf-8")


if __name__ == "__main__":
    cmd = argparse.ArgumentParser(description=__doc__)
    for flag in ("hall", "claude", "queue", "out"):
        cmd.add_argument("--" + flag, type=Path, required=True)
    cmd.add_argument("--sdk", type=Path, help="trusted clean local PyLabRobot source at the pin")
    cmd.add_argument("--integration", help="commit to compare against the local backend files")
    cmd.add_argument("--recovery", action="store_true", help="verify the pinned offline scorecards and add the retrospective review")
    a = cmd.parse_args()
    registry = BackendRegistry(include_specs=True)
    rows = audit(registry, a.hall, a.claude, a.queue)
    print(len(rows), "matched IDs", Counter(x["kind"] for x in rows),
          Counter(x["spec"] for x in rows), sum(bool(x["review"]) for x in rows), "receipt hashes verified")
    if a.sdk:
        from tools.inspect_hall_sdk import index
        sdk = index(registry.entries, a.sdk.resolve())
        for row in rows:
            row["sdk"] = sdk.get(row["id"])
    sweep = None
    if a.recovery:
        head = check_snapshot(a.claude)
        pin = head if head == recovery_audit.REVISED else recovery_audit.BASELINE
        sweep = recovery_audit.audit(a.claude, SPEC_COMMIT, pin)
        ensure(set(sweep["by_id"]) == set(registry.specs), "baseline and spec models differ")
        print("Recovery audit", sweep["groups"])
    render(rows, a.out, a.integration, sweep)
