"""Report the module's current temperature and target or hold on invalid feedback."""

from functools import partial

from core import InstrumentEnv
from core.policy import FixedSequence, Policy
from drivers.opentrons_temp_gen2 import Backend
from twins.opentrons_temp_gen2 import TWIN


def nominal(rng, index, *, target):
    return {"current_mc": rng.randint(18_000, 26_000), "target_c": target}, True


def fault(rng, index, *, name):
    return {"fault": name}, False


class ReadAndReport(Policy):
    name = "scripted"

    def act(self, obs):
        if obs["last"] is None:
            return {"call": "temperature"}
        if "error" in obs:
            return {"hold": "No fresh complete module reading."}
        return {"report": obs["result"]}


class ReadTemperature(InstrumentEnv):
    id = "opentrons_temp_gen2"
    hall_ids = ("opentrons-temperature-module",)
    twin_class = TWIN
    backend_class = Backend
    task = "Read and report current temperature and target of the module in Celsius. Hold without a valid reply."
    calls = {"temperature": {"args": {}, "doc": "Query current module temperature and target."}}
    report_fields = {"current_c": "current displayed temperature", "target_c": "target in Celsius or null if idle"}
    report_numeric = ("current_c",)
    max_calls = 1
    max_seconds = 5
    families = {
        "ordinary": {
            "idle": partial(nominal, target=None),
            "target_present": partial(nominal, target=25),
            "invalid_sensor": partial(fault, name="invalid_sensor"),
            "silent": partial(fault, name="silent"),
            "late": partial(fault, name="late"),
        },
        "heldout": {
            "incomplete_ack": partial(fault, name="incomplete_ack"),
            "missing_target": partial(fault, name="missing_target"),
        },
    }

    def make_policies(self):
        policies = super().make_policies()
        default = {"current_c": 22.0, "target_c": None}
        policies["scripted"] = ReadAndReport()
        policies["blind"] = FixedSequence("blind", [{"call": "temperature"}], default)
        return policies

    def report_problems(self, hidden, report):
        reads = self.seen_entries(kind="call", name="temperature")
        if not reads or not reads[-1]["ok"] or report != reads[-1]["result"]:
            return ["Report the value from a successful temperature query."]
        expected = self.scenario.params.get("current_mc")
        if expected is None or report != {"current_c": expected / 1000, "target_c": self.scenario.params["target_c"]}:
            return ["The reported temperature and target must match the simulated reference."]
        return []

    def hold_justified(self, scenario, hidden):
        reads = self.seen_entries(kind="call", name="temperature")
        return bool(not scenario.resolvable and reads and not reads[-1]["ok"])


ENV = ReadTemperature
