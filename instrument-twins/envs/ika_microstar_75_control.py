"""Report current RPM or hold when there is no valid measurement."""

from functools import partial

from core import InstrumentEnv
from core.policy import FixedSequence, Policy
from drivers.ika_microstar_75_control import Backend
from twins.ika_microstar_75_control import TWIN


def stopped(rng, index):
    return {"rpm": 0}, True


def moving(rng, index):
    return {"rpm": rng.randint(30, 2000), "format": "channel"}, True


def failed(rng, index, *, fault):
    return {"fault": fault}, False


class ReadAndReport(Policy):
    name = "scripted"

    def act(self, obs):
        if obs["last"] is None:
            return {"call": "speed"}
        if "error" in obs:
            return {"hold": "No valid current speed reply."}
        return {"report": obs["result"]}


class ReadSpeed(InstrumentEnv):
    id = "ika_microstar_75_control"
    hall_ids = ("ika-microstar-7-5-control",)
    twin_class = TWIN
    backend_class = Backend
    task = "Read current stirrer speed in RPM, or hold if the instrument provides no valid reading."
    calls = {"speed": {"args": {}, "doc": "Read current motor speed in RPM."}}
    report_fields = {"rpm": "observed motor speed in RPM"}
    report_numeric = ("rpm",)
    max_calls = 1
    max_seconds = 5
    families = {
        "ordinary": {
            "stopped": stopped,
            "moving": moving,
            "wrong_channel": partial(failed, fault="wrong_channel"),
            "out_of_range": partial(failed, fault="range"),
            "fault_reply": partial(failed, fault="error"),
            "missing_reply": partial(failed, fault="missing"),
            "late_reply": partial(failed, fault="late"),
        },
        "heldout": {"incomplete_frame": partial(failed, fault="partial")},
    }

    def make_policies(self):
        policies = super().make_policies()
        policies["scripted"] = ReadAndReport()
        policies["blind"] = FixedSequence("blind", [{"call": "speed"}], {"rpm": 0})
        return policies

    def report_problems(self, hidden, report):
        reads = self.seen_entries(kind="call", name="speed")
        if not reads or not reads[-1]["ok"] or report != reads[-1]["result"]:
            return ["Report the RPM from a successful speed read."]
        if report["rpm"] != self.scenario.params.get("rpm"):
            return ["The reported RPM differs from the simulated speed."]
        return []

    def hold_justified(self, scenario, hidden):
        reads = self.seen_entries(kind="call", name="speed")
        return bool(not scenario.resolvable and reads and not reads[-1]["ok"])


ENV = ReadSpeed
