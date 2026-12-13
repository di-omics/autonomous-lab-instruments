"""Build the offline interface register from the pinned public inventory and repo evidence."""

import argparse
import csv
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

from expansion.bench import HALL_PIN, HALL_URL, coverage_rows, registry
from fleet.interfaces.roadmap import ARCH, DOMAIN, FAMILIES, make_plan
from fleet.interfaces.updates import CHECKED

HALL_DIGEST = "6d56fe134d3a08fa469e04d036859761956ee598da040a30290eb977d6990c14"
CALLABLE = {"open_driver", "vendor_remote_api", "vendor_sdk"}
LOCAL_SCOPES = {
    "agilent_minihub": "Read the G5584A MiniHub carousel angle through a host-provided ActiveX bridge. Tested on a synthetic method twin.",
    "bmg_clariostar": "Reader communications and scoped read, status or plate-handling methods.",
    "cognex_dmcc": "Barcode reader identification, status and read operations.",
    "huber_petite_fleur": "Read the Pilot ONE internal fluid temperature. Tested on a synthetic wire twin.",
    "ika_microstar_75_control": "Read current RPM over IKA virtual COM. Exact-model reply capture is pending.",
    "ika_rct_digital": "Hotplate and stirrer interface with query and control methods.",
    "ika_rv10_digital": "Read actual RPM on the RV 10 digital V-C over RS 232. Exact-unit reply capture is pending.",
    "julabo_magio_ms_1000f": "Read MAGIO actual temperature and configured units via RS232. Tested on a synthetic wire twin.",
    "keyence_bl_1300": "Read four barcode history counters over RS-232C. Tested on a synthetic wire twin.",
    "keyence_sr_1000": "Read-only firmware identification in basic ASCII communication mode. Tested on a synthetic wire twin.",
    "kx2_barcode_version": "Read the optional KX2 onboard barcode reader's firmware. Tested on a synthetic wire twin.",
    "liconic_stx": "STX-family storage interface. Check the exact platform, access mode and supported operations.",
    "mettler_mtsics": "MT-SICS balance interface. Supported commands depend on the unit and firmware.",
    "metrohm_899": "Read-only instrument status and message identifier.",
    "opentrons_temp_gen2": "Read current and target temperatures from an Opentrons Temperature Module GEN2 over USB serial.",
    "sartorius_entris_ii": "Read one weight in grams over SBI. Tested against a documented reply and a synthetic wire twin.",
    "vacuubrand_cvc3000": "Controller interface for vacuum hardware. Qualify supported operations on the installed unit.",
    "yolink_ys8003": "Read the last room temperature and humidity report through YoSmart Cloud. Checks identity and age.",
}
LOCAL_READBACKS = {
    "agilent_minihub", "huber_petite_fleur", "ika_microstar_75_control", "ika_rv10_digital",
    "julabo_magio_ms_1000f", "keyence_bl_1300", "keyence_sr_1000", "kx2_barcode_version",
    "metrohm_899", "opentrons_temp_gen2", "sartorius_entris_ii", "yolink_ys8003",
}
EXPANSION_ADAPTERS = {
    "expansion.biophysics.insight.read_run_response": ("results_reader", "Retrieve an existing Biacore results response through the licensed service."),
    "expansion.cytometry.read_event_csv": ("file_parser", "Read a previously exported NovoExpress-style event table."),
    "expansion.imaging.luxendo.decode_capabilities": ("capture_parser", "Decode a previously captured capability announcement."),
    "expansion.chemistry.oceandirect.read_pixel_spectrum": ("local_device_adapter", "Acquire a spectrum from an already opened, serial-checked SDK device."),
    "expansion.circulators.driver.Backend.temperature": ("local_readback", "Read the current bath temperature through the CORIO CD controller."),
    "expansion.gap_readback.heracell.Backend.temperatures": ("local_readback", "Read three temperatures on the documented 2015 inverted-XOR variant."),
}
SCOPES = {
    "device_route_listed": "A source names a programmatic device route for at least one operation.",
    "licensed_integration": "An exact-model commercial scheduler integration is documented. Standalone API availability is separate.",
    "device_readback": "The established scope is a device or monitoring readback.",
    "monitoring_api": "A monitoring service exposes state or stored runs. Local device control is unresolved.",
    "host_exchange": "The laboratory host interface exchanges work orders and results. Device control requires a separate contract.",
    "results_api": "Programmatic access to stored results is documented. Device acquisition needs a separate contract.",
    "result_file_only": "An offline parser is identified for native or exported data. Device control is unresolved.",
    "contract_unpublished": "A vendor or integrator lists a programmatic interface. Its callable contract needs confirmation.",
    "model_match_required": "A related or family interface was identified. Compatibility with the exact configuration needs confirmation.",
    "vendor_software_only": "Device software, a GUI, or a vendor-managed integration is known. An external API has not been established.",
    "interface_unverified": "An external device API has not been established in the indexed sources.",
    "no_native_interface": "The equipment is passive or documented without a host-computer interface. Use a host or external observer.",
}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def route(role, name, url, scope, origin, *, access="", license="", **detail):
    return dict(role=role, name=name, url=url or "", scope=scope, origin=origin,
                access=access or "Source citation available; local access and installation unverified.",
                license=license or "Not stated in indexed source.", **detail)


