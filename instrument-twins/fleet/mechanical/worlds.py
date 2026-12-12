"""Stateful offline reference fixtures. No transport or instrument commands."""

from copy import deepcopy
import math
from random import Random


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


class Fixture:
    """Time advances only on an explicit virtual tick; inspection has no side effects."""

    def __init__(self, instrument_id, family, seed, scenario):
        self.instrument_id = instrument_id
        self.family = family
        self.rng = Random(f"{instrument_id}|{seed}")
        self.run_id = "%016x" % self.rng.getrandbits(64)
        self.tick = 0
        self.fault = scenario == "persistent"
        self.setup(scenario)

    def step(self, action):
        if action not in ("observe", "inspect", "advance"):
            raise ValueError("unknown fixture action")
        if action == "advance":
            self.advance()
            self.tick += 1
        obs = {"instrument_id": self.instrument_id, "run_id": self.run_id, "tick": self.tick,
               "action": action, "request": deepcopy(self.request)}
        if action == "inspect":
            obs["fixture"] = self.inspect()
        else:
            obs["indicator"] = self.indicator()
        return obs


class Mass(Fixture):
    """A metered inert portion obeys conservation between source, receiver and waste."""

    def setup(self, scenario):
        self.portion = self.rng.uniform(0.4, 0.85)
        self.request = {"portion": round(self.portion, 6)}
        self.delivered = self.portion if scenario == "nominal" else self.portion * 0.13
        self.misdirected = 0.0
        self.balance_offset = self.rng.uniform(-0.002, 0.002)

    def advance(self):
        remaining = self.portion - self.delivered - self.misdirected
        if self.family == "washer" and self.fault:
            # Part of the inert tracer remains in a stagnant pocket.
            remaining = max(0.0, remaining - self.portion * 0.27)
        leak = remaining * 0.24 if self.fault and self.family != "washer" else 0.0
        self.misdirected += leak
        self.delivered += remaining - leak

    def indicator(self):
        return {"metered_request": self.request["portion"]}

    def inspect(self):
        remain = self.portion - self.delivered - self.misdirected
        if self.family == "washer":
            return {"remaining_tracer": round(remain + self.balance_offset, 6),
                    "captured_in_drain": round(self.delivered - self.balance_offset, 6)}
        return {"weighed_receiver": round(self.delivered + self.balance_offset, 6),
                "spill_collector": round(self.misdirected, 6),
                "remaining_charge": round(remain - self.balance_offset, 6)}

    @staticmethod
    def agrees(family, request, evidence):
        target = request["portion"]
        if not number(target) or not 0.4 - 1e-6 <= target <= 0.85 + 1e-6:
            return False
        if family == "washer":
            a, b = evidence["remaining_tracer"], evidence["captured_in_drain"]
            return all(map(number, (a, b))) and abs(a) <= .01 and abs(b-target) <= .01
        a, b, c = (evidence[k] for k in ("weighed_receiver", "spill_collector", "remaining_charge"))
        return all(map(number, (a, b, c))) and abs(a-target) <= .01 and abs(b) <= .01 and abs(c) <= .01


# Unit intervals, relaxation constants and tolerances are fixture assumptions.
# The operation uses a single mounted test load, accessible fiducial or probe.
# Speed and pressure are normalized to the requested reference operating point,
# so no model's RPM, pressure or allowed travel is inferred from another model.
CHANNELS = {
    "centrifuge": ("encoder_speed_ratio", "tach_speed_ratio", "inertia", 1.0, .025),
    "shaker": ("requested_frequency_ratio", "strobe_frequency_ratio", "inertia", 1.0, .035),
    "stir": ("shaft_speed_ratio", "optical_speed_ratio", "inertia", 1.0, .035),
    "bath": ("bath_setting_c", "external_fluid_probe_c", "thermal", 24.0, .35),
    "heater": ("block_setting_c", "external_contact_probe_c", "thermal", 24.0, .35),
    "chamber": ("chamber_setting_c", "external_air_probe_c", "thermal", 25.0, .35),
    "pressure": ("requested_pressure_ratio", "test_port_pressure_ratio", "compress", 1.0, .03),
    "vacuum": ("requested_pressure_ratio", "test_port_pressure_ratio", "compress", -1.0, .03),
    "rail": ("encoder_offset_mm", "fiducial_offset_mm", "linear", 8.0, .25),
    "arm": ("tool_offset_mm", "tool_target_offset_mm", "linear", 5.0, .2),
    "dock": ("docking_offset_mm", "external_docking_offset_mm", "linear", 4.0, .2),
    "z_axis": ("vertical_offset_mm", "gauge_offset_mm", "linear", 3.0, .12),
    "magnet_lift": ("lift_offset_mm", "magnet_carriage_offset_mm", "linear", 2.0, .12),
    "gripper": ("jaw_opening_mm", "jaw_gauge_mm", "linear", 5.0, .15),
    "tilt": ("requested_angle_deg", "inclinometer_deg", "linear", 6.0, .25),
    "passive_alignment": ("fixture_offset_mm", "external_seating_offset_mm", "linear", 0, .15),
}


