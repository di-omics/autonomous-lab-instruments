"""Seeded reference-acquisition fixtures for six families of analytical instruments."""

import math
import random
from statistics import mean

from .catalog import PROFILES


# Axes belong to the synthetic reference fixture, independent of instrument
# ranges and native detector grids. No instrument parameters are sent anywhere.
AXIS = {
    "optical_spectrum": ("wavelength_nm", "signal_au", tuple(range(485, 516))),
    "dsc": ("temperature_C", "heat_flow_mW", tuple(range(55, 86))),
    "tga": ("temperature_C", "mass_mg", tuple(range(25, 66))),
    "potentiostat": ("potential_mV", "current_uA", tuple(range(-100, 101, 10))),
    "rheometer": ("shear_rate_per_s", "shear_stress_Pa", (1, 2, 5, 10, 20, 50)),
    "lc_chromatogram": ("time_s", "detector_au", tuple(range(81))),
}

FAULTS = {
    "optical_spectrum": ("shifted_line", "attenuation", "clipped_line"),
    "dsc": ("shifted_transition", "weak_transition", "baseline_drift"),
    "tga": ("wrong_step_size", "shifted_step", "mass_rebound"),
    "potentiostat": ("open_circuit", "gain_error", "current_offset"),
    "rheometer": ("apparent_slip", "stress_bias", "wrong_viscosity"),
    "lc_chromatogram": ("retention_shift", "unresolved_pair", "missing_second_peak"),
}

SCENARIOS = {
    family: {
        "nominal": "accept", "reference_variation": "accept",
        **{fault: "hold" for fault in faults},
        "missing_sample": "hold", "wrong_source": "hold",
    }
    for family, faults in FAULTS.items()
}


def _gaussian(x, center, width):
    return math.exp(-0.5 * ((x - center) / width) ** 2)


def _optical(x, scenario, gain):
    center = 505 if scenario == "shifted_line" else 500
    if scenario == "attenuation":
        gain *= 0.3
    signal = 0.07 + gain * _gaussian(x, center, 1.5)
    return min(0.73, signal) if scenario == "clipped_line" else signal


def _dsc(x, scenario, gain):
    center = 75 if scenario == "shifted_transition" else 70
    drift = (x - 55) * 0.018 if scenario == "baseline_drift" else 0
    if scenario == "weak_transition":
        gain *= 0.4
    return 0.1 + drift + gain * _gaussian(x, center, 2)


def _tga(x, scenario, gain):
    center = 50 if scenario == "shifted_step" else 45
    loss = (0.9 if scenario == "wrong_step_size" else 2) * gain
    mass = 10 - loss / (1 + math.exp(-(x - center) / 2))
    if scenario == "mass_rebound":
        mass += 0.65 * _gaussian(x, 56, 1.3)
    return mass


def _potentiostat(x, scenario, gain):
    # 10 kohm reference; mV / kohm = uA.
    if scenario == "open_circuit":
        return 0
    offset = 1.2 if scenario == "current_offset" else 0
    resistance = 14 if scenario == "gain_error" else 10
    return offset + x * gain / resistance


def _rheometer(x, scenario, gain):
    # Newtonian fixture of 0.5 Pa.s.
    viscosity = 0.7 if scenario == "wrong_viscosity" else 0.5
    if scenario == "apparent_slip":
        viscosity *= x ** -0.15
    offset = 0.15 if scenario == "stress_bias" else 0
    return x * viscosity * gain + offset


def _lc(x, scenario, gain):
    shift = 6 if scenario == "retention_shift" else 0
    width = 9 if scenario == "unresolved_pair" else 2.4
    second = 0 if scenario == "missing_second_peak" else 0.8
    return 0.1 + gain * (_gaussian(x, 30 + shift, width) + second * _gaussian(x, 50 + shift, width))


GENERATORS = {
    "optical_spectrum": _optical, "dsc": _dsc, "tga": _tga, "potentiostat": _potentiostat,
    "rheometer": _rheometer, "lc_chromatogram": _lc,
}


