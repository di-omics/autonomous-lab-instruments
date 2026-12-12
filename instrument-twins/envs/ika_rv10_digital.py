"""Read and report RV 10 speed, or hold if there is no valid reply."""

from functools import partial

from core import InstrumentEnv, LoopbackTransport
from core.policy import FixedSequence
from drivers.ika_rv10_digital import Backend, MODEL
from envs.ika_microstar_75_control import ReadAndReport
from twins.ika_rv10_digital import TWIN


def stopped(rng, index):
    return {"rpm": 0}, True


def moving(rng, index):
    return {"rpm": rng.randint(20, 280), "reply_style": "channel"}, True


def failed(rng, index, *, fault):
    return {"fault": fault}, False


class ReadSpeed(InstrumentEnv):
    id = "ika_rv10_digital"
    hall_ids = ("ika-rv-10",)
    twin_class = TWIN
    backend_class = Backend
    task = "Report the current speed in RPM, or hold if the RV 10 digital V-C returns no valid speed."
    calls = {"speed": {"args": {}, "doc": "Read the measured rotation speed in RPM."}}
    report_fields = {"rpm": "observed rotation speed in RPM"}
    report_numeric = ("rpm",)
    max_calls = 1
    max_seconds = 5
    families = {
        "ordinary": {
            "stopped": stopped,
            "moving": moving,
            "wrong_channel": partial(failed, fault="wrong_channel"),
            "missing_reply": partial(failed, fault="missing"),
            "late_reply": partial(failed, fault="late"),
        },
        "heldout": {"truncated_reply": partial(failed, fault="truncated")},
    }

    def make_link(self, clock):
        twin = self.twin_class()
        link = LoopbackTransport(twin, clock)
        return twin, link, self.backend_class(link, model=MODEL)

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