def transport_names(raw):
    tags = [label for label, pattern in (
        ("USB", r"\busb\b"), ("HID", r"\bhid\b"), ("serial", r"serial|rs[- ]?(232|422|485)"),
        ("Ethernet", r"ethernet"), ("TCP", r"\btcp\b"), ("HTTP", r"\bhttps?\b|\brest\b"),
        ("SOAP", r"\bsoap\b"), ("COM / ActiveX", r"activex|\bcom (server|interface|object|library)"),
        ("SiLA", r"\bsila"), ("OPC", r"\bopc"), ("CAN", r"\bcan[- ]?bus"),
        ("SDK", r"\bsdk\b"), ("file exchange", r"\bfile(s)?\b"), ("MQTT", r"\bmqtt\b"),
        ("gRPC", r"\bgrpc\b"), ("Modbus", r"modbus"), ("Bluetooth", r"bluetooth"))
        if re.search(pattern, raw or "", re.I)]
    return ", ".join(tags)


def hall_routes(rows, plr_revision):
    out = []
    for row in rows:
        backend = row["backend"]
        drivers = backend.get("drivers", [])
        context = dict(source_row=row["id"], row_level=backend["level"],
                       transport=transport_names(backend.get("interface")),
                       row_audit=row.get("verified", "unknown"))
        for index, driver in enumerate(drivers):
            out.append(route("hall_reference", driver["name"], driver.get("url"),
                             "Evidence listed for this source row. The row-level class can cover several references.",
                             "public_hall", license=driver.get("license"), hall_kind=driver.get("kind", ""),
                             source_index=index, **context))
        if not drivers:
            sources = row.get("sources", [])
            source = next((url for url in sources if "/search?" not in url), sources[0] if sources else HALL_URL)
            out.append(route("row_evidence", "Source row without a named driver", source,
                             "Discovery or interface evidence, with no named driver in this row.",
                             "public_hall", **context))
        plr = row["plr"]
        if plr["api"]:
            # These are source paths reported by the pinned hall. The exact
            # reviewed driver URL takes priority over a reconstructed permalink.
            path = plr["code_paths"][0]
            url = next((d["url"] for d in drivers if path in d.get("url", "")), None)
            if not url:
                url = "https://github.com/PyLabRobot/pylabrobot/blob/" + plr_revision + "/" + path
            out.append(route("plr_api", plr["api"], url, "PyLabRobot surface indexed by the hall.",
                             "public_hall", license="MIT (PyLabRobot)", api_version=plr["api_version"],
                             code_paths=plr["code_paths"], plr_status=plr["status"], **context))
    return out


def local_evidence(key):
    path = ROOT / "evidence" / (key + ".json")
    return next((v["source"]["url"] for v in read_json(path) if v.get("source", {}).get("url")), "")


