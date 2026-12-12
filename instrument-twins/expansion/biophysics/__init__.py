"""Offline readback drivers for synthetic positive-control measurements."""

import math
import random
from statistics import mean

from .profiles import PROFILES


def _cases(accepted, held):
    return dict.fromkeys(accepted, "accept") | dict.fromkeys(held, "hold")


_BINDING = _cases(
    ["reference_control", "offset_reference_control"],
    ["reference_drift", "weak_control", "no_dissociation", "short_read"],
)
SCENARIOS = {
    "spr": dict(_BINDING),
    "bli": dict(_BINDING),
    "itc": _cases(["reference_control", "opposite_polarity"],
                  ["missing_pulse", "rising_pulse_area", "baseline_walk", "short_read"]),
    "biomolecular_dsc": _cases(["reference_control", "sloping_blank"],
                  ["peak_shift", "secondary_transition", "weak_control", "short_read"]),
    "nanodsf": _cases(["reference_control", "common_brightness_loss"],
                      ["peak_shift", "dark_detector", "flat_ratio", "short_read"]),
}

POINTS = 64
CHANNELS = {
    "spr": ("response", "blank"),
    "bli": ("response", "blank"),
    "itc": ("power",),
    "biomolecular_dsc": ("heat_capacity", "blank"),
    "nanodsf": ("f330", "f350"),
}


def _binding(family, scenario, rng):
    amplitude = rng.uniform(0.78, 1.08)
    rise = rng.uniform(5.0, 8.0)
    decay = rng.uniform(12.0, 23.0)
    base = rng.uniform(-0.15, 0.15)
    if scenario == "offset_reference_control":
        base += rng.uniform(0.3, 0.6)
    if scenario == "weak_control":
        amplitude *= 0.15

    peak = amplitude * (1 - math.exp(-24 / rise))
    response, blank = [], []
    for i in range(POINTS):
        if i < 12:
            signal = 0.0
        elif i < 36:
            signal = amplitude * (1 - math.exp(-(i - 11) / rise))
        elif scenario == "no_dissociation":
            signal = peak
        else:
            signal = peak * math.exp(-(i - 35) / decay)
        # An SPR bulk shift, or mild BLI tip equilibration, appears on both
        # sequentially acquired traces. Excessive blank drift fails QC even
        # if subtraction happens to recover an otherwise plausible waveform.
        if family == "spr":
            common = 0.11 if 12 <= i < 36 else 0.0
        else:
            common = 0.055 * math.exp(-i / 7.0)
        drift = (0.65 if scenario == "reference_drift" else 0.018) * i / (POINTS - 1)
        response.append(base + signal + common + drift + rng.uniform(-0.008, 0.008))
        blank.append(base + common + drift + rng.uniform(-0.008, 0.008))
    return {"response": response, "blank": blank}


def _itc(scenario, rng):
    amplitude = rng.uniform(0.84, 1.15)
    direction = 1 if scenario == "opposite_polarity" else -1
    baseline = rng.uniform(-0.1, 0.1)
    power = [baseline + rng.uniform(-0.005, 0.005) for _ in range(POINTS)]
    # Four reference pulses, each with a fast onset and exponential recovery.
    for n, start in enumerate((8, 22, 36, 50)):
        area_scale = 0.72 ** n
        if scenario == "missing_pulse" and n == 2:
            area_scale = 0.0
        if scenario == "rising_pulse_area":
            area_scale = 0.55 + n * 0.22
        for i in range(start, POINTS):
            power[i] += direction * amplitude * area_scale * math.exp(-(i - start) / 2.2)
    if scenario == "baseline_walk":
        power = [value + 0.6 * i / (POINTS - 1) for i, value in enumerate(power)]
    return {"power": power}


def _dsc(scenario, rng):
    center = rng.uniform(28, 34) + (14 if scenario == "peak_shift" else 0)
    width = rng.uniform(4.0, 5.2)
    amplitude = 0.14 if scenario == "weak_control" else rng.uniform(0.80, 1.12)
    slope = 0.45 if scenario == "sloping_blank" else rng.uniform(0.01, 0.06)
    blank, sample = [], []
    for i in range(POINTS):
        base = 0.11 + slope * i / (POINTS - 1)
        peak = amplitude * math.exp(-0.5 * ((i - center) / width) ** 2)
        if scenario == "secondary_transition":
            peak += 0.55 * math.exp(-0.5 * ((i - 50) / 2.8) ** 2)
        sample.append(base + peak + rng.uniform(-0.008, 0.008))
        blank.append(base + rng.uniform(-0.008, 0.008))
    return {"heat_capacity": sample, "blank": blank}


