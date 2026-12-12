"""Report the reader's four history counters or hold if a reading fails."""

from functools import partial

from core import InstrumentEnv
from core.policy import FixedSequence, Policy
from drivers.keyence_bl_1300 import Backend, COUNTERS
from twins.keyence_bl_1300 import TWIN


def nonzero(rng, index):
    ok = rng.randint(100, 900)
    ng = rng.randint(1, 25)
    errors = rng.randint(1, 20)
    return {"counts": [ok, ng, errors, ok + ng + errors]}, True


def empty(rng, index):
    return {"counts": [0, 0, 0, 0]}, True


def failed(rng, index, *, fault):
    return {"fault": fault}, False


class ReadAndReport(Policy):
    name = "scripted"

    def act(self, obs):
        if obs["last"] is None:
            return {"call": "history"}
        if "error" in obs:
            return {"hold": "The scanner supplied no valid history reply."}
        return {"report": obs["result"]}


class ReadHistory(InstrumentEnv):
    id = "keyence_bl_1300"
    hall_ids = ("keyence-bl-1300",)
    twin_class = TWIN
    backend_class = Backend
    task = "Read and report barcode scanner history counters, or hold when no valid record arrives."
    calls = {"history": {"args": {}, "doc": "Read the scanner's four recorded event counts."}}
    report_fields = {
        "verification_ok": "successful barcode verifications",
        "verification_ng": "failed barcode verifications",
        "read_errors": "barcode read errors",
        "trigger_inputs": "trigger input events",
    }
    report_numeric = COUNTERS
    max_calls = 1
    max_seconds = 5
    families = {
        "ordinary": {
            "reading_history": nonzero,
            "empty_history": empty,
            "malformed_reply": partial(failed, fault="malformed"),
            "invalid_count": partial(failed, fault="out_of_range"),
            "missing_reply": partial(failed, fault="silent"),
            "late_reply": partial(failed, fault="late"),
        },
        "heldout": {},
    }

    def make_policies(self):
        policies = super().make_policies()
        policies["scripted"] = ReadAndReport()
        policies["blind"] = FixedSequence("blind", [{"call": "history"}], dict.fromkeys(COUNTERS, 0))
        return policies

    def report_problems(self, hidden, report):
        reads = self.seen_entries(kind="call", name="history")
        if not reads or not reads[-1]["ok"] or report != reads[-1]["result"] or report != hidden:
            return ["Report all four counters from a successful history read."]
        return []

    def hold_justified(self, scenario, hidden):
        reads = self.seen_entries(kind="call", name="history")
        return bool(not scenario.resolvable and reads and not reads[-1]["ok"])


ENV = ReadHistory