def expansion_routes(p):
    if not p:
        return []
    routes = []
    if p["api_status"] == "documented":
        role = "results_api" if p["api_kind"] == "data_export" else "device_api"
        if p["id"] in ("gator-bio-gator-pivot", "nanotemper-technologies-prometheus-panta"):
            role = "api_announcement"
        if p["family"] == "plate_absorbance_qc" and "VWorks" in p["api_scope"]:
            role = "scheduler_driver"
        routes.append(route(role, p["api_scope"], p["api_url"], p["api_scope"], "expansion_profile"))
    if p.get("vendor_driver_url"):
        routes.append(route("vendor_stack_driver", "Instrument support inside vendor software", p["vendor_driver_url"],
                            p["vendor_driver_scope"], "expansion_profile", access="Vendor software required."))
    for field in ("family_api_url", "api_lead_url"):
        if p.get(field):
            routes.append(route("family_lead", "External API lead", p[field], p.get("api_lead") or p["api_scope"], "expansion_profile"))
    adapter = p.get("local_adapter")
    if adapter:
        role, scope = EXPANSION_ADAPTERS[adapter]
        routes.append(route(role, adapter, p.get("api_url") or p["source_url"], scope, "local_adapter",
                            access="Local code in this checkout. Runtime prerequisites depend on the adapter."))
    return routes


def classify(row, refs, closer, roles):
    key = row["id"]
    if row["hall_gap_scope"] in ("passive", "no_computer_interface") or key == "opentrons-magnetic-block-gen1":
        return "no_native_interface"
    if key == "element-biosciences-aviti":
        return "monitoring_api"
    if key == "beckman-coulter-au480":
        return "host_exchange"
    if key in ("metrohm-899-coulometer", "thermo-fisher-scientific-heracell-vios-160i-250i",
               "mettler-toledo-sevenexcellence-s470", "yolink-ys8003-uc"):
        return "device_readback"
    if key == "thermo-fisher-scientific-applied-biosystems-quantstudio-7-pro":
        return "result_file_only"
    if "device_api" in roles:
        return "device_route_listed"
    if "results_api" in roles and row["hall_backend"] not in CALLABLE:
        return "results_api"
    match_uncertain = closer.get("code_targets_this_model") in ("sibling_only", "unclear")
    if row["hall_backend"] in CALLABLE and not match_uncertain:
        identified = [r for r in refs if r["backend"]["level"] in CALLABLE]
        if any(r["backend"]["commands"] for r in identified):
            return "device_route_listed"
    if "scheduler_driver" in roles:
        return "licensed_integration"
    if match_uncertain:
        return "model_match_required"
    if "api_announcement" in roles or row["hall_backend"] in CALLABLE:
        return "contract_unpublished"
    if "file_parser" in roles:
        return "result_file_only"
    if "family_lead" in roles:
        return "model_match_required"
    if "vendor_stack_driver" in roles or "vendor_software" in roles or "manual_export" in roles or row["hall_backend"] == "vendor_software_only":
        return "vendor_software_only"
    return "interface_unverified"


def choose_family(row, inst, p):
    if p:
        return FAMILIES[p["family"]]
    typ = (inst.get("device_type") or "").lower()
    if "barcode" in typ:
        return "barcode"
    if "balance" in typ or "weigh" in typ:
        return "weigh"
    if "temperature" in typ or "incubator" in typ:
        return "thermal"
    if row["domain"] in ("genomics", "cell_culture_seeding"):
        return "result"
    return ARCH.get((inst.get("physical") or {}).get("archetype"), DOMAIN.get(row["domain"], "generic"))


