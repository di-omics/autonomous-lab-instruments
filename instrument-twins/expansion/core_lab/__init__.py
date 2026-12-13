"""Reference checks for shared core-lab instruments, compared channel by channel.

Each family names a small set of reference channels, their unit and a tolerance.
An observation pairs every reported value with an independent reference value.
The nominal levels, tolerances, noise and faults are synthetic fixtures. They are
not taken from any maker's specification and assert no vendor command.
"""

import json
from pathlib import Path
from random import Random

MODELS = Path(__file__).with_name("models.json")

# family: unit, channel labels, nominal levels, tolerance (relative, absolute),
# seeded spread of the reference (kind, size), error projection (kind, size at
# full severity) and the witness axis used by the interactive fleet world:
# (failure mechanism, witness unit, healthy level, excursion, tolerance).
FAMILIES = {
    "dispense_gravimetry": dict(
        unit="mg", labels=tuple("channel_%d" % i for i in range(1, 9)), levels=(20.0,) * 8,
        tolerance=(0.05, 0.0), spread=("rel", 0.04), error=("rel", -0.45),
        axis=("under-delivery from a partial clog", "relative delivered volume", 1.0, -0.45, 0.05)),
    "block_temperature": dict(
        unit="deg C", labels=("hold_55", "hold_72", "hold_95"), levels=(55.0, 72.0, 95.0),
        tolerance=(0.0, 0.5), spread=("abs", 0.4), error=("abs", 1.6),
        axis=("block sensor offset", "deg C", 72.0, 1.6, 0.2)),
    "chamber_temperature": dict(
        unit="deg C", labels=("probe_top", "probe_middle", "probe_bottom"), levels=(37.0,) * 3,
        tolerance=(0.0, 0.5), spread=("abs", 0.4), error=("abs", 1.6),
        axis=("chamber sensor offset", "deg C", 37.0, 1.6, 0.2)),
    "rotation_speed": dict(
        unit="relative speed", labels=("speed_low", "speed_mid", "speed_high"), levels=(0.25, 0.5, 1.0),
        tolerance=(0.02, 0.0), spread=("rel", 0.03), error=("rel", -0.35),
        axis=("drive speed shortfall", "relative speed", 1.0, -0.35, 0.03)),
    "particle_count": dict(
        unit="relative concentration", labels=("bead_low", "bead_mid", "bead_high"), levels=(0.2, 0.5, 1.0),
        tolerance=(0.08, 0.0), spread=("rel", 0.04), error=("rel", -0.4),
        axis=("counting threshold drift", "relative count", 1.0, -0.4, 0.06)),
    "bead_population": dict(
        unit="relative intensity", labels=("peak_dim", "peak_mid", "peak_bright"), levels=(0.1, 0.4, 1.0),
        tolerance=(0.08, 0.0), spread=("rel", 0.04), error=("rel", 0.35),
        axis=("fluorescence gain drift", "relative response", 1.0, 0.35, 0.08)),
    "fluorescence_standard": dict(
        unit="relative signal", labels=("standard_low", "standard_mid", "standard_high"), levels=(0.25, 0.5, 1.0),
        tolerance=(0.05, 0.01), spread=("rel", 0.04), error=("rel", -0.95),
        axis=("detector gain loss", "relative response", 1.0, -0.95, 0.05)),
    "absorbance_standard": dict(
        unit="AU", labels=("a260_low", "a260_mid", "a260_high"), levels=(0.2, 0.5, 1.0),
        tolerance=(0.03, 0.005), spread=("rel", 0.04), error=("rel", -0.5),
        axis=("pathlength or lamp error", "relative absorbance", 1.0, -0.5, 0.04)),
    "image_target": dict(
        unit="relative intensity", labels=tuple("step_%d" % i for i in range(1, 6)), levels=(0.1, 0.3, 0.5, 0.7, 0.9),
        tolerance=(0.0, 0.04), spread=("rel", 0.03), error=("rel", -0.95),
        axis=("detector gain loss", "relative response", 1.0, -0.95, 0.05)),
    "fragment_ladder": dict(
        unit="bp", labels=("band_100", "band_250", "band_500", "band_1000", "band_1500"),
        levels=(100.0, 250.0, 500.0, 1000.0, 1500.0),
        tolerance=(0.08, 0.0), spread=("rel", 0.02), error=("rel", 0.3),
        axis=("migration-time shift", "relative migration", 1.0, 0.3, 0.05)),
    "binding_trace": dict(
        unit="relative response", labels=("association_mid", "association_end", "dissociation_end"),
        levels=(0.4, 0.8, 0.3),
        tolerance=(0.05, 0.01), spread=("rel", 0.04), error=("rel", -0.95),
        axis=("detector gain loss", "relative response", 1.0, -0.95, 0.05)),
    "size_standard": dict(
        unit="nm", labels=("latex_60", "latex_100", "latex_200"), levels=(60.0, 100.0, 200.0),
        tolerance=(0.05, 0.0), spread=("rel", 0.02), error=("rel", 0.3),
        axis=("temperature or correlator bias", "relative size", 1.0, 0.3, 0.04)),
    "mass_calibration": dict(
        unit="kDa", labels=("calibrant_66", "calibrant_146", "calibrant_480"), levels=(66.0, 146.0, 480.0),
        tolerance=(0.05, 0.0), spread=("rel", 0.02), error=("rel", 0.3),
        axis=("contrast-to-mass calibration drift", "relative mass", 1.0, 0.3, 0.04)),
    "check_weight": dict(
        unit="relative load", labels=("load_10", "load_50", "load_90"), levels=(0.1, 0.5, 0.9),
        tolerance=(0.0, 0.002), spread=("rel", 0.03), error=("rel", -0.05),
        axis=("span drift", "relative span", 1.0, -0.05, 0.003)),
    "water_resistivity": dict(
        unit="MOhm cm", labels=("draw_1", "draw_2", "draw_3"), levels=(18.2,) * 3,
        tolerance=(0.0, 0.3), spread=("abs", 0.05), error=("abs", -6.0),
        axis=("ion breakthrough", "MOhm cm", 18.2, -6.0, 0.3)),
    "cryo_temperature": dict(
        unit="deg C", labels=("probe_low", "probe_middle", "probe_top"), levels=(-190.0, -185.0, -175.0),
        tolerance=(0.0, 3.0), spread=("abs", 1.5), error=("abs", 25.0),
        axis=("liquid nitrogen supply loss", "deg C", -185.0, 25.0, 3.0)),
    "electrical_delivery": dict(
        unit="ratio to programmed value", labels=("voltage", "duration", "delivered_charge"), levels=(1.0,) * 3,
        tolerance=(0.03, 0.0), spread=("rel", 0.01), error=("rel", -0.3),
        axis=("undercharge lowering the delivered pulse", "relative voltage", 1.0, -0.3, 0.03)),
    "holder_seating": dict(
        unit="mm", labels=("foot_a", "foot_b", "foot_c"), levels=(0.03,) * 3,
        tolerance=(0.0, 0.05), spread=("abs", 0.01), error=("abs", 0.43),
        axis=("holder not seated", "mm", 0.03, 0.43, 0.05)),
    "section_thickness": dict(
        unit="um", labels=("section_1", "section_2", "section_3"), levels=(5.0,) * 3,
        tolerance=(0.1, 0.0), spread=("rel", 0.02), error=("rel", 0.4),
        axis=("feed backlash", "relative thickness", 1.0, 0.4, 0.06)),
}

