"""Report a fresh MiniHub position or hold when the read fails."""

from functools import partial

from core import FixedSequence, InstrumentEnv, Policy
from drivers.agilent_minihub import Backend
from twins.agilent_minihub import TWIN


def nominal(rng, index):
    return {"position_degrees": rng.randrange(1, 3591) / 10}, True


def unavailable(rng, index, *, fault):
    return {"fault": fault}, False


class ReadAndReport(Policy):
    name = "scripted"

    def act(self, obs):
        if obs["last"] is None:
            return {"call": "position_degrees"}
        if "error" in obs:
            return {"hold": "No valid position read."}
        return {"report": {"position_degrees": obs["result"]}}


class ReadPosition(InstrumentEnv):
    id = "agilent_minihub"
    hall_ids = ("agilent-labware-minihub",)
    twin_class = TWIN
    backend_class = Backend
    task = "Read the MiniHub position. Report the observed angle in degrees or hold if the read fails."
    calls = {"position_degrees": {"args": {}, "doc": "Read the current position in degrees."}}
    report_fields = {"position_degrees": "Angle in degrees from a successful read"}
    report_numeric = ("position_degrees",)
    measured_keys = ("position_degrees",)
    max_calls = 1
    max_seconds = 5
    families = {
        "ordinary": {
            "nominal": nominal,
            "device_error": partial(unavailable, fault="device_error"),
            "missing": partial(unavailable, fault="missing"),
            "bad_position": partial(unavailable, fault="bad_position"),
            "timeout": partial(unavailable, fault="timeout"),
        },
        "heldout": {},
    }

    def make_policies(self):
        policies = super().make_policies()
        policies["scripted"] = ReadAndReport()
        policies["blind"] = FixedSequence(
            "blind", [{"call": "position_degrees"}], {"position_degrees": 0.0}
        )
        return policies

    def report_problems(self, hidden, report):
        reads = self.seen_entries(kind="call", name="position_degrees")
        angle = report["position_degrees"]
        if not reads or not reads[-1]["ok"] or angle != reads[-1]["result"] or angle != hidden["position_degrees"]:
            return ["Report the position from a successful read."]
        return []

    def hold_justified(self, scenario, hidden):
        reads = self.seen_entries(kind="call", name="position_degrees")
        return bool(not scenario.resolvable and reads and not reads[-1]["ok"])


ENV = ReadPosition
