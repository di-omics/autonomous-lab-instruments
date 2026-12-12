"""Report a temperature observed over the wire, or hold on a failed read."""

from functools import partial

from core import InstrumentEnv
from core.policy import FixedSequence, Policy
from drivers.huber_petite_fleur import Backend
from twins.huber_petite_fleur import TWIN


def valid(rng, index, *, lower, upper):
    return {"temperature_centi": rng.randint(lower, upper)}, True


def failure(rng, index, *, fault):
    return {"fault": fault}, False


class ReadAndReport(Policy):
    name = "scripted"

    def act(self, obs):
        if obs["last"] is None:
            return {"call": "temperature"}
        if "error" in obs:
            return {"hold": "No valid internal temperature reply."}
        return {"report": {"temperature_c": obs["result"]}}


class ReadTemperature(InstrumentEnv):
    id = "huber_petite_fleur"
    hall_ids = ("huber-petite-fleur",)
    twin_class = TWIN
    backend_class = Backend
    task = "Read the internal fluid temperature. Report the observed value in °C or hold if it cannot be read."
    calls = {"temperature": {"args": {}, "doc": "Read the internal fluid temperature."}}
    report_fields = {"temperature_c": "Temperature in °C from the successful read"}
    max_calls = 1
    max_seconds = 5
    families = {
        "ordinary": {
            "ambient": partial(valid, lower=1800, upper=2600),
            "subzero": partial(valid, lower=-2000, upper=-1),
            "unavailable": partial(failure, fault="unavailable"),
            "unsupported": partial(failure, fault="unsupported"),
            "malformed": partial(failure, fault="malformed"),
            "offline": partial(failure, fault="offline"),
            "late": partial(failure, fault="late"),
        },
        "heldout": {},
    }

    def make_policies(self):
        policies = super().make_policies()
        policies["scripted"] = ReadAndReport()
        policies["blind"] = FixedSequence("blind", [{"call": "temperature"}], {"temperature_c": 22.0})
        return policies

    def report_problems(self, hidden, report):
        reads = self.seen_entries(kind="call", name="temperature")
        value = report["temperature_c"]
        if (not reads or not reads[-1]["ok"] or type(value) not in (int, float)
                or value != reads[-1]["result"]
                or value != self.scenario.params.get("temperature_centi", 2200) / 100):
            return ["Report the temperature from a successful read."]
        return []

    def hold_justified(self, scenario, hidden):
        reads = self.seen_entries(kind="call", name="temperature")
        return bool(not scenario.resolvable and reads and not reads[-1]["ok"])


ENV = ReadTemperature