def _nanodsf(scenario, rng):
    midpoint = rng.uniform(28, 34) + (15 if scenario == "peak_shift" else 0)
    width = rng.uniform(2.8, 3.8)
    initial = rng.uniform(0.70, 0.76)
    brightness = rng.uniform(0.80, 1.18)
    short, long = [], []
    for i in range(POINTS):
        ratio = initial
        if scenario != "flat_ratio":
            ratio += 0.46 / (1 + math.exp(-(i - midpoint) / width))
        quench = (0.30 if scenario == "common_brightness_loss" else 0.08) * i / (POINTS - 1)
        intensity = brightness * (1 - quench)
        short.append(intensity + rng.uniform(-0.002, 0.002))
        long.append(intensity * ratio + rng.uniform(-0.002, 0.002))
    if scenario == "dark_detector":
        short = [0.001 * value for value in short]
    return {"f330": short, "f350": long}


def simulate(profile, scenario, seed):
    """Read a seeded synthetic control. Array indices are dimensionless samples."""
    family = profile["family"]
    if scenario not in SCENARIOS[family]:
        raise ValueError(f"Unknown {family} scenario: {scenario}")
    rng = random.Random(f"{profile['id']}/{seed}")
    if family in ("spr", "bli"):
        samples = _binding(family, scenario, rng)
    else:
        samples = {"itc": _itc, "biomolecular_dsc": _dsc, "nanodsf": _nanodsf}[family](scenario, rng)
    if scenario == "short_read":
        # Truncate one channel. Multiplexed reads can fail partially.
        first_channel = CHANNELS[family][0]
        samples[first_channel] = samples[first_channel][:rng.randint(38, 56)]
    return {
        "model_id": profile["id"],
        "position": rng.randint(1, profile["read_positions"]),
        "samples": samples,
    }


def _binding_pass(samples):
    blank = samples["blank"]
    corrected = [raw - bg for raw, bg in zip(samples["response"], blank)]
    zero = mean(corrected[:10])
    rise = mean(corrected[32:36]) - zero
    tail = mean(corrected[-4:]) - zero
    # Compare quiet regions on the blank so SPR introduction/removal
    # transients and BLI startup equilibration are tolerated.
    drift = mean(blank[-5:]) - mean(blank[6:11])
    return abs(drift) < 0.14 and abs(zero) < 0.12 and 0.55 < rise < 1.2 and 0.04 < tail / rise < 0.55


def _itc_pass(samples):
    power = samples["power"]
    if abs(mean(power[:6]) - mean(power[-3:])) > 0.13:
        return False
    # Subtract the quiet local baseline and integrate equal windows. Both
    # polarity conventions are supported, but all pulses must agree.
    areas = []
    for start in (8, 22, 36, 50):
        before = mean(power[start - 3:start])
        areas.append(sum(value - before for value in power[start:start + 8]))
    if abs(areas[0]) < 1.6 or any(a * areas[0] <= 0 for a in areas):
        return False
    return all(0.53 < current / previous < 0.90 for previous, current in zip(areas, areas[1:]))


def _dsc_pass(samples):
    excess = [raw - bg for raw, bg in zip(samples["heat_capacity"], samples["blank"])]
    peak_index = max(range(POINTS), key=excess.__getitem__)
    return (25 <= peak_index <= 37 and 0.65 < excess[peak_index] < 1.3
            and max(excess[:16] + excess[46:]) < 0.19)


def _nanodsf_pass(samples):
    short, long = samples["f330"], samples["f350"]
    if min(short + long) <= 0.1:
        return False
    ratio = [b / a for a, b in zip(short, long)]
    start, end = mean(ratio[:5]), mean(ratio[-5:])
    if not 0.33 < end - start < 0.62:
        return False
    center = (start + end) / 2
    crossing = min(range(POINTS), key=lambda i: abs(ratio[i] - center))
    return 25 <= crossing <= 37


def decide(profile, observation):
    """Score only the returned trace and its read address."""
    if not isinstance(observation, dict) or observation.get("model_id") != profile["id"]:
        return "hold"
    position = observation.get("position")
    if type(position) is not int or not 1 <= position <= profile["read_positions"]:
        return "hold"
    samples = observation.get("samples")
    family = profile["family"]
    if not isinstance(samples, dict):
        return "hold"
    for channel in CHANNELS[family]:
        data = samples.get(channel)
        if not isinstance(data, list) or len(data) != POINTS:
            return "hold"
        if any(type(x) not in (int, float) or not -1e6 < x < 1e6 for x in data):
            return "hold"
    scorer = {"spr": _binding_pass, "bli": _binding_pass, "itc": _itc_pass,
              "biomolecular_dsc": _dsc_pass, "nanodsf": _nanodsf_pass}[family]
    return "accept" if scorer(samples) else "hold"
