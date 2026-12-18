"""Rebuild the offline comparison index using in-memory test doubles only."""

import argparse
import asyncio
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import csv
from dataclasses import astuple
import io
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fleet.backends import BackendRegistry
from fleet.comparison import Field, TABLE
from tests import legacy_readbacks as legacy
from tests.revision_examples import cases
from tests.test_device_bindings import fixtures, invoke

# Select one diagnostic per entry. A matched flag is explicitly conditional on
# an independent reference. Never publish the values used by the comparison.
_FLAGS = ("station_1_configured", "device_busy", "busy", "connected", "controller_busy", "rackout_sensor",
          "simulation_mode", "remote", "running_pattern_observed", "controller_bit",
          "reported_online", "sdk_initialized", "arm_initialized", "sdk_lock_flag",
          "transfer_sensor_positive", "cycle_flag", "motor_on", "simulation")
_LABELS = ("model", "assigned_model_version", "reported_state", "block_id", "reported_status",
           "instrument_status", "activity", "status", "connection_state", "scanner_type",
           "run_state", "workstation_status", "state", "scanner_state", "alpha_max_travel")
_COUNTS = ("compatible_filter_count", "clock_divider", "cover_code", "connection_quality",
           "error_code", "channel_count", "reported_error_code", "cached_status", "configured_count")
_AMOUNTS = {"state_of_charge": "percent", "net_grams": "g", "speed_rpm": "rpm", "middle_c": "C",
            "gripper_position_raw": "raw", "signed_rpm": "rpm", "temperature_c": "C"}
_LEGACY = {
    "agilent_minihub": ("angle", "degrees", "number", ""),
    "cognex_dmcc": ("device_type", "category", "label", ""),
    "huber_petite_fleur": ("temperature_c", "C", "number", ""),
    "ika_microstar_75_control": ("rpm", "rpm", "number", ".rpm"),
    "ika_rct_digital": ("device_name", "category", "label", ""),
    "ika_rv10_digital": ("rpm", "rpm", "number", ".rpm"),
    "julabo_magio_ms_1000f": ("display_temperature", "F", "number", ".value"),
    "keyence_bl_1300": ("read_errors", "count", "integer", ".read_errors"),
    "liconic_stx": ("transfer_sensor", "category", "flag", ""),
    "metrohm_899": ("state", "category", "label", ".state"),
    "mettler_mtsics": ("serial_match", "category", "match", ""),
    "opentrons_temp_gen2": ("current_c", "C", "number", ".current_c"),
    "sartorius_entris_ii": ("grams", "g", "number", ".grams"),
    "yolink_ys8003": ("relative_humidity_pct", "percent", "number", ".relative_humidity_pct"),
    legacy.catalog.CORIO: ("temperature_c", "C", "number", ""),
    legacy.catalog.HERACELL: ("temperature_c", "C", "number", ""),
}


def choose(key, record, versions):
    def field(name, encoding, unit="category", source=None, scope="reported"):
        return Field(key, name, unit, encoding, source or name, scope)

    if key in versions:
        spec = versions[key]
        shape = {str: "revision", tuple: "revisions", int: "revision_integer"}[type(spec.original)]
        return field(spec.field, shape, scope=spec.scope)
    if "observation" in record:
        name = legacy.CATALOG[key]
        if name == "bmg_clariostar":
            return field("busy", "flag", source="observation.busy")
        op, unit, kind, attr = _LEGACY[name]
        return field(op, kind, unit, "observation" + attr, "reported")
    if "serial" in record:
        return field("serial_match", "match", source="serial", scope="host_reference")
    for name in sorted(record):
        if name.endswith("_match"):
            return field(name, "match", scope="host_reference")
    for name in _FLAGS:
        if name in record:
            return field(name, "flag")
    for name in _LABELS:
        if name in record:
            return field(name, "label")
    for name in _COUNTS:
        if name in record:
            return field(name, "integer", "native")
    for name, unit in _AMOUNTS.items():
        if name in record:
            return field(name, "number", unit)
    for name, kind, unit in [("error_codes", "codes", "native"), ("available_nm", "wavelengths", "nm"),
                             ("block_temperature_c", "six_numbers", "C")]:
        if name in record:
            return field(name, kind, unit)
    raise ValueError("no supported projection for " + key)


async def predictions():
    reg = BackendRegistry()
    versions = cases()
    records = {k: await legacy.read(reg, k, fault=False) for k in sorted(legacy.KEYS)}
    with ThreadPoolExecutor(max_workers=1) as pool:
        for key, handle, options in fixtures(pool, fault=False):
            if key in records:
                raise ValueError("ambiguous primary readback " + key)
            records[key] = await invoke(reg.readback(key), key, handle, options)
    if set(records) != {k for k in reg.entries if reg.describe(k)["coverage"] == "device_facing"}:
        raise ValueError("incomplete device coverage")
    rows = {}
    for key, record in sorted(records.items()):
        spec = choose(key, record, versions)
        # These are independent fixture references, never submitted hardware observations.
        serial = "SIM0123" if spec.projection == "observation" else "001234"
        try:
            value = spec.project(record, reference_serial=serial)
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"could not project {key} {spec.operation}") from exc
        rows[key] = spec, value
    return rows


def render(rows):
    out = io.StringIO()
    writer = csv.writer(out, delimiter="\t", lineterminator="\n")
    writer.writerow(Field.__annotations__)
    writer.writerows(astuple(spec) for spec, _ in rows.values())
    return out.getvalue().encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    rows = asyncio.run(predictions())
    raw = render(rows)
    if args.write:
        TABLE.write_bytes(raw)
    elif TABLE.read_bytes() != raw:
        raise SystemExit("comparison index differs from the in-memory readbacks")
    print(json.dumps(dict(synthetic=True, hardware_runs=0, entries=len(rows),
                          encodings=Counter(spec.encoding for spec, _ in rows.values())), indent=2))


if __name__ == "__main__":
    main()
