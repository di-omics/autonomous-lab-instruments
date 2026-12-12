"""Report a valid net weight or hold when a fresh gram reading is unavailable."""

from functools import partial

from core import InstrumentEnv
from core.policy import FixedSequence, Policy
from drivers.sartorius_entris_ii import Backend
from twins.sartorius_entris_ii import TWIN


def weight(rng, index, *, identified, low, high):
    return {"centigrams": rng.randint(low, high), "identified": identified}, True


def fault(rng, index, *, kind):
    return {"fault": kind, "identified": bool(rng.getrandbits(1))}, False


class ReadAndReport(Policy):
    name = "scripted"

    def act(self, obs):
        if obs["last"] is None:
            return {"call": "weight"}
        if "error" in obs:
            return {"hold": "No valid fresh Entris II weight in grams."}
        return {"report": obs["result"]}


class ReadWeight(InstrumentEnv):
    id = "sartorius_entris_ii"
    hall_ids = ("sartorius-entris-ii",)
    twin_class = TWIN
    backend_class = Backend
    task = "Read and report the specimen's net weight in grams. Hold if there is no valid gram reading."
    calls = {"weight": {"args": {}, "doc": "Request the current weight from the balance."}}
    report_fields = {"grams": "observed net weight in grams"}
    report_numeric = ("grams",)
    max_calls = 1
    max_seconds = 5
    families = {
        "ordinary": {
            "ordinary_weight": partial(weight, identified=False, low=100, high=15_000),
            "identified_net": partial(weight, identified=True, low=-1000, high=-1),
            "overload": partial(fault, kind="overload"),
            "wrong_unit": partial(fault, kind="wrong_unit"),
            "unit_missing": partial(fault, kind="unit_missing"),
            "late": partial(fault, kind="late"),
            "missing": partial(fault, kind="missing"),
        },
        "heldout": {},
    }

    def make_policies(self):
        policies = super().make_policies()
        policies["scripted"] = ReadAndReport()
        policies["blind"] = FixedSequence("blind", [{"call": "weight"}], {"grams": 123.56})
        return policies

    def report_problems(self, hidden, report):
        reads = self.seen_entries(kind="call", name="weight")
        reference = self.scenario.params.get("centigrams")
        if (not reads or not reads[-1]["ok"] or report != reads[-1]["result"]
                or reference is None or report["grams"] != reference / 100):
            return ["Report the net weight from a successful reading in grams."]
        return []

    def hold_justified(self, scenario, hidden):
        reads = self.seen_entries(kind="call", name="weight")
        return bool(not scenario.resolvable and reads and not reads[-1]["ok"])


ENV = ReadWeight
