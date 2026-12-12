"""Organ-chip electrical reference and home-cage optical target simulations.

Both generate fixture telemetry in a canonical schema. The readouts represent
electronics and sensing only. All tolerances and noise distributions are synthetic.
"""

import math
from random import Random

IMPEDANCE = "barrier_resistance_reference"
TRACK = "activity_frame_reference"
SYSTEMS = (
    ("mimetas-organoteer", "MIMETAS", "OrganoTEER", IMPEDANCE,
     "https://www.mimetas.com/organoteer"),
    ("world-precision-instruments-evom-auto", "World Precision Instruments", "EVOM Auto", IMPEDANCE,
     "https://wpiinc.com/pages/auto-teer"),
    ("world-precision-instruments-rems-autosampler", "World Precision Instruments", "REMS AutoSampler", IMPEDANCE,
     "https://wpiinc.com/products/sys-rems-automated-teer-measurement-system"),
    ("tse-systems-phenomaster-ng", "TSE Systems", "PhenoMaster NG with ActiMot3", TRACK,
     "https://www.tse-systems.com/activity-frames/"),
    ("columbus-instruments-clams-cn", "Columbus Instruments", "CLAMS-CN with Opto-M4", TRACK,
     "https://www.columbusinstruments.com/downloads/files/CLAMS-CN%20Hardware%20Manual%20v1.02.pdf#page=65"),
    ("columbus-instruments-opto-varimex-5", "Columbus Instruments", "Opto-Varimex-5 Auto Track", TRACK,
     "https://www.colinst.com/products/opto-varimex-5-with-auto-track"),
    ("san-diego-instruments-pas-hc", "San Diego Instruments", "PAS-HC", TRACK,
     "https://sandiegoinstruments.com/wp-content/uploads/2018/08/PAS-Home-Cage-DataSheet.pdf"),
)
SCENARIOS = {
    IMPEDANCE: {"nominal": "accept", "background_offset": "accept", "channel_swap": "hold",
                "gain_shift": "hold", "blank_drift": "hold", "open_channel": "hold"},
    TRACK: {"nominal": "accept", "timing_jitter": "accept", "axis_swap": "hold",
            "missed_detection": "hold", "stuck_coordinate": "hold", "clock_drift": "hold"},
}
PROFILES = [
    dict(id=key, manufacturer=maker, model=model, family=family, source_url=url,
         operation=("Compare addressed resistance readings to virtual blank and reference loads"
                    if family == IMPEDANCE else "Compare tracking coordinates to a virtual moving target"),
         api_status="unverified", api_url="", api_scope="Exact-model external API remains unverified.")
    for key, maker, model, family, url in SYSTEMS
]


def _electrical(scenario, rng):
    loads = [220, 390, 680, 1000]
    rng.shuffle(loads)
    background = rng.uniform(70, 85) if scenario == "background_offset" else rng.uniform(17, 24)
    readings = []
    for i, load in enumerate(loads):
        background_after = background + (30 if scenario == "blank_drift" else 0)
        measured = loads[(i+1) % len(loads)] if scenario == "channel_swap" else load
        gain = 1.2 if scenario == "gain_shift" else 1.0
        reading = round(background + gain * measured + rng.uniform(-2, 2), 2)
        readings.append(dict(channel=i, nominal_ohm=load, blank_before=round(background, 2),
                             blank_after=round(background_after + rng.uniform(-1, 1), 2),
                             measured_ohm=None if i == 2 and scenario == "open_channel" else reading))
    return {"loads": readings}


def _tracking(scenario, rng):
    # A short non-symmetric path stays inside the common 4 x 4 virtual grid.
    trajectory = [(0, 0), (1, 0), (2, 0), (3, 0), (3, 1), (3, 2), (2, 2)]
    if rng.choice((True, False)):
        trajectory.reverse()
    reference = []
    detected = []
    t = rng.uniform(0, 1)
    for x, y in trajectory:
        t += rng.uniform(0.8, 1.2)
        reference.append([round(t, 3), x, y])
    for i, (t, x, y) in enumerate(reference):
        if i == 3 and scenario == "missed_detection":
            continue
        if scenario == "axis_swap":
            x, y = y, x
        if scenario == "stuck_coordinate":
            x = 1
        jitter = 0.06 if scenario == "timing_jitter" else 0.015
        measured_t = t + rng.uniform(-jitter, jitter) + (0.1 * i if scenario == "clock_drift" else 0)
        detected.append([round(measured_t, 3), x, y])
    return {"encoder_reference": reference, "detected": detected}


def simulate(profile, scenario, seed):
    family = profile["family"]
    if scenario not in SCENARIOS[family]:
        raise ValueError("unknown reference fixture scenario")
    generator = _electrical if family == IMPEDANCE else _tracking
    return generator(scenario, Random(seed))


def decide(profile, obs):
    if profile["family"] == IMPEDANCE:
        loads = obs.get("loads", [])
        if len(loads) != 4 or {r["channel"] for r in loads} != {0, 1, 2, 3}:
            return "hold"
        for row in loads:
            before, after, value = row["blank_before"], row["blank_after"], row["measured_ohm"]
            if value is None or not abs(before - after) <= 4:
                return "hold"
            corrected = value - (before + after) / 2
            if not math.isclose(corrected, row["nominal_ohm"], rel_tol=0.035):
                return "hold"
    else:
        ref, detected = obs.get("encoder_reference", []), obs.get("detected", [])
        if len(ref) != 7 or len(detected) != len(ref):
            return "hold"
        for (t, x, y), (observed_t, observed_x, observed_y) in zip(ref, detected):
            if (x, y) != (observed_x, observed_y) or not abs(t - observed_t) <= 0.09:
                return "hold"
    return "accept"
