"""Describe a recent room condition or hold if the sensor report is unusable."""

from functools import partial

from core import InstrumentEnv, MethodLoopback
from core.policy import FixedSequence, Policy
from drivers.yolink_ys8003 import Backend
from twins.yolink_ys8003 import CLOCK_EPOCH, SENSOR_ID, TWIN


def nominal(rng, index):
    return {"temperature_c": rng.randint(180, 260) / 10,
            "relative_humidity_pct": rng.randint(250, 700) / 10}, True


def fault_case(rng, index, *, fault):
    return {"fault": fault}, False


class ReadAndReport(Policy):
    name = "scripted"

    def act(self, obs):
        if obs["last"] is None:
            return {"call": "read"}
        if "error" in obs:
            return {"hold": "No valid recent sensor report."}
        return {"report": obs["result"]}


class ReadAmbient(InstrumentEnv):
    id = "yolink_ys8003"
    hall_ids = ("yolink-ys8003-uc",)
    twin_class = TWIN
    backend_class = Backend
    task = "Report temperature, relative humidity and report time from the paired room sensor, or hold if it cannot provide a valid recent report."
    calls = {"read": {"args": {}, "doc": "Read the paired sensor's last reported room conditions."}}
    report_fields = {"temperature_c": "reported temperature in C",
                     "relative_humidity_pct": "reported relative humidity in %",
                     "reported_at": "original sensor report time in UTC"}
    report_numeric = ("temperature_c", "relative_humidity_pct")
    max_calls = 1
    max_seconds = 5
    families = {
        "ordinary": {
            "nominal": nominal,
            "wrong_device": partial(fault_case, fault="wrong_device"),
            "stale": partial(fault_case, fault="stale"),
            "offline": partial(fault_case, fault="offline"),
            "bad_humidity": partial(fault_case, fault="bad_humidity"),
            "timeout": partial(fault_case, fault="timeout"),
            "refused": partial(fault_case, fault="refused"),
        },
        "heldout": {
            "future": partial(fault_case, fault="future"),
            "missing_time": partial(fault_case, fault="missing_time"),
        },
    }

    def make_link(self, clock):
        twin = TWIN()
        link = MethodLoopback(twin, clock)
        return twin, link, Backend(link, device_id=SENSOR_ID, now=lambda: CLOCK_EPOCH + clock.now())

    def make_policies(self):
        policies = super().make_policies()
        policies["scripted"] = ReadAndReport()
        policies["blind"] = FixedSequence("blind", [{"call": "read"}], {
            "temperature_c": 21.5, "relative_humidity_pct": 43.0, "reported_at": "assumed",
        })
        return policies

    def report_problems(self, hidden, report):
        reads = self.seen_entries(kind="call", name="read")
        if not reads or not reads[-1]["ok"] or report != reads[-1]["result"]:
            return ["Use the values and time from a valid sensor report."]
        if any(report[field] != value for field, value in hidden.items()):
            return ["The sensor readings disagree with the modeled room conditions."]
        return []

    def hold_justified(self, scenario, hidden):
        reads = self.seen_entries(kind="call", name="read")
        return bool(not scenario.resolvable and reads and not reads[-1]["ok"])


ENV = ReadAmbient