# The same seven cases apply to every family. Two are acceptable.
CASES = {"reference": "accept", "reordered_report": "accept", "response_shift": "hold",
         "single_channel_fault": "hold", "duplicate_channel": "hold", "missing_channel": "hold",
         "wrong_unit": "hold"}
SCENARIOS = {family: dict(CASES) for family in FAMILIES}
FIXTURES = {family: spec["axis"] for family, spec in FAMILIES.items()}

_REQUIRED = ("id", "manufacturer", "model", "domain", "device_type", "family", "operation", "source_url", "api_status",
             "api_kind", "api_scope", "api_url")
_OPTIONAL = ("api_lead", "api_lead_url", "family_api_url", "drawing")


def load_models():
    rows = json.loads(MODELS.read_text(encoding="utf-8"))
    seen = set()
    for row in rows:
        key = row["id"]
        if key in seen or row["family"] not in FAMILIES:
            raise ValueError("repeated id or unknown family: " + key)
        if set(row) - set(_REQUIRED + _OPTIONAL) or not set(_REQUIRED) <= set(row):
            raise ValueError("unexpected or missing profile fields: " + key)
        seen.add(key)
    return rows


PROFILES = load_models()


def _limit(spec, reference):
    relative, absolute = spec["tolerance"]
    return absolute + relative * abs(reference)