def simulate(profile, scenario, seed):
    family = profile["family"]
    if scenario not in SCENARIOS[family]:
        raise ValueError(f"Unknown {family} scenario {scenario!r}")
    rng = random.Random(f"{profile['id']}:{scenario}:{seed}")
    x_unit, y_unit, x = AXIS[family]
    gain = rng.uniform(0.985, 1.015)
    if scenario == "reference_variation":
        gain *= 0.965
    points = [[t, round(GENERATORS[family](t, scenario, gain) + rng.uniform(-0.002, 0.002), 6)]
              for t in x]
    if scenario == "missing_sample":
        del points[rng.randrange(len(points))]
    return {
        "source_id": "unmatched-instrument" if scenario == "wrong_source" else profile["id"],
        "x_unit": x_unit, "y_unit": y_unit, "points": points,
    }


def _peak_qc(x, y, family):
    baseline = mean(y[:3] + y[-3:])
    above = [v - baseline for v in y]
    peak_x = x[above.index(max(above))]
    if family == "optical_spectrum":
        # Centroid threshold alone can accept a clipped spectrum.
        plateau = sum(v >= 0.98 * max(above) for v in above)
        return 499 <= peak_x <= 501 and 0.85 <= max(above) <= 1.15 and plateau == 1
    if family == "dsc":
        drift = abs(mean(y[-3:]) - mean(y[:3]))
        # The fixture grid is uniform at 1 C; this is mW.C, not enthalpy.
        area = sum((a + b) / 2 for a, b in zip(above, above[1:]))
        return 69 <= peak_x <= 71 and drift <= 0.08 and 4.2 <= area <= 5.8
    # A resolved pair has both peaks in their reference windows and a valley
    # below the weaker peak. Absorbance or TIC response uses normalized units.
    first = max(range(20, 40), key=above.__getitem__)
    second = max(range(41, 61), key=above.__getitem__)
    return (28 <= first <= 32 and 48 <= second <= 52 and 0.85 <= above[first] <= 1.15
            and 0.65 <= above[second] <= 0.95 and min(above[first:second]) <= 0.2 * above[second])


def _value_qc(family, x, y):
    if family == "tga":
        start, end = mean(y[:3]), mean(y[-3:])
        midpoint = (start + end) / 2
        mid_x = x[min(range(len(x)), key=lambda i: abs(y[i] - midpoint))]
        rebound = max(b - a for a, b in zip(y, y[1:]))
        return (9.9 <= start <= 10.1 and 1.8 <= start - end <= 2.2
                and 44 <= mid_x <= 46 and rebound < 0.08)
    if family == "potentiostat":
        return max(abs(current - voltage / 10) for voltage, current in zip(x, y)) <= 0.65
    if family == "rheometer":
        return all(0.46 <= stress / rate <= 0.54 for rate, stress in zip(x, y))
    return _peak_qc(x, y, family)


def decide(profile, observation):
    """Evaluate the fixed synthetic reference contract using observable samples only."""
    family = profile["family"]
    x_unit, y_unit, x = AXIS[family]
    if not isinstance(observation, dict) or observation.get("source_id") != profile["id"]:
        return "hold"
    if (observation.get("x_unit"), observation.get("y_unit")) != (x_unit, y_unit):
        return "hold"
    rows = observation.get("points")
    if not isinstance(rows, list) or len(rows) != len(x):
        return "hold"
    y = []
    for row, expected_x in zip(rows, x):
        if not isinstance(row, (list, tuple)) or len(row) != 2:
            return "hold"
        actual_x, value = row
        if type(actual_x) not in (float, int) or actual_x != expected_x:
            return "hold"
        if type(value) not in (float, int) or not -1e12 < value < 1e12:
            return "hold"
        y.append(value)
    return "accept" if _value_qc(family, x, y) else "hold"
