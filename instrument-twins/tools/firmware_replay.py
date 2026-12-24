"""Automatic compatibility selection in a simulated PTC Tempo 384 identity session only."""

from dataclasses import asdict, dataclass
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import ProtocolError, TransportTimeout
from drivers.readbacks import binding_for
from drivers.readbacks.tempo_identity import HALL_ID, MODEL
from tests.test_tempo_identity import fixture


@dataclass(frozen=True)
class Profile:
    device_version: str
    automation_api: str


# Illustrative fixture pins, with one allowed forward change. Never imply vendor support.
START = Profile("1.2.0", "1.0.0")
PATCH = Profile("1.2.1", "1.0.0")
TRANSITIONS = frozenset({(START, PATCH)})
CONTROLS = ("match", "wrong_unit", "wrong_model", "missing_version", "missing_api", "timeout")


def probe(profile, fault="match"):
    """Run the registered adapter against a new mock for every observation."""
    handle, args = fixture(HALL_ID, fault=(fault == "wrong_unit"))
    response = handle.get.return_value
    body = json.loads(response.content)
    dev = body["device"]
    dev["ver"] = profile.device_version
    dev["details"]["automationAPI"] = profile.automation_api
    if fault == "wrong_model":
        dev["model"] = "other"
    elif fault == "missing_version":
        del dev["ver"]
    elif fault == "missing_api":
        del dev["details"]["automationAPI"]
    elif fault == "timeout":
        handle.get.side_effect = TimeoutError
    elif fault not in ("match", "wrong_unit"):
        raise ValueError("unknown simulated fault")
    response.content = json.dumps(body).encode()
    try:
        answer = binding_for(HALL_ID).operation(handle, **args)
    finally:
        handle.get.assert_called_once_with("/tempo", follow_redirects=False, timeout=5.0)
    if (answer.get("hall_id") != HALL_ID or answer.get("model") != MODEL
            or answer.get("hardware_verified") is not False or answer.get("serial_match") is not True):
        raise ProtocolError("identity contract changed")
    return Profile(answer["device_version"], answer["automation_api"])


def checks(profile):
    passed = []
    for case in CONTROLS:
        try:
            observed = probe(profile, case)
        except TransportTimeout:
            ok = case == "timeout"
        except ProtocolError:
            ok = case in ("wrong_unit", "wrong_model", "missing_version", "missing_api")
        else:
            ok = case == "match" and profile == observed
        if ok:
            passed.append(case)
    return passed


class CompatibilityTwin:
    """Keep the last accepted pair across holds. Never rewrite the contract from a reply."""

    def __init__(self):
        self.active = None
        self.held = True

    def observe(self, profile, fault="match"):
        before = self.active
        self.held = True
        event = dict(previous=asdict(before) if before else None, observed=None, checks=[])
        try:
            fresh = probe(profile, fault)
        except (ProtocolError, TransportTimeout):
            reason = "identity_unconfirmed"
        else:
            event["observed"] = asdict(fresh)
            event["checks"] = checks(fresh)
            if tuple(event["checks"]) != CONTROLS:
                reason = "regression_failed"
            elif before is None and fresh != START:
                reason = "initial_pin_mismatch"
            elif before is not None and fresh != before and (before, fresh) not in TRANSITIONS:
                reason = "unreviewed_change"
            else:
                reason = "profile_updated" if before and fresh != before else "profile_confirmed"
                self.active = fresh
                self.held = False
        return dict(event, reason=reason, held=self.held, active=asdict(self.active) if self.active else None)


def demo():
    twin = CompatibilityTwin()
    stream = [(START, "match"), (PATCH, "match"), (Profile("1.2.2", "1.0.0"), "match"),
              (Profile("1.2.1", "1.1.0"), "match"), (START, "match"), (PATCH, "wrong_unit"),
              (PATCH, "match")]
    return dict(evidence="synthetic", hardware_runs=0, software_installs=0, hardware_verified=False,
                hall_id=HALL_ID, model=MODEL, events=[twin.observe(p, fault) for p, fault in stream])


if __name__ == "__main__":
    print(json.dumps(demo(), indent=2))