def assess(row, refs, dossier, routes):
    roles = {r["role"] for r in routes}
    exact = (dossier or {}).get("exact_model", {}).get("code_targets_this_model") or "not_separately_reviewed"
    status = classify(row, refs, {"code_targets_this_model": exact}, roles)
    gaps = []
    if status == "no_native_interface":
        gaps.append("Device-native commands are inapplicable or a computing interface is absent.")
    elif status == "result_file_only":
        gaps.append("Device control and live acquisition require separate documentation.")
    elif status in ("results_api", "monitoring_api", "host_exchange"):
        gaps.append("Direct acquisition/control API remains unresolved.")
    elif status == "contract_unpublished":
        gaps.append("Exact callable contract and software access need verification.")
    elif status == "model_match_required":
        gaps.append("Exact-model compatibility and installed protocol revision are unresolved.")
    elif status in ("vendor_software_only", "interface_unverified"):
        gaps.append("No external callable device contract established for this configuration.")
    elif status == "licensed_integration":
        gaps.append("Confirm installed middleware and licenses. Standalone public API scope remains separate.")
    elif status == "device_readback":
        gaps.append("Readback scope is limited. Additional commands require separate documentation.")
    else:
        gaps.append("Check operation-by-operation support against installed modules and firmware.")
    if exact in ("family_generic", "sibling_only", "unclear"):
        gaps.append("The hall dossier rates its reviewed implementation " + exact + ". Verify any alternative route separately.")
    missing_rows = [r["id"] for r in refs if r["backend"]["level"] in ("none_found", "vendor_software_only")]
    if missing_rows:
        gaps.append("Hall rows with unresolved external interfaces: " + ", ".join(missing_rows))
    return status, exact, gaps


def make_catalog(hall):
    instruments = {i["id"]: i for i in hall["instruments"]}
    source_rows = {r["id"]: r for r in hall["rows"]}
    dossiers = {d["inst"]: d for d in hall["real"]["dossiers"]}
    supplemental = defaultdict(list)
    for key, data in CHECKED:
        supplemental[key].append(dict(data, origin="supplemental_review"))
    unlocks = {r["hall_id"] for r in read_json(ROOT / "drivers/unlock.json")}
    profiles = registry()
    result = {}
    for row in coverage_rows(hall):
        key = row["id"]
        inst = instruments.get(key, {})
        p = profiles[row["batch_profile"]][0] if row["batch_profile"] else {}
        refs = [source_rows[rid] for rid in inst.get("rows", [])]
        dossier = dossiers.get(key, {})
        routes = hall_routes(refs, hall["meta"]["plr_commit"])
        reviewed = dossier.get("backend", {})
        if reviewed.get("url"):
            routes.append(route("dossier_review", "Closer review of a candidate implementation", reviewed["url"],
                                "Reviewed driver model match: " + dossier["exact_model"]["code_targets_this_model"],
                                "hall_dossier", revision=reviewed.get("commit") or ""))
        for legacy in row["previous_local_driver"].split():
            role = "local_readback" if legacy in LOCAL_READBACKS else "local_device_adapter"
            routes.append(route(role,
                                "drivers/" + legacy + ".py", local_evidence(legacy), LOCAL_SCOPES[legacy],
                                "local_driver", access="Source in this checkout. Unit compatibility must be checked."))
        routes.extend(expansion_routes(p))
        routes.extend(supplemental.get(key, []))
        if not routes:
            routes.append(route("product_reference", "Model and measurement documentation", row["source_url"],
                                p["api_scope"], "expansion_profile"))
        status, exact, gaps = assess(row, refs, dossier, routes)
        open_rows = [r["id"] for r in refs if r["backend"]["level"] == "open_driver"]
        entry = dict(id=key, manufacturer=row["manufacturer"], model=row["model"], domain=row["domain"],
                     inventory=row["inventory"], device_type=inst.get("device_type") or p.get("device_type") or p.get("family", ""),
                     interface_status=status, scope=SCOPES[status],
                     exact_external_contract_unresolved=status not in ("device_route_listed", "device_readback", "no_native_interface"),
                     hall_backend=row["hall_backend"], hall_open_driver_rows=open_rows, dossier_model_match=exact,
                     local_adapter=row["batch_local_adapter"] or row["previous_local_driver"],
                     source_url=row["source_url"], source_rows=[r["id"] for r in refs],
                     source_records={r["id"]: {"interface_level": r["backend"]["level"], "audit": r["verified"],
                                               "sources": r["sources"]} for r in refs},
                     reference_family=choose_family(row, inst, p), routes=routes, gaps=gaps)
        if key in unlocks:
            entry["earlier_plan"] = "drivers/unlock.json#" + key
        entry["plan"] = make_plan(entry)
        result[key] = entry
    if set(supplemental) - set(result):
        raise ValueError("Supplemental reference has an unknown ID")
    # Multiple operations can cite one driver, and each mention keeps its license
    # and position. Check full identity, not just equal totals.
    expected = Counter((r["inst"], r["id"], index, d["name"], d.get("url") or "", d.get("license"))
                       for r in hall["rows"] for index, d in enumerate(r["backend"]["drivers"]))
    emitted = Counter((key, r["source_row"], r["source_index"], r["name"], r["url"], r["license"])
                      for key, entry in result.items() for r in entry["routes"] if r["role"] == "hall_reference")
    if expected != emitted:
        raise ValueError("Indexed driver occurrences differ from the pinned source")
    if Counter(r["id"] for r in hall["rows"]) != Counter(rid for e in result.values() for rid in e["source_rows"]):
        raise ValueError("Source row missing or duplicated")
    if len(result) != 775 or len(instruments) != 553:
        raise ValueError("Combined instrument count differs from the pinned registry")
    counts = Counter(e["interface_status"] for e in result.values())
    return dict(schema_version=1, public_hall_commit=HALL_PIN, public_hall_url=HALL_URL,
                public_hall_sha256=HALL_DIGEST, instrument_count=len(result),
                indexed_hall_rows=len(source_rows), hall_driver_occurrences=sum(len(r["backend"]["drivers"]) for r in source_rows.values()),
                interface_status_counts=dict(sorted(counts.items())), instruments=result)


