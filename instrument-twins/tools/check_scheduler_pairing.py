"""Check independent scheduler and device evidence together, using synthetic handles only."""

import argparse
import asyncio
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import csv
import io
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core import ProtocolError, TransportTimeout
from fleet.backends import BackendRegistry
from fleet.version_pin import VersionPin
from tests import legacy_readbacks as legacy
from tests.test_result_routes import synthetic_ids
from tests.revision_examples import cases
from tests.test_device_bindings import fixtures, invoke
from tools.check_readback_changes import probe
from tools.check_readback_recovery import observation
from tools.check_scheduler import PLATFORMS

TABLE = ROOT / "fleet/results/scheduler_pairing.tsv"
MATCH = "consistent_reports"


class Window:
    """One offline comparison. The device side cannot confirm a scheduler or vice versa."""

    def __init__(self, reg, key, platform):
        self.twin = reg.session(key)
        self.route = reg.scheduler(key, platform=platform)
        self.key = key
        self.coverage = reg.describe(key)["coverage"]
        self.factory = PLATFORMS[platform][1]
        _, params = self.factory.fixture(self.route, "original")
        self.pins = params["pins"]
        self.anchor = None
        self.calls = 0
        self._issued = None

    def scheduler(self, scenario):
        client, kwargs = self.factory.fixture(self.route, scenario)
        report = self.route.read_status(client, **kwargs)
        return kwargs["pins"], report

    def _trusted(self, snapshot):
        pins, report = snapshot
        if (type(pins) is not type(self.pins) or pins != self.pins or pins.hall_id != self.key
                or type(report) is not dict or report.get("scope") != "scheduler_report"
                or report.get("hall_id") != self.key or report.get("hardware_verified") is not False):
            return False
        if self.factory is PLATFORMS["cellario"][1]:
            return (report.get("driver_version") == pins.version and report.get("driver_name") == pins.driver_name
                    and report.get("reported_state") == "Connected")
        return (report.get("suite") == pins.suite and report.get("reported_state") == "Idle"
                and all(report.get(k) is True for k in
                        ("model_match", "serial_match", "firmware_match", "software_match")))

    def _close(self, reason):
        self._issued = None
        self.anchor = None
        self.twin.hold_for_readback_change()
        return reason

    def begin(self):
        if self._issued is not None:
            raise RuntimeError("previous comparison is open")
        self._issued = self.twin.sample()
        try:
            self.anchor = self.scheduler("original")
            if not self._trusted(self.anchor):
                self._close("binding_changed")
                return None
        except (ProtocolError, TransportTimeout):
            self._close("scheduler_rejected")
            return None
        return self._issued

    def finish(self, ticket, device, after):
        """No comparison may reuse an earlier window, even for an identical model."""
        if ticket is None or ticket is not self._issued:
            return self._close("old_window")
        if self.coverage != "device_facing":
            return self._close("file_only" if self.coverage == "data_only" else "no_device_reader")
        if device is None:
            return self._close("missing_device_reply")
        if device != "repeat_match":
            if device in ("device_rejected", "device_changed", "version_changed", "reader_rejected"):
                return self._close(device)
            return self._close("unexpected_result")
        try:
            current = self.scheduler(after)
        except (ProtocolError, TransportTimeout):
            return self._close("scheduler_rejected")
        if not self._trusted(current):
            return self._close("binding_changed")
        if current != self.anchor:
            return self._close("scheduler_changed")
        self._issued = None
        self.anchor = None
        if self.twin.observe(ticket)["reason"] != "confirmed" or self.twin.held:
            return self._close("twin_rejected")
        return MATCH


def _equal(a, b):
    first, previous = a
    second, current = b
    return (first == second and previous.keys() == current.keys()
            and all(current[k] >= previous[k] for k in current))


async def _read(reg, key, bundle, fault):
    if key in legacy.KEYS:
        return await legacy.read(reg, key, fault=fault)
    handle, options = bundle.pop(key)
    return await invoke(reg.readback(key), key, handle, options)


def _handles(pool, selected, fault):
    out = {}
    if selected - legacy.KEYS:
        for key, handle, options in fixtures(pool, fault=fault):
            if key in selected:
                if key in out:
                    raise AssertionError("duplicate fixture")
                out[key] = handle, options
    if set(out) != selected - legacy.KEYS:
        raise AssertionError("device fixture gap")
    return out


async def paired_read(reg, window, first, second, fault):
    """Two fresh handles per comparison. No retries against another catalog route."""
    key = window.key
    try:
        window.calls += 1
        a = observation(key, await _read(reg, key, first, False))
        window.calls += 1
        b = observation(key, await _read(reg, key, second, fault))
    except (ProtocolError, TransportTimeout, ValueError):
        return "device_rejected"
    return "repeat_match" if _equal(a, b) else "device_changed"


