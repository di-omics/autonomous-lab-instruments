"""CORIO CD bath-temperature telemetry and a virtual independent reference probe.

The named products share a CD controller and one thermal model. The time constant,
probe noise, synthetic perturbations and QC limits have no hardware calibration.
"""

import math
from random import Random

from core import DriverError, LoopbackTransport, VirtualClock, WireTwin
from .driver import Backend

FAMILY = "circulator_reference_probe"
MODELS = ("200F", "300F", "310F", "449F", "450F", "600F", "800F", "1000F", "1200F", "1200FW")
MANUAL = "https://julabo.us/wp-content/uploads/2025/02/30001664_C-US-Corio-CD.pdf#page=59"
PROFILES = [
    dict(id="julabo-corio-cd-" + model.lower(), manufacturer="JULABO", model="CORIO CD-" + model,
         family=FAMILY, operation="Compare bath readbacks with an independent virtual probe over time",
         source_url="https://julabo.us/resources/operating-manual-for-corio-cd/",
         api_status="documented", api_kind="instrument_control", api_url=MANUAL,
         api_scope="USB virtual COM ASCII protocol; implemented operation reads actual temperature.",
         local_adapter="expansion.circulators.driver.Backend.temperature")
    for model in MODELS
]
SCENARIOS = {FAMILY: {"stable": "accept", "settled": "accept", "probe_bias": "hold",
                      "transient": "hold", "missing_reply": "hold", "malformed_reply": "hold"}}


class Bath(WireTwin):
    def reset(self, scenario, seed):
        super().reset(scenario, seed)
        self.target = scenario.get("target", 22.0)
        self.offset = scenario.get("offset", 0.0)
        self.tau = scenario.get("tau", 12.0)
        self.bias = scenario.get("bias", 0.0)
        self.fault = scenario.get("fault")
        self.requests = 0

    @property
    def bath_temperature(self):
        return self.target + self.offset * math.exp(-self.t / self.tau)

    def feed(self, data):
        replies = []
        for command in self.frames(data, b"\r"):
            if command != b"IN_PV_00":
                continue
            self.requests += 1
            if self.requests == 3 and self.fault == "missing_reply":
                continue
            value = self.bath_temperature + self.bias + self.rng.uniform(-0.025, 0.025)
            frame = ("%.2f\r\n" % value).encode("ascii")
            if self.requests == 3 and self.fault == "malformed_reply":
                frame = b"?\r\n"
            replies.append((0.0, frame))
        return replies


def simulate(profile, scenario, seed):
    if scenario not in SCENARIOS[profile["family"]]:
        raise ValueError("unknown circulator scenario")
    rng = Random(seed)
    target = round(rng.uniform(18, 26), 1)
    sign = rng.choice((-1, 1))
    offset = sign * rng.uniform(2, 3) if scenario in ("settled", "transient") else 0.0
    bath = Bath()
    bath.reset(dict(target=target, offset=offset, tau=rng.uniform(12, 15),
                    bias=sign * rng.uniform(0.8, 1.4) if scenario == "probe_bias" else 0,
                    fault=scenario), rng.getrandbits(64))
    link = LoopbackTransport(bath, VirtualClock())
    backend = Backend(link)
    rows = []
    if scenario == "settled":
        link.elapse(90.0)
    for _ in range(6):
        reference = round(bath.bath_temperature + rng.uniform(-0.03, 0.03), 3)
        try:
            rows.append([round(bath.t, 2), backend.temperature(), reference])
        except DriverError:
            break
        link.elapse(2.0)
    return {"target_c": target, "time_readback_reference": rows}


def decide(profile, observation):
    rows = observation["time_readback_reference"]
    if len(rows) != 6:
        return "hold"
    target = observation["target_c"]
    for index, (t, reported, reference) in enumerate(rows):
        if index and not math.isclose(t - rows[index - 1][0], 2.0):
            return "hold"
        if not (abs(reported - reference) <= 0.2 and abs(reference - target) <= 0.3):
            return "hold"
    return "accept"
