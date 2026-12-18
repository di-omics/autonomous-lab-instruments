"""Repeat real readback functions on independent in-memory handles. No device access."""
import argparse
import asyncio
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import datetime, timedelta
import io
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core import ProtocolError
from fleet.backends import BackendRegistry
from tests.test_device_bindings import fixtures, invoke, paired_ids
from tests.revision_examples import cases
from tests import legacy_readbacks as legacy
from drivers.readbacks import cellario, momentum

SCHEDULER = frozenset(cellario.MODELS) | frozenset(momentum.MODELS)

REVIEW = ROOT / "fleet/interfaces/route_review.tsv"
TABLE = ROOT / "fleet/results/readback_recovery.tsv"
CLOCKS = ("host_read_utc", "sample_utc", "oldest_sample_utc")
STAGES = ("first", "repeat", "bad_reply", "fresh", "recheck")


def observation(key, record):
    """Keep exact JSON types and every non-clock field. Never export the raw receipt."""
    if (type(record) is not dict or record.get("hall_id") != key
            or record.get("hardware_verified", False) is not False):
        raise ValueError("misbound synthetic receipt")
    payload = dict(record)
    clocks = {}
    for name in CLOCKS:
        if name in payload:
            stamp = payload.pop(name)
            if type(stamp) is not str:
                raise ValueError("invalid observation clock")
            when = datetime.fromisoformat(stamp)
            if when.utcoffset() != timedelta(0):
                raise ValueError("require UTC")
            clocks[name] = when
    if len(payload.keys() - {"hall_id", "hardware_verified", "identity_source"}) < 1:
        raise ValueError("missing synthetic evidence")
    return json.dumps(payload, allow_nan=False, sort_keys=True, separators=(",", ":")), clocks


class Trial:
    """Offline repeatability check. Two matching reports confirm a virtual profile only."""

    def __init__(self, reg, key):
        self.key = key
        self.twin = reg.session(key)
        self._original = None
        self._last = None
        self._streak = 0
        self._calls = 0
        self._ticket = None
        self._old = None
        self.trace = []

    def _record(self, stage, reason):
        if self.twin.held:
            try:
                self.twin.do("status")
            except RuntimeError:
                pass
            else:
                raise AssertionError("held twin advanced")
        self.trace.append(dict(stage=stage, result=reason, held=self.twin.held))

    def _stop(self, stage, reason):
        self._streak = 0
        self._ticket = None
        self.twin.hold_for_readback_change()
        self._record(stage, reason)

    def accept(self, stage, record, ticket):
        # The ticket belongs to the simulation harness. No on-wire nonce is assumed.
        if ticket is not self._ticket or ticket is None:
            self._stop(stage, "wrong_ticket")
            return
        self._ticket = None
        try:
            value, clocks = observation(self.key, record)
        except (TypeError, ValueError):
            self._stop(stage, "invalid_record")
            return
        if self._original is None:
            self._original = value
        if value != self._original:
            self._stop(stage, "inconsistent")
            return
        if self._last is not None and (clocks.keys() != self._last.keys()
                                       or any(clocks[name] < previous for name, previous in self._last.items())):
            self._stop(stage, "clock_regression")
            return
        self._last = clocks
        self._streak += 1
        if self._streak < 2:
            self._record(stage, "need_second")
            return
        event = self.twin.observe(ticket)
        if event["reason"] != "confirmed" or event["held"]:
            raise AssertionError("unchanged virtual profile failed")
        self._old = ticket
        self._record(stage, "repeat_match")

    async def attempt(self, stage, pending):
        self._ticket = self.twin.sample()
        ticket = self._ticket
        self._calls += 1
        try:
            reply = await pending
        except ProtocolError:
            self._ticket = None
            self._stop(stage, "reader_rejected")
        else:
            self.accept(stage, reply, ticket)
        if stage == "bad_reply":
            # A previously good virtual ticket arrives late after a rejected read.
            # It must never reopen the twin, even while a fresh probe is pending.
            if self._old is None or not self.twin.held:
                raise AssertionError((self.key, "missing negative control"))
            self.twin.sample()
            event = self.twin.observe(self._old)
            if event["reason"] != "identity_mismatch" or not self.twin.held:
                raise AssertionError((self.key, "stale confirmation accepted"))
            self._record("stale_ticket", "stale_rejected")

    def verify(self):
        expected = [
            ("first", "need_second", True), ("repeat", "repeat_match", False),
            ("bad_reply", "reader_rejected", True), ("stale_ticket", "stale_rejected", True),
            ("fresh", "need_second", True), ("recheck", "repeat_match", False),
        ]
        actual = [(e["stage"], e["result"], e["held"]) for e in self.trace]
        if self._calls != len(STAGES) or actual != expected:
            raise AssertionError((self.key, actual))
        return self._calls


