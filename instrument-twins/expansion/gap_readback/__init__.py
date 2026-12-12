"""One hall record covering two VIOS sizes with the same read-only wire protocol."""

import random
from functools import reduce
from operator import xor

from core.errors import DriverError
from .heracell import Backend


SOURCE = (
    "https://www.ous-research.no/regenerative/docs/"
    "Heracell-VIOS-CO2-Incubator-User-Manual-50144132-A-EN.pdf#page=170"
)
MODEL = "thermo-fisher-scientific-heracell-vios-160i-250i"
FAMILY = "heracell_temperature_readback"
PROFILES = [{
    "id": MODEL, "hall_id": MODEL, "manufacturer": "Thermo Fisher Scientific",
    "model": "Heracell VIOS 160i / 250i", "family": FAMILY,
    "operation": "Read setpoint, actual and device-reference temperature in one USB virtual COM query",
    "source_url": SOURCE, "api_status": "documented", "api_kind": "instrument_control",
    "api_url": SOURCE, "api_scope": "Read-only ASCII parameter 2010 on the inverted-XOR protocol documented in 2015.",
    "local_adapter": "expansion.gap_readback.heracell.Backend.temperatures",
    "local_adapter_scope": "Exact-model, single-query wire driver exercised against synthetic serial responses.",
}]
SCENARIOS = {FAMILY: {
    "on_target": "accept", "small_offset": "accept", "off_target": "hold", "wrong_setpoint": "hold",
    "corrupt_checksum": "hold", "unsupported_parameter": "hold", "truncated_reply": "hold",
    "wrong_address": "hold",
}}


class FixturePort:
    """One exchange on a synthetic virtual COM port with pySerial's byte interface."""

    timeout = write_timeout = 0.5
    in_waiting = 0

    def __init__(self, reply):
        self.reply = reply
        self.written = b""

    def write(self, payload):
        if self.written or payload != b"?:2010:00::c3\r":
            raise ValueError("Unexpected virtual COM request")
        self.written = payload
        return len(payload)

    def read_until(self, expected, size):
        if not self.written:
            raise ValueError("No query issued")
        return self.reply[:size].partition(expected)[0] + (expected if expected in self.reply[:size] else b"")


def simulate(profile, scenario, seed):
    if scenario not in SCENARIOS[profile["family"]]:
        raise ValueError(f"Unknown scenario {scenario!r}")
    rng = random.Random(seed)
    # An empty-chamber instrument fixture, with an externally specified target.
    target = rng.randint(22, 30)
    setpoint = target + (1 if scenario == "wrong_setpoint" else 0)
    offset = {"small_offset": 0.22, "off_target": 1.2}.get(scenario, 0)
    actual = target + offset + rng.uniform(-0.05, 0.05)
    reference = target + rng.uniform(-0.15, 0.15)
    address = "2020" if scenario == "wrong_address" else "2010"
    payload = f"{setpoint:+07.2f};{actual:+07.2f};{reference:+07.2f}"
    if scenario == "unsupported_parameter":
        payload = "?1"
    body = f"!:{address}:{len(payload):02x}:{payload}:".encode("ascii")
    check = reduce(xor, body, 0xff)
    if scenario == "corrupt_checksum":
        check ^= 1
    reply = body + f"{check:02x}\r".encode("ascii")
    if scenario == "truncated_reply":
        reply = reply[:-4]
    try:
        return {"target_c": target, "readback": Backend(FixturePort(reply)).temperatures()}
    except DriverError as exc:
        return {"target_c": target, "error": type(exc).__name__}


def decide(profile, observation):
    if not isinstance(observation, dict) or "error" in observation:
        return "hold"
    result = observation.get("readback")
    if not isinstance(result, dict):
        return "hold"
    target = observation.get("target_c")
    actual = result.get("actual_c")
    setpoint = result.get("setpoint_c")
    reference = result.get("device_reference_c")
    if any(type(x) not in (int, float) or not -1000 < x < 1000 for x in (target, setpoint, actual, reference)):
        return "hold"
    return "accept" if abs(target - setpoint) <= 0.01 and abs(target - actual) <= 0.30 else "hold"
