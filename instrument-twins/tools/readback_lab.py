"""Exercise registered readers against synthetic SDK sessions, including recovery after a fault."""
import argparse
import asyncio
import inspect
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core import ProtocolError, TransportTimeout
from drivers.readbacks import binding_for
from drivers.readbacks.reader_session import TECAN, POWERWAVE
from drivers.readbacks.session_identity import BRAVO, CERTUS, COMBI, MULTIFLO, FX
from drivers.readbacks.tempo_identity import HALL_ID as TEMPO
from tests import test_reader_session as readers, test_session_identity as sessions, test_tempo_identity as tempo

# SDK-boundary doubles. Their canned good and conflicting replies also drive the fleet pairs.
UNITS = {key: module for module in (readers, sessions, tempo) for key in module.MODELS}
DEFAULT = ("read", "read", "conflict", "read", "rebind", "read", "unavailable", "read", "rebind", "read")
REPORT = ROOT / "fleet/results/readback_lab.json"
EXPECTED = {
    BRAVO: ("master_firmware", "1.2.3"),
    MULTIFLO: ("serial_match", True), FX: ("serial_match", True), CERTUS: ("serial_match", True),
    COMBI: ("identity_source", "sdk_cache"), TEMPO: ("model", "PTCTempo384"),
    TECAN: ("status", "standby"), POWERWAVE: ("model", "PowerWaveX"),
}

CONFLICTS = {
    BRAVO: "The controller returned 1.2.4. The recorded master firmware was 1.2.3.",
    MULTIFLO: "The MultiFlo serial differed from the unit label.",
    FX: "The FX serial differed from the unit label.",
    CERTUS: "The fresh serial disagreed with both the label and the connection cache.",
    COMBI: "The setup cache belonged to a different serial.",
    TEMPO: "The model matched but the serial belonged to a different unit.",
    TECAN: "The reader returned an unrecognized state instead of standby or busy.",
    POWERWAVE: "The reader reported PowerWaveX Select. The session was for the base model.",
}


def _method(key, handle):
    if key == TEMPO:
        return handle.get
    if key == TECAN:
        return handle.request_instrument_status
    if key == POWERWAVE:
        return handle.request_model
    return sessions.method(handle, key)


class SessionTwin:
    """A fault invalidates the session. A later good reply cannot restore it."""

    def __init__(self, key):
        self.key = key
        self.generation = 0
        self.bind()

    def bind(self):
        self.handle, self.args = UNITS[self.key].fixture(self.key)
        self.generation += 1
        self.held = False

    async def step(self, action):
        if action not in ("read", "conflict", "unavailable", "rebind", "busy"):
            raise ValueError("unknown session event")
        if action == "busy" and self.key != TECAN:
            raise ValueError("busy is a Tecan status event only")
        if action == "rebind":
            self.bind()
            return dict(event=action, session=self.generation, calls=0, result="rebound")
        row = dict(event=action, session=self.generation, calls=0)
        if self.held:
            return dict(row, result="blocked")
        call = _method(self.key, self.handle)
        if action == "conflict":
            # Change only the response. Keep the same handle, expected unit and previous state.
            row["challenge"] = CONFLICTS[self.key]
            wrong, _ = UNITS[self.key].fixture(self.key, fault=True)
            if self.key == BRAVO:
                # A fresh SDK call updates its cache. Preserve that behavior on this controller.
                def changed():
                    self.handle.firmware_version = wrong.get_firmware_version()
                    return self.handle.firmware_version
                call.side_effect = changed
            else:
                call.return_value = _method(self.key, wrong).return_value
        elif action == "unavailable":
            call.side_effect = RuntimeError if self.key == COMBI else TimeoutError
        elif self.key == TECAN:
            call.return_value = "busy" if action == "busy" else "standby"
        before = call.call_count
        try:
            result = binding_for(self.key).operation(self.handle, **self.args)
            receipt = await result if inspect.isawaitable(result) else result
        except (ProtocolError, TransportTimeout) as exc:
            self.held = True
            row["result"] = "timeout" if isinstance(exc, TransportTimeout) else "rejected"
        else:
            if receipt.get("hardware_verified") is not False or receipt.get("hall_id") != self.key:
                raise ValueError("unexpected hardware claim or mismatched ID")
            row.update(result="cache" if self.key == COMBI else "reply", receipt=receipt)
        row["calls"] = call.call_count - before
        return row


async def replay(key, events=DEFAULT):
    twin = SessionTwin(key)
    return [await twin.step(event) for event in events]


async def report():
    """Score the default trace independently of the reader's classification."""
    traces = {}
    for key, (field, value) in EXPECTED.items():
        accepted = "cache" if key == COMBI else "reply"
        unavailable = "rejected" if key == COMBI else "timeout"
        expected = [accepted, accepted, "rejected", "blocked", "rebound", accepted,
                    unavailable, "blocked", "rebound", accepted]
        trace = await replay(key)
        if [r["result"] for r in trace] != expected:
            raise ValueError("wrong recovery decision for " + key)
        if [r["session"] for r in trace] != [1, 1, 1, 1, 2, 2, 2, 2, 3, 3]:
            raise ValueError("unexpected session change for " + key)
        for row in trace:
            blocked = row["result"] in ("blocked", "rebound")
            if row["calls"] != int(not blocked):
                raise ValueError("missing or extra adapter call for " + key)
            if row["result"] == accepted:
                actual = row["receipt"].get(field)
                if type(actual) is not type(value) or actual != value or row["receipt"] != trace[0]["receipt"]:
                    raise ValueError("incorrect or inconsistent reply for " + key)
            elif "receipt" in row:
                raise ValueError("leaked previous reply for " + key)
        traces[key] = trace
    return dict(evidence="synthetic", hardware_runs=0, scope="SDK session replay", traces=traces)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--id", choices=sorted(UNITS))
    parser.add_argument("--events", nargs="+", help="read, conflict, unavailable, rebind or busy (Tecan)")
    parser.add_argument("--write", action="store_true", help="refresh the default synthetic traces")
    args = parser.parse_args()
    if args.id:
        if args.write:
            parser.error("only the full suite can refresh the report")
        trace = asyncio.run(replay(args.id, args.events or DEFAULT))
        print(json.dumps(dict(evidence="synthetic", hardware_runs=0, hall_id=args.id, events=trace), indent=2))
        return
    if args.events:
        parser.error("select one --id for custom events")
    data = asyncio.run(report())
    text = json.dumps(data, indent=2, sort_keys=True) + "\n"
    if args.write:
        REPORT.write_text(text, encoding="utf-8")
    elif REPORT.read_text(encoding="utf-8") != text:
        raise SystemExit("readback_lab.json differs from the checked recovery traces")
    print(f"{len(data['traces'])} synthetic SDK sessions passed. No hardware runs.")


if __name__ == "__main__":
    main()
