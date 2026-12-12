"""Offline image QC on synthetic reference targets. Pixel values are arbitrary 8-bit intensities."""

import math
import random
from statistics import median

from .profiles import MULTI_VIEW, PROFILES

SIDE = 12
SCENARIOS = {
    "light_sheet_stack": {
        "resolved_grid": "accept", "dim_resolved_grid": "accept", "stripe_shadow": "hold",
        "focus_loss": "hold", "missing_plane": "hold",
    },
    "planar_optical_image": {
        "reference_spot": "accept", "raised_dark_current": "accept", "detector_clipping": "hold",
        "off_center_spot": "hold", "weak_spot": "hold",
    },
    "ultrasound_cine": {
        "stationary_echo": "accept", "small_displacement": "accept", "cine_jump": "hold",
        "line_dropout": "hold", "repeated_tick": "hold",
    },
    "brightfield_time_lapse": {
        "stationary_disk": "accept", "changing_radius": "accept", "field_drift": "hold",
        "diffuse_edge": "hold", "missing_timepoint": "hold",
    },
}


def _frame(rng, intensity):
    return [
        [max(0, min(255, round(intensity(x, y) + rng.uniform(-2, 2)))) for x in range(SIDE)]
        for y in range(SIDE)
    ]


def _grid(profile, scenario, rng):
    views = 2 if profile["id"] in MULTI_VIEW else 1
    observations = []
    for view in range(views):
        frames = []
        for z in range(5):
            if scenario == "missing_plane" and z == 2 and view == views - 1:
                continue
            gain = rng.uniform(.84, 1.12) * (1 - .035 * z)
            if scenario == "dim_resolved_grid":
                gain *= .65

            def intensity(x, y):
                modulation = 38
                if scenario == "focus_loss" and z == 2 and view == views - 1:
                    modulation = 2
                # Focus contrast at the reference pattern's spatial frequency.
                signal = 115 + modulation * (1 if (x + y + view) % 2 else -1)
                if scenario == "stripe_shadow" and 3 <= x <= 5 and z == 2 and view == views - 1:
                    signal *= .18
                return 8 + gain * signal

            frames.append({"z": z, "pixels": _frame(rng, intensity)})
        observations.append(frames)
    return {"views": observations}


def _spot(profile, scenario, rng):
    background = rng.uniform(55, 70) if scenario == "raised_dark_current" else rng.uniform(7, 16)
    dark = _frame(rng, lambda x, y: background)
    cx = rng.uniform(5, 6) if scenario != "off_center_spot" else rng.uniform(1.3, 2)
    cy = rng.uniform(5, 6)
    width = rng.uniform(1.15, 1.45)
    amplitude = rng.uniform(85, 135)
    if scenario == "detector_clipping":
        amplitude = 520
    elif scenario == "weak_spot":
        amplitude = 8

    def irradiance(x, y):
        return background + amplitude * math.exp(-((x - cx)**2 + (y - cy)**2) / (2 * width**2))

    return {"dark": dark, "signal": _frame(rng, irradiance)}


def _cine(profile, scenario, rng):
    echo_depth = rng.randint(3, 5)
    clock = rng.randint(0, 100)
    frames = []
    for t in range(4):
        shift = int(t > 1 and scenario == "small_displacement")
        if scenario == "cine_jump" and t == 2:
            shift = 4
        tick = clock + (t - int(t == 2 and scenario == "repeated_tick")) * 10

        def echo(x, y):
            # A speckled background with a bright curved reflector and depth attenuation.
            background = rng.uniform(10, 30) * (1 - .025 * y)
            if scenario == "line_dropout" and t == 2 and 3 <= x < 8:
                return background
            ridge = echo_depth + shift + int(4 <= x < 8)
            return background + (rng.uniform(85, 125) if y == ridge else 0)

        frames.append({"tick": tick, "pixels": _frame(rng, echo)})
    return {"frames": frames}


