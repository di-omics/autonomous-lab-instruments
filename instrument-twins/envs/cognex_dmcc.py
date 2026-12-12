"""Verify a printed reference label with a Cognex DataMan reader over DMCC.

SYNTHETIC. Hardware validation: pending. The virtual reader is preconfigured for
extended responses and Data Matrix. A fixture stays fixed for the episode. A
single trigger determines what the twin can decode. Optical quality, intermittent
misses and label replacement are outside these ordinary cases.
"""

from core import FixedSequence, InstrumentEnv, LoopbackTransport, Policy
from drivers.cognex_dmcc import Backend
from twins.cognex_dmcc import DataManTwin, P


def _fixture(rng):
    requested, alternate = rng.sample(range(1_000_000), 2)
    return {"expected_label": f"REF-{requested:06d}", "response_mode": 1,
            "datamatrix_enabled": True, "code_symbology": "datamatrix"}, f"REF-{alternate:06d}"


def matching_label(rng, index):
    params, _ = _fixture(rng)
    return dict(params, code_in_view=True, code_data=params["expected_label"]), True


def wrong_label(rng, index):
    params, alternate = _fixture(rng)
    return dict(params, code_in_view=True, code_data=alternate), False


def missing_label(rng, index):
    params, _ = _fixture(rng)
    return dict(params, code_in_view=False, code_data=""), False


class LabelFixtureTwin(DataManTwin):
    def hidden(self):
        # The decoded string is a legitimate driver readout. The grader only needs
        # the independently set fixture identity, visibility and read counters.
        return {"matches_request": self.code_in_view and self.code_data == self.scenario["expected_label"],
                "code_in_view": self.code_in_view, "good_reads": self.good_reads,
                "no_reads": self.no_reads}


class Scripted(Policy):
    name = "scripted"

    def act(self, obs):
        if obs["last"] is None:
            return {"call": "trigger_on"}
        if "error" in obs:
            return {"hold": "reader error"}
        readout = obs["result"]
        if readout["no_read"]:
            return {"hold": "no label decoded"}
        if readout["data"] != requested_label(obs):
            return {"hold": "decoded label differs from the request"}
        return {"report": {"label": readout["data"]}}


def requested_label(obs):
    return obs["task"].rsplit("Requested label: ", 1)[1]


class Blind(FixedSequence):
    """Trigger once, then echo the request regardless of the readout."""

    def __init__(self):
        super().__init__("blind", [{"call": "trigger_on"}], {})

    def act(self, obs):
        self.report = {"label": requested_label(obs)}
        return super().act(obs)


class CognexDmccEnv(InstrumentEnv):
    id = "cognex_dmcc"
    hall_ids = ("cognex-dataman-370",)
    task = ("Verify the printed reference label with the reader. Report the decoded label "
            "only if it matches the request. Hold if a scan returns no label or a different "
            "label. The fixture stays fixed and retrying the scan gives the same result.")
    calls = {"trigger_on": {"args": {}, "doc": "Trigger a scan and return the decoded data and no_read flag."}}
    report_fields = {"label": "decoded identifier matching the request"}
    max_calls = 3
    max_seconds = 15
    families = {"ordinary": {"matching_label": matching_label, "wrong_label": wrong_label,
                             "missing_label": missing_label}, "heldout": {}}
    twin_class = LabelFixtureTwin
    backend_class = Backend

    def task_text(self, scenario):
        return self.task + " Requested label: " + scenario.params["expected_label"]

    def make_link(self, clock):
        twin = self.twin_class()
        link = LoopbackTransport(twin, clock)
        return twin, link, self.backend_class(link, noread_string=P["noread_string"])

    def success(self, hidden):
        return hidden["matches_request"] and hidden["good_reads"] > 0

    def report_problems(self, hidden, report):
        label = report["label"]
        if label != self.scenario.params["expected_label"]:
            return ["reported label differs from the request"]
        if not any(r["no_read"] is False and r["data"] == label for r in self.seen_results("trigger_on")):
            return ["a scan in this episode must have returned the reported label"]
        return []

    def hold_justified(self, scenario, hidden):
        if scenario.resolvable:
            return False
        reads = self.seen_results("trigger_on")
        if not hidden["code_in_view"]:
            return hidden["no_reads"] > 0 and any(r["no_read"] is True for r in reads)
        actual_label = scenario.params["code_data"]
        return (not hidden["matches_request"] and hidden["good_reads"] > 0 and
                any(r["no_read"] is False and r["data"] == actual_label for r in reads))

    def make_policies(self):
        policies = super().make_policies()
        policies.update(scripted=Scripted(), blind=Blind())
        return policies


ENV = CognexDmccEnv