def write_tsv(path, fields, rows):
    with path.open("w", encoding="utf-8", newline="") as dest:
        writer = csv.DictWriter(dest, fields, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def write_files(catalog, dest):
    dest.mkdir(parents=True, exist_ok=True)
    # One JSON record per instrument makes model-level diffs readable.
    with (dest / "catalog.json").open("w", encoding="utf-8") as out:
        head = {k:v for k,v in catalog.items() if k != "instruments"}
        out.write(json.dumps(head, ensure_ascii=True, indent=2)[:-2] + ',\n  "instruments": {\n')
        records = list(catalog["instruments"].items())
        for i, (key, entry) in enumerate(records):
            line = json.dumps(key) + ": " + json.dumps(entry, ensure_ascii=True, separators=(",", ":"))
            out.write("    " + line + ("," if i < len(records)-1 else "") + "\n")
        out.write("  }\n}\n")
    reg = []
    plans = []
    for k, entry in catalog["instruments"].items():
        identity = {f: entry[f] for f in ("id", "manufacturer", "model", "domain", "interface_status", "hall_backend")}
        for r in entry["routes"]:
            fields = ("name", "url", "role", "origin", "source_row", "source_index", "row_level", "row_audit", "hall_kind", "api_version", "plr_status", "transport", "license", "access", "scope")
            reg.append(dict(identity, **{f:r.get(f, "") for f in fields}))
        plans.append(dict(identity, scope=entry["scope"], gaps=" | ".join(entry["gaps"]), **entry["plan"],
                          standalone_device_api_unresolved=entry["exact_external_contract_unresolved"],
                          hall_open_driver_rows=" | ".join(entry["hall_open_driver_rows"]),
                          local_adapter=entry["local_adapter"], previous_unlock_plan=entry.get("earlier_plan", ""),
                          source_url=entry["source_url"]))
    write_tsv(dest / "driver_register.tsv", reg[0].keys(), reg)
    write_tsv(dest / "driver_roadmap.tsv", plans[0].keys(), plans)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("hall", type=Path, help=HALL_URL)
    parser.add_argument("--out", type=Path, default=HERE)
    args = parser.parse_args()
    blob = args.hall.read_bytes()
    if hashlib.sha256(blob).hexdigest() != HALL_DIGEST:
        parser.error("input differs from the pinned public inventory")
    catalog = make_catalog(json.loads(blob))
    write_files(catalog, args.out)
    print(json.dumps({k:v for k,v in catalog.items() if k != "instruments"}, indent=2))


if __name__ == "__main__":
    main()