def _time_lapse(profile, scenario, rng):
    clock = rng.randint(0, 100)
    base_x, cy = rng.uniform(5.2, 5.8), rng.uniform(5.2, 5.8)
    series = []
    for t in range(4):
        if scenario == "missing_timepoint" and t == 2:
            continue
        radius = 2.4 + (t * .23 if scenario == "changing_radius" else 0)
        cx = base_x + (3.2 if t == 2 and scenario == "field_drift" else 0)

        def transmission(x, y):
            distance = math.hypot(x - cx, y - cy)
            if t == 2 and scenario == "diffuse_edge":
                # A broad point-spread function converts the disk into a shallow dip.
                sigma = radius * 1.5
                return 170 - 96 * radius**2 / (2 * sigma**2) * math.exp(-distance**2 / (2 * sigma**2))
            coverage = max(0, min(1, radius + .5 - distance))
            return 170 - 96 * coverage

        series.append({"tick": clock + t * 10, "pixels": _frame(rng, transmission)})
    return {"frames": series}


_GENERATE = {
    "light_sheet_stack": _grid, "planar_optical_image": _spot,
    "ultrasound_cine": _cine, "brightfield_time_lapse": _time_lapse,
}


def simulate(profile, scenario, seed):
    family = profile["family"]
    if scenario not in SCENARIOS[family]:
        raise ValueError(f"unknown {family} scenario {scenario!r}")
    return _GENERATE[family](profile, scenario, random.Random(seed))


def _valid_frame(frame):
    return isinstance(frame, list) and len(frame) == SIDE and all(
        isinstance(row, list) and len(row) == SIDE and all(
            type(v) is int and 0 <= v <= 255 for v in row
        ) for row in frame
    )


def _valid_series(series, axis, count, step):
    if not isinstance(series, list) or len(series) != count:
        return False
    if not all(isinstance(f, dict) and type(f.get(axis)) is int and _valid_frame(f.get("pixels")) for f in series):
        return False
    return all(b[axis] - a[axis] == step for a, b in zip(series, series[1:]))


def _check_grid(profile, observation):
    views = observation.get("views")
    expected = 2 if profile["id"] in MULTI_VIEW else 1
    if not isinstance(views, list) or len(views) != expected:
        return False
    for view in views:
        if not _valid_series(view, "z", 5, 1) or view[0]["z"] != 0:
            return False
        for plane in view:
            grid = plane["pixels"]
            columns = [sum(col) for col in zip(*grid)]
            edge = sum(abs(a - b) for row in grid for a, b in zip(row, row[1:])) / (SIDE * (SIDE - 1))
            if edge < 25 or min(columns) < .60 * max(columns):
                return False
    return True


def _check_spot(profile, observation):
    signal, dark = observation.get("signal"), observation.get("dark")
    if not _valid_frame(signal) or not _valid_frame(dark):
        return False
    if any(v == 255 for frame in (signal, dark) for row in frame for v in row):
        return False
    # Suppress independent read noise before computing the intensity centroid.
    net = [[max(0, a - b - 5) for a, b in zip(raw, offset)] for raw, offset in zip(signal, dark)]
    mass = sum(map(sum, net))
    if mass < 200 or max(map(max, net)) < 38:
        return False
    x = sum(i * sum(col) for i, col in enumerate(zip(*net))) / mass
    y = sum(i * sum(row) for i, row in enumerate(net)) / mass
    return 3.5 <= x <= 7.5 and 3.5 <= y <= 7.5


def _check_cine(profile, observation):
    series = observation.get("frames")
    if not _valid_series(series, "tick", 4, 10):
        return False
    depths = []
    for frame in series:
        columns = list(zip(*frame["pixels"]))
        returns = [col.index(max(col)) for col in columns if max(col) - median(col) >= 52]
        if len(returns) < 10:
            return False
        depths.append(median(returns))
    return all(abs(b - a) <= 1 for a, b in zip(depths, depths[1:]))


def _check_time_lapse(profile, observation):
    series = observation.get("frames")
    if not _valid_series(series, "tick", 4, 10):
        return False
    for frame in series:
        grid = frame["pixels"]
        background = median(grid[0] + grid[-1])
        core = [(x, y) for y, row in enumerate(grid) for x, v in enumerate(row) if background - v >= 45]
        if len(core) < 9:
            return False
        centroid = [sum(coords) / len(core) for coords in zip(*core)]
        if any(abs(c - (SIDE - 1) / 2) > 1.5 for c in centroid):
            return False
    return True


_CHECK = {
    "light_sheet_stack": _check_grid, "planar_optical_image": _check_spot,
    "ultrasound_cine": _check_cine, "brightfield_time_lapse": _check_time_lapse,
}


def decide(profile, observation):
    if isinstance(observation, dict) and _CHECK[profile["family"]](profile, observation):
        return "accept"
    return "hold"