def record(window, row, name, expected, ticket, result, after="original"):
    reason = window.finish(ticket, result, after)
    if reason != expected or window.twin.held != (expected != MATCH):
        raise AssertionError((window.key, name, reason, expected))
    row[name] = reason


async def replay(reg, platform, targets, exports):
    windows = {key: Window(reg, key, platform) for key in sorted(targets)}
    rows = {}
    devices = set()
    versions = cases()
    earlier = {}
    for key, window in windows.items():
        rows[key] = row = dict(hall_id=key, platform=platform, coverage=window.coverage,
                               device_reads=0, file_pair="checked" if key in exports else "")
        if window.coverage == "device_facing":
            devices.add(key)
        else:
            if (window.coverage == "data_only") != (key in exports):
                raise AssertionError("missing independent file checks")
            reason = "file_only" if key in exports else "no_device_reader"
            # Even a completely valid scheduler and an independent file test cannot advance this twin.
            record(window, row, "initial", reason, window.begin(), None)

    if not devices:
        return list(rows.values())

    with ThreadPoolExecutor(max_workers=1) as pool:
        for name, fault, after, expected in (
                ("initial", False, "original", MATCH),
                ("bad_reply", True, "original", "device_rejected"),
                ("scheduler_drift", False, "drift", "scheduler_rejected"),
                ("rebound", False, "updated", "binding_changed"),
                ("restored", False, "original", MATCH)):
            first = _handles(pool, devices, False)
            second = _handles(pool, devices, fault)
            for key in sorted(devices):
                window, row = windows[key], rows[key]
                if name == "restored":
                    # A good device pair from an earlier attempt must not clear this hold.
                    record(window, row, "absent", "missing_device_reply", window.begin(), None)
                    window.begin()
                    old, value = earlier[key]
                    record(window, row, "stale", "old_window", old, value)
                    if key in versions:
                        version = versions[key]
                        pin = VersionPin(key, version.field, version.original)
                        ticket = window.begin()
                        window.calls += 1
                        outcome = await probe(reg, pin, version.candidate)
                        if outcome not in ("version_changed", "reader_rejected"):
                            raise AssertionError((key, "version change did not stop reader"))
                        record(window, row, "adapter_drift", outcome, ticket, outcome)
                ticket = window.begin()
                value = await paired_read(reg, window, first, second, fault)
                if name == "initial":
                    earlier[key] = ticket, value
                record(window, row, name, expected, ticket, value, after)
            if first or second:
                raise AssertionError("unused simulated handles")
    for key, window in windows.items():
        rows[key]["device_reads"] = window.calls
    return list(rows.values())


async def run(key=None):
    reg = BackendRegistry()
    targets = {platform: set(models) if key is None else {key} & models.keys()
               for platform, (models, *_) in PLATFORMS.items()}
    if not any(targets.values()):
        raise ValueError("no supported scheduler mapping")
    needs_files = any(reg.describe(k)["coverage"] == "data_only" for group in targets.values() for k in group)
    exports = synthetic_ids(reg) if needs_files else set()
    rows = []
    for platform, group in targets.items():
        if group:
            rows.extend(await replay(reg, platform, group, exports))
    return rows


COLUMNS = ("hall_id", "platform", "coverage", "file_pair", "initial", "bad_reply", "scheduler_drift",
           "rebound", "absent", "stale", "adapter_drift", "restored", "device_reads")


def build():
    rows = asyncio.run(run())
    data = io.StringIO()
    w = csv.DictWriter(data, COLUMNS, delimiter="\t", lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    distinct = {r["hall_id"]: r["initial"] for r in rows}
    if any(distinct[r["hall_id"]] != r["initial"] for r in rows):
        raise AssertionError("inconsistent coverage across schedulers")
    return data.getvalue().encode(), dict(evidence="synthetic_scheduler_pairing",
        hardware_runs=0, firmware_installs=0, network_requests=0, mappings=len(rows),
        entries=len(distinct), initial_by_entry=Counter(distinct.values()),
        initial_by_mapping=Counter(r["initial"] for r in rows),
        device_reads=sum(r.get("device_reads", 0) for r in rows),
        holds=Counter(r[c] for r in rows for c in COLUMNS[4:-1] if c in r and r[c] != MATCH))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--id", choices=sorted(set().union(*(v[0] for v in PLATFORMS.values()))), metavar="HALL_ID")
    args = cli.parse_args()
    if args.id:
        stats = dict(evidence="synthetic_scheduler_pairing", hardware_runs=0, cases=asyncio.run(run(args.id)))
    else:
        raw, stats = build()
        if args.write:
            TABLE.write_bytes(raw)
        elif TABLE.read_bytes() != raw:
            raise SystemExit("stale pairing matrix")
    print(json.dumps(stats, indent=2))