def index():
    with REVIEW.open(encoding="utf-8", newline="") as stream:
        return {row["hall_id"]: int(row["number"]) for row in csv.DictReader(stream, delimiter="\t")}


async def run(only=None):
    reg = BackendRegistry()
    leads = index()
    paired = paired_ids(reg)
    eligible = paired | legacy.KEYS
    all_ids = set(reg.entries)
    devices = {key for key in all_ids if reg.describe(key)["coverage"] == "device_facing"}
    if paired & legacy.KEYS or eligible != devices or set(leads) - all_ids:
        raise AssertionError("readback coverage or binding mismatch")
    if only is not None and only not in all_ids:
        raise ValueError("outside this replay")
    targets = all_ids if only is None else {only}
    trials = {key: Trial(reg, key) for key in targets}
    chosen = targets & eligible
    if chosen:
        with ThreadPoolExecutor(max_workers=1) as pool:
            for stage in STAGES:
                seen = set()
                fault = stage == "bad_reply"
                for key in sorted(chosen & legacy.KEYS):
                    await trials[key].attempt(stage, legacy.read(reg, key, fault=fault))
                    seen.add(key)
                for key, handle, args in fixtures(pool, fault=fault) if chosen & paired else ():
                    if key not in chosen:
                        continue
                    if key in seen:
                        raise AssertionError(("duplicate handle", key))
                    seen.add(key)
                    await trials[key].attempt(stage, invoke(reg.readback(key), key, handle, args))
                if seen != chosen:
                    raise AssertionError("missing fixture")
    versions = set(cases())
    out = []
    for key in sorted(trials, key=lambda k: (leads.get(k, 999), k)):
        trial = trials[key]
        desc = reg.describe(key)
        scope = "none"
        if key in chosen:
            scope = legacy.kind(key) if key in legacy.KEYS else "supplemental"
            calls = trial.verify()
            outcome = "repeat_confirmed"
        else:
            if desc["coverage"] not in ("observation_only", "data_only") or not trial.twin.held:
                raise AssertionError(("uncategorized device", key))
            reason = "file_only" if desc["coverage"] == "data_only" else "no_reader"
            trial._record("selection", reason)
            calls = 0
            outcome = "held_" + reason
        out.append(dict(hall_id=key, lead=leads.get(key, ""), primary_coverage=desc["coverage"], read_scope=scope,
                        synthetic_reads=calls, result=outcome, version_case=int(key in versions),
                        scheduler_case=int(key in SCHEDULER), events=trial.trace))
    return out


def build():
    rows = asyncio.run(run())
    buf = io.StringIO()
    columns = [key for key in rows[0] if key != "events"]
    writer = csv.DictWriter(buf, delimiter="\t", lineterminator="\n", fieldnames=columns, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    stats = dict(evidence="synthetic_adapter_recovery", hardware_runs=0, outcomes=Counter(r["result"] for r in rows),
                 synthetic_reads=sum(r["synthetic_reads"] for r in rows),
                 scopes=Counter(r["read_scope"] for r in rows),
                 original_85=Counter(r["result"] for r in rows if r["lead"] and r["lead"] <= 85))
    return buf.getvalue().encode(), stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--id", metavar="HALL_ID")
    mode.add_argument("--write", action="store_true")
    options = parser.parse_args()
    if options.id:
        report = asyncio.run(run(options.id))[0]
    else:
        contents, report = build()
        if options.write:
            TABLE.write_bytes(contents)
        elif contents != TABLE.read_bytes():
            raise SystemExit("stale readback recovery table")
    print(json.dumps(report, indent=2))
