"""Interactive reference acquisitions for the individually indexed additions."""

import copy
import math
import random

from expansion import core_lab
from expansion.bench import registry

# The reference input and physical units come from the earlier synthetic fixture.
# Each axis below is an additional diagnostic, with wholly assumed error and lag.
# (failure mechanism, witness unit, healthy reference level, excursion, tolerance)
GAIN = ("detector gain loss", "relative response", 1.0, -0.95, 0.05)
TEMP = ("sensor offset", "deg C", 22.0, 1.6, 0.2)
CLOCK = ("timestamp lag", "s", 1.0, 0.65, 0.09)
BEAD = ("fluorescence gain drift", "relative response", 1.0, 0.35, 0.08)
OHM = ("resistance gain drift", "relative response", 1.0, 0.25, 0.04)
FIXTURES = dict.fromkeys((
    "optical_spectrum", "dsc", "tga", "potentiostat", "rheometer", "lc_chromatogram",
    "spr", "bli", "itc", "biomolecular_dsc", "nanodsf", "light_sheet_stack",
    "planar_optical_image", "ultrasound_cine", "brightfield_time_lapse"), GAIN)
FIXTURES.update(circulator_reference_probe=TEMP, activity_frame_reference=CLOCK,
                cytometer_bead_reference=BEAD, barrier_resistance_reference=OHM)
FIXTURES.update(core_lab.FIXTURES)

_ENTRIES = {k: (p, mod) for k, (p, mod) in registry().items() if not p.get("hall_id")}
PROFILES = {
    key: {"family": p["family"], "operation": p["operation"], "source_url": p["source_url"],
          "assumption": "Family reference acquisition with first-order settling or sustained " +
                        FIXTURES[p["family"]][0] + ". Sensor scale, time step and limits are synthetic."}
    for key, (p, _) in _ENTRIES.items()
}


def _signal_frame(frame, factor):
    level = sum(map(sum, frame)) / sum(map(len, frame))
    return [[round(level + factor * (pixel - level)) for pixel in row] for row in frame]


def _apply_error(family, data, severity):
    """Project the current latent sensor error into a copy of a full reference acquisition."""
    if family in core_lab.FAMILIES:
        return core_lab.apply_error(family, data, severity)
    gain = 1 - 0.95 * severity
    if "points" in data:
        for point in data["points"]:
            point[1] *= gain
    elif "samples" in data:
        samples = data["samples"]
        channel = {"spr": "response", "bli": "response", "itc": "power",
                   "biomolecular_dsc": "heat_capacity", "nanodsf": "f350"}[family]
        baseline = samples.get("blank", [0] * len(samples[channel]))
        samples[channel] = [base + (v - base) * gain for base, v in zip(baseline, samples[channel])]
    elif family == "light_sheet_stack":
        for view in data["views"]:
            for plane in view:
                plane["pixels"] = _signal_frame(plane["pixels"], gain)
    elif family == "planar_optical_image":
        for i, row in enumerate(data["signal"]):
            for j, v in enumerate(row):
                dark = data["dark"][i][j]
                row[j] = round(dark + gain * (v - dark))
    elif family in ("ultrasound_cine", "brightfield_time_lapse"):
        for frame in data["frames"]:
            frame["pixels"] = _signal_frame(frame["pixels"], gain)
    elif family == "circulator_reference_probe":
        for row in data["time_readback_reference"]:
            row[1] += TEMP[3] * severity
    elif family == "activity_frame_reference":
        for row in data["detected"]:
            row[0] += CLOCK[3] * severity
    elif family == "barrier_resistance_reference":
        for row in data["loads"]:
            row["measured_ohm"] += OHM[3] * severity * row["nominal_ohm"]
    elif family == "cytometer_bead_reference":
        data["intensities"] = [v * (1 + BEAD[3] * severity) for v in data["intensities"]]
    else:
        raise ValueError("unmapped sensor: " + family)
    return data


class ReferenceWorld:
    def __init__(self, key, seed, scenario):
        if scenario not in ("nominal", "transient", "persistent"):
            raise ValueError("invalid reference scenario")
        self.key = key
        self.profile, pkg = _ENTRIES[key]
        self.family = self.profile["family"]
        rng = random.Random(seed)
        self.run_id = "%016x" % rng.getrandbits(64)
        self.severity = 0.0 if scenario == "nominal" else rng.uniform(0.9, 1.0)
        self.floor = self.severity if scenario == "persistent" else 0.0
        self.rate = rng.uniform(5.8, 6.4)
        _, self.unit, self.assigned, self.excursion, tol = FIXTURES[self.family]
        self.witness = self.assigned + rng.uniform(-0.04, 0.04) * tol
        self.offset = rng.uniform(-0.04, 0.04) * tol
        self.tick = 0
        reference_case = next(s for s, verdict in pkg.SCENARIOS[self.family].items() if verdict == "accept")
        self.reference_data = pkg.simulate(self.profile, reference_case, seed)

    def step(self, action):
        if action not in ("observe", "advance", "inspect"):
            raise ValueError("unknown simulation action: " + str(action))
        if action == "advance":
            self.tick += 1
            self.severity = self.floor + (self.severity - self.floor) * math.exp(-self.rate)
        obs = dict(instrument_id=self.key, run_id=self.run_id, tick=self.tick, unit=self.unit, action=action)
        if action == "inspect":
            obs["fixture_reading"] = self.witness
        else:
            obs["calibration_readback"] = self.assigned + self.offset + self.excursion * self.severity
            obs["acquisition"] = _apply_error(self.family, copy.deepcopy(self.reference_data), self.severity)
        return obs


def make_world(instrument_id, seed, scenario):
    return ReferenceWorld(instrument_id, seed, scenario)


def decide(instrument_id, observations):
    """Use the latest matched instrument read and independent fixture inspection."""
    if not observations or observations[-1].get("action") != "inspect":
        return "hold"
    fixture = observations[-1]
    measured = next((o for o in reversed(observations) if "acquisition" in o), {})
    profile, package = _ENTRIES[instrument_id]
    _, unit, _, _, tolerance = FIXTURES[profile["family"]]
    if (measured.get("instrument_id") != instrument_id or fixture.get("instrument_id") != instrument_id
            or measured.get("unit") != unit or fixture.get("unit") != unit
            or measured.get("tick") != fixture.get("tick") or measured.get("run_id") != fixture.get("run_id")):
        return "hold"
    try:
        if not abs(measured["calibration_readback"] - fixture["fixture_reading"]) <= tolerance:
            return "hold"
        return package.decide(profile, measured["acquisition"])
    except (AttributeError, KeyError, TypeError, ValueError, IndexError, ArithmeticError):
        return "hold"
