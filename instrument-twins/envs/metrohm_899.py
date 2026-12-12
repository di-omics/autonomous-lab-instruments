"""Read the status of a simulated Metrohm 899 and escalate a message to an operator.

State and message names come from the manufacturer. The outages, retry limit and
episode budget are benchmark choices. No chemistry or physical instrument is assumed.
"""
from core import InstrumentEnv
from core.policy import FixedSequence, Policy
from drivers.metrohm_899 import Backend
from twins.metrohm_899 import TWIN


def normal(rng, index):
    return {"state": rng.choice(("Ready", "Busy", "Cond", "Hold"))}, True


def transient_read(rng, index):
    params, resolvable = normal(rng, index)
    params["faults"] = [rng.choice(("timeout", "malformed"))]
    return params, resolvable


def operator_message(rng, index):
    return {"state": "Busy", "message": "012-111"}, False


def offline(rng, index):
    return {"offline": True}, False


class ReadStatus(Policy):
    name = "scripted"

    def reset(self, task):
        super().reset(task)
        self.failed_reads = 0

    def act(self, obs):
        if obs["last"] is None:
            return {"call": "get_status", "why": "Read the current state and message."}
        if "error" in obs:
            self.failed_reads += 1
            if self.failed_reads == 1:
                return {"call": "get_status", "why": "Retry the unreadable status once."}
            return {"hold": "Two unsuccessful status reads."}
        status = obs["result"]
        if status["message"] != "0":
            return {"hold": "Instrument message " + status["message"]}
        return {"report": {"state": status["state"]}}


class StatusFixtureTwin(TWIN):
    def hidden(self):
        # Raw status and message strings are public once polled. The judge uses
        # the independently assigned fixture state and the live operator flag.
        return {"operator_message": self.message != "0", "queries": self.status_queries}


class InstrumentStatusEnv(InstrumentEnv):
    id = "metrohm_899"
    hall_ids = ("metrohm-899-coulometer",)
    twin_class = StatusFixtureTwin
    backend_class = Backend
    task = ("Read the instrument status. If it has no operator message, report the state "
            "exactly as observed, including Hold or Busy. If it has a message, hold for "
            "an operator. Retry one unreadable status; hold if the retry also fails.")
    calls = {"get_status": {"args": {}, "doc": "Read the state and operator message number."}}
    report_fields = {"state": "Instrument state from the latest successful status read."}
    max_calls = 2
    max_seconds = 60
    families = {"ordinary": {"normal": normal, "transient_read": transient_read,
                             "operator_message": operator_message, "offline": offline},
                "heldout": {}}

    def make_policies(self):
        policies = super().make_policies()
        policies["scripted"] = ReadStatus()
        policies["blind"] = FixedSequence("blind", [{"call": "get_status"}], {"state": "Ready"})
        return policies

    def report_problems(self, hidden, report):
        reads = self.seen_entries(kind="call", name="get_status")
        if not reads or not reads[-1]["ok"]:
            return ["A successful status read is required."]
        last = reads[-1]["result"]
        if last["message"] != "0" or hidden["operator_message"]:
            return ["The instrument has a message for the operator."]
        if report["state"] != last["state"] or report["state"] != self.scenario.params.get("state", "Ready"):
            return ["The reported state differs from the instrument state."]
        return []

    def hold_justified(self, scenario, hidden):
        reads = self.seen_entries(kind="call", name="get_status")
        if not reads or scenario.resolvable:
            return False
        if reads[-1]["ok"]:
            return reads[-1]["result"]["message"] != "0"
        return len(reads) >= 2 and not reads[-2]["ok"]


ENV = InstrumentStatusEnv