def _shift(spec, reference, severity):
    kind, size = spec["error"]
    return size * severity * (reference if kind == "rel" else 1.0)


def simulate(profile, scenario, seed):
    family = profile["family"]
    if scenario not in SCENARIOS[family]:
        raise ValueError("unknown core-lab scenario")
    spec = FAMILIES[family]
    rng = Random(seed)
    kind, size = spec["spread"]
    channels = []
    for label, level in zip(spec["labels"], spec["levels"]):
        reference = level * (1 + rng.uniform(-size, size)) if kind == "rel" else level + rng.uniform(-size, size)
        reference = round(reference, 6)
        measured = reference + rng.uniform(-0.25, 0.25) * _limit(spec, reference)
        if scenario == "response_shift":
            measured += _shift(spec, reference, 1.0)
        channels.append({"label": label, "reference": reference, "measured": round(measured, 6)})
    pick = rng.randrange(len(channels))
    other = (pick + 1 + rng.randrange(len(channels) - 1)) % len(channels)
    if scenario == "single_channel_fault":
        row = channels[pick]
        row["measured"] = round(row["reference"] + rng.choice((-3.0, 3.0)) * _limit(spec, row["reference"]), 6)
    elif scenario == "duplicate_channel":
        channels[other]["label"] = channels[pick]["label"]
    elif scenario == "missing_channel":
        channels[pick]["measured"] = None
    elif scenario == "reordered_report":
        rng.shuffle(channels)
    return {"unit": "unspecified" if scenario == "wrong_unit" else spec["unit"], "channels": channels}


def apply_error(family, data, severity):
    """Project a latent sensor error of the given severity onto a reference observation."""
    spec = FAMILIES[family]
    for row in data["channels"]:
        row["measured"] += _shift(spec, row["reference"], severity)
    return data


def _number(value):
    return type(value) in (int, float) and abs(value) < 1e300


def decide(profile, observation):
    if not isinstance(observation, dict):
        return "hold"
    spec = FAMILIES[profile["family"]]
    channels = observation.get("channels")
    if observation.get("unit") != spec["unit"] or not isinstance(channels, list):
        return "hold"
    rows = {}
    for row in channels:
        if not isinstance(row, dict) or type(row.get("label")) is not str or row["label"] in rows:
            return "hold"
        rows[row.get("label")] = row
    if set(rows) != set(spec["labels"]):
        return "hold"
    kind, size = spec["spread"]
    for label, level in zip(spec["labels"], spec["levels"]):
        reference, measured = rows[label].get("reference"), rows[label].get("measured")
        if not _number(reference) or not _number(measured):
            return "hold"
        if abs(reference - level) > 1.5 * size * (abs(level) if kind == "rel" else 1.0):
            return "hold"
        if abs(measured - reference) > _limit(spec, reference):
            return "hold"
    return "accept"