class Scalar(Fixture):
    def setup(self, scenario):
        self.report, self.sensor, self.response, base, self.tol = CHANNELS[self.family]
        self.target = round(base + self.rng.uniform(-.7, .7) * self.tol, 5)
        self.request = {"reference": self.target}
        self.error = self.rng.choice((-1, 1)) * self.rng.uniform(5, 7) * self.tol
        self.value = self.target if scenario == "nominal" else self.target + self.error
        self.probe_offset = self.rng.uniform(-.10, .10) * self.tol
        self.retained = self.rng.uniform(.045, .085)
        self.velocity = 0.0

    def advance(self):
        # Constant load, equilibrium offset, or mechanical obstruction under fault.
        equilibrium = self.target + (self.error * .72 if self.fault else 0.0)
        delta = equilibrium - self.value
        if self.response == "linear":
            stroke = self.tol * 8
            self.value += min(stroke, max(-stroke, delta))
        elif self.response == "inertia":
            # Damped approach with a small fraction of the preceding angular increment.
            self.velocity = self.velocity * .025 + delta * (1 - self.retained)
            self.value += self.velocity
        elif self.response == "compress":
            # Constant chamber volume, first-order progression over one service interval.
            self.value = equilibrium + (self.value - equilibrium) * self.retained ** 2
        else:
            # Integrated lumped probe temperature after one virtual settling interval.
            self.value = equilibrium + (self.value - equilibrium) * self.retained

    def indicator(self):
        return {self.report: self.target}

    def inspect(self):
        return {self.sensor: round(self.value + self.probe_offset, 5)}

    @staticmethod
    def agrees(family, request, evidence):
        _, sensor, _, _, tol = CHANNELS[family]
        value, target = evidence[sensor], request["reference"]
        return number(value) and number(target) and abs(value-target) <= tol


class Indexed(Fixture):
    """An identification pattern is attached to a carrier, rack, slot or mark."""

    def setup(self, scenario):
        prefix = {"store":"carrier", "stack":"plate", "chip_carousel":"slot",
                  "slot_bus":"reference module", "barcode":"tag", "print_label":"print"}[self.family]
        self.applied = f"{prefix}-{self.rng.randrange(100000, 999999)}"
        self.neighbor = self.applied + "-B"
        self.request = {"expected_token": self.applied}
        self.actual = self.applied if scenario == "nominal" else None
        self.at_source = self.actual is None

    def advance(self):
        self.actual = self.neighbor if self.fault else self.applied
        self.at_source = self.fault

    def indicator(self):
        if self.family == "barcode":
            return {"scanner_decode": self.actual}
        return {"requested_token": self.applied}

    def inspect(self):
        if self.family == "barcode":
            return {"physical_tag": self.applied, "reader_output": self.actual}
        if self.family == "print_label":
            return {"scanned_applied_label": self.actual}
        if self.family == "slot_bus":
            return {"returned_fixture_tag": self.actual}
        if self.family == "chip_carousel":
            return {"tag_at_selected_station": self.actual}
        return {"inspected_destination_tag": self.actual, "requested_carrier_at_origin": self.at_source}

    @staticmethod
    def agrees(family, request, evidence):
        tag = request["expected_token"]
        if not isinstance(tag, str) or not tag:
            return False
        if family == "barcode":
            return evidence["physical_tag"] == tag and evidence["reader_output"] == tag
        if family == "print_label":
            return evidence["scanned_applied_label"] == tag
        if family == "slot_bus":
            return evidence["returned_fixture_tag"] == tag
        if family == "chip_carousel":
            return evidence["tag_at_selected_station"] == tag
        return evidence["inspected_destination_tag"] == tag and evidence["requested_carrier_at_origin"] is False


class Closure(Fixture):
    """Four witness positions around a single dummy rim, cap or lid edge."""

    def setup(self, scenario):
        self.closed = self.family in ("seal", "recap")
        self.request = {"requested_contact": self.closed}
        self.stuck = self.rng.randrange(4)
        self.contacts = [self.closed if scenario == "nominal" else not self.closed for _ in range(4)]

    def advance(self):
        self.contacts = [not self.closed if self.fault and i == self.stuck else self.closed for i in range(4)]

    def indicator(self):
        return {"requested_contact": self.closed}

    def inspect(self):
        return {"edge_witnesses": self.contacts.copy()}

    @staticmethod
    def agrees(family, request, evidence):
        expected = family in ("seal", "recap")
        values = evidence["edge_witnesses"]
        return (request["requested_contact"] is expected and isinstance(values, list) and len(values) == 4
                and all(v is expected for v in values))
