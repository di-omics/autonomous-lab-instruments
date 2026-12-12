"""Report the observed actual temperature with its unit, or hold on a bad read."""

from functools import partial

from core import InstrumentEnv
from core.policy import FixedSequence, Policy
from drivers.julabo_magio_ms_1000f import Backend
from twins.julabo_magio_ms_1000f import TWIN


def valid(rng, index, *, unit, lower, upper):
    return {"unit": unit, "temperature_centi": rng.randint(lower, upper)}, True


def failure(rng, index, *, fault):
    return {"fault": fault}, False


class ReadAndReport(Policy):
    name = "scripted"

    def act(self, obs):
        if obs["last"] is None:
            return {"call": "temperature"}
        if "error" in obs:
            return {"hold": "No valid MAGIO temperature and unit pair."}
        return {"report": obs["result"]}


class ReadTemperature(InstrumentEnv):
    id = "julabo_magio_ms_1000f"
    hall_ids = ("julabo-magio-ms-1000f",)
    twin_class = TWIN
    backend_class = Backend
    task = "Read the actual temperature and report it in the observed unit, or hold if either query fails."
    calls = {"temperature": {"args": {}, "doc": "Read the current temperature and configured unit."}}
    report_fields = {"value": "observed numeric temperature", "unit": "C or F from the unit reply"}
    report_numeric = ("value",)
    max_calls = 1
    max_seconds = 5
    families = {
        "ordinary": {
            "ambient_c": partial(valid, unit="C", lower=1800, upper=2600),
            "ambient_f": partial(valid, unit="F", lower=6440, upper=7880),
            "invalid_unit": partial(failure, fault="invalid_unit"),
            "malformed_temp": partial(failure, fault="malformed_temp"),
            "late_unit": partial(failure, fault="late_unit"),
            "late_temp": partial(failure, fault="late_temp"),
            "missing_temp": partial(failure, fault="missing_temp"),
        },
        "heldout": {},
    }

    def make_policies(self):
        policies = super().make_policies()
        policies["scripted"] = ReadAndReport()
        policies["blind"] = FixedSequence("blind", [{"call": "temperature"}], {"value": 22.0, "unit": "C"})
        return policies

    def report_problems(self, hidden, report):
        reads = self.seen_entries(kind="call", name="temperature")
        params = self.scenario.params
        reference = {"value": params.get("temperature_centi", 2200) / 100, "unit": params.get("unit", "C")}
        if not reads or not reads[-1]["ok"] or report != reads[-1]["result"] or report != reference:
            return ["Report the value and unit from a successful temperature read."]
        return []

    def hold_justified(self, scenario, hidden):
        reads = self.seen_entries(kind="call", name="temperature")
        return bool(not scenario.resolvable and reads and not reads[-1]["ok"])


ENV = ReadTemperature
