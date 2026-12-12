"""QC on synthetic absorbance exports, independent of vendor file and transport formats."""

import math
import random

from .profiles import PROFILES


FAMILY = "plate_absorbance_qc"
SCENARIOS = {FAMILY: {
    "reference_plate": "accept",
    "shuffled_export": "accept",
    "small_optical_offset": "accept",
    "rotated_plate": "hold",
    "two_wells_swapped": "hold",
    "edge_bias": "hold",
    "uniform_bias": "hold",
    "cached_run": "hold",
    "predates_request": "hold",
    "missing_well": "hold",
    "wrong_wavelength": "hold",
    "wrong_plate": "hold",
}}

# A synthetic, asymmetric A1..H12 map. Every adjacent optical-density level
# differs by more than twice the per-well tolerance. No sample material is modeled.
REFERENCE = {
    f"{chr(65 + row)}{col + 1}": round(.09 + ((37 * (12 * row + col) + 11) % 96) * .0115, 5)
    for row in range(8) for col in range(12)
}
WELLS = tuple(REFERENCE)
PLATE = "sim-reference-96-A"
WAVELENGTH = 450
WELL_TOLERANCE = .004
AVERAGE_TOLERANCE = .0025


def simulate(profile, scenario, seed):
    """Generate a frozen virtual request and its independently scored synthetic export."""
    if scenario not in SCENARIOS[FAMILY]:
        raise ValueError(f"unknown plate reader case {scenario!r}")
    rng = random.Random(seed)
    token = f"sim-{rng.getrandbits(64):016x}"
    start = rng.randint(2000, 1000000)
    request = {"id": token, "instrument": profile["id"], "plate": PLATE, "wavelength_nm": WAVELENGTH,
               "start_tick": start, "review_tick": start + 200}
    source_wells = list(WELLS)
    if scenario == "rotated_plate":
        source_wells.reverse()  # Row-major index 95-i corresponds to a 180 degree plate rotation.
    elif scenario == "two_wells_swapped":
        a, b = rng.sample(range(96), 2)
        source_wells[a], source_wells[b] = source_wells[b], source_wells[a]

    rows = []
    for well, source in zip(WELLS, source_wells):
        incident = rng.randint(58000, 64000)
        dark = rng.randint(28, 42)
        offset = .0011 if scenario == "small_optical_offset" else 0
        if scenario == "uniform_bias":
            offset = .0032  # Most individual wells remain inside their tolerance.
        elif scenario == "edge_bias" and well.startswith("H"):
            offset = .027
        intensity = incident * 10 ** -(REFERENCE[source] + offset)
        counts = round(dark + intensity * rng.uniform(.999, 1.001))
        od = -math.log10((counts - dark) / incident)
        rows.append([well, round(od, 5)])
    if scenario == "shuffled_export":
        rng.shuffle(rows)
    elif scenario == "missing_well":
        rows.pop(rng.randrange(96))

    result = {
        "request_id": "cached-" + token if scenario == "cached_run" else token,
        "instrument": profile["id"], "plate": "sim-reference-96-B" if scenario == "wrong_plate" else PLATE,
        "wavelength_nm": 405 if scenario == "wrong_wavelength" else WAVELENGTH, "unit": "OD",
        "capture_tick": start - 1 if scenario == "predates_request" else start + rng.randint(15, 115),
        "readings": rows,
    }
    return {"request": request, "result": result}


def decide(profile, observation):
    if not isinstance(observation, dict):
        return "hold"
    request, result = observation.get("request"), observation.get("result")
    if not isinstance(request, dict) or not isinstance(result, dict):
        return "hold"
    token = request.get("id")
    if not isinstance(token, str) or not token.strip() or token != result.get("request_id"):
        return "hold"
    expected = {"instrument": profile["id"], "plate": PLATE, "wavelength_nm": WAVELENGTH}
    if any(request.get(k) != v or result.get(k) != v for k, v in expected.items()) or result.get("unit") != "OD":
        return "hold"
    ticks = (request.get("start_tick"), result.get("capture_tick"), request.get("review_tick"))
    if not all(type(t) is int for t in ticks) or not (ticks[0] <= ticks[1] <= ticks[2]):
        return "hold"

    rows = result.get("readings")
    if not isinstance(rows, list) or len(rows) != len(REFERENCE):
        return "hold"
    errors = {}
    for row in rows:
        if not isinstance(row, list) or len(row) != 2:
            return "hold"
        well, od = row
        if not isinstance(well, str) or well not in REFERENCE or well in errors:
            return "hold"
        if type(od) not in (int, float) or not (0 <= od <= 5):
            return "hold"
        errors[well] = od - REFERENCE[well]
    if max(abs(e) for e in errors.values()) > WELL_TOLERANCE:
        return "hold"
    return "accept" if abs(math.fsum(errors.values()) / len(errors)) <= AVERAGE_TOLERANCE else "hold"
