"""Offline action-conditioned reference fixtures for instruments in the public hall."""

import hashlib
import math
import random

from core import LoopbackTransport, VirtualClock
from drivers.metrohm_899 import Backend as MetrohmBackend
from twins.metrohm_899 import TWIN as MetrohmTwin
from .catalog import FAMILIES, PROFILES


class ReferenceWorld:
    """Each read at the same tick is repeatable. Only advance changes fixture time."""

    def __init__(self, key, seed, scenario):
        self.key = key
        self.family = PROFILES[key]["family"]
        self.run = hashlib.sha256(f"{key}:{seed}".encode()).hexdigest()[:16]
        self.random = random.Random(int(self.run, 16))
        self.tick = 0
        self.fault = scenario
        initial_error = self.random.uniform(0.9, 1.1)
        self.offset = initial_error if scenario != "nominal" else 0.0
        self.setup()

    def setup(self):
        pass

    def step(self, action):
        if action == "advance":
            self.advance()
            self.tick += 1
        elif action not in ("observe", "inspect"):
            raise ValueError("Allowed reference actions: observe, advance, inspect")
        inspection = action == "inspect"
        return {
            "instrument": self.key, "run": self.run, "tick": self.tick,
            "kind": "reference" if inspection else "readback",
            "payload": self.reference() if inspection else self.readback(),
        }


# Each reference line has a resolved dominant and secondary feature. Each profile
# shares its family's nominal response; the seeded standard determines peak bins.
PEAKS = {
    "chromatogram": ("relative_time_bin", "detector_intensity", 1.05),
    "mass_spectrum": ("relative_mass_bin", "ion_intensity", 0.48),
    "electropherogram": ("relative_mobility_bin", "detector_intensity", 0.75),
    "nmr_reference": ("relative_frequency_bin", "resonance_magnitude", 0.82),
    "diffraction": ("relative_angle_bin", "diffracted_intensity", 0.65),
    "spectral_line": ("relative_spectral_bin", "relative_intensity", 0.90),
    "heat_flow": ("relative_time_bin", "relative_heat_flow", 1.15),
    "echo_reference": ("relative_depth_bin", "echo_envelope", 0.65),
}


class PeakWorld(ReferenceWorld):
    def setup(self):
        self.bins = [self.random.choice((6, 7)), self.random.choice((15, 16))]
        self.gain = self.random.uniform(0.85, 1.15)
        self.noise = [self.random.uniform(-0.008, 0.008) for _ in range(23)]

    def advance(self):
        # Axis-registration error decays as the instrument settles; a persistent
        # misregistration is held at its biased equilibrium by the fixture.
        equilibrium = 1.0 if self.fault == "persistent" else 0.0
        self.offset = equilibrium + (self.offset - equilibrium) * 0.035

    def reference(self):
        axis, unit, _ = PEAKS[self.family]
        return {"axis": axis, "signal": unit, "primary_bin": self.bins[0], "secondary_bin": self.bins[1]}

    def readback(self):
        axis, unit, width = PEAKS[self.family]
        shift = 3.0 * self.offset
        def peak(i, center):
            x = (i - center - shift) / width
            if self.family == "nmr_reference":
                return 1 / (1 + x*x)
            if self.family == "chromatogram" and x > 0:
                return math.exp(-0.85 * x)
            return math.exp(-0.5 * x*x)
        signal = [round(0.05 + self.noise[i] + self.gain * (peak(i, self.bins[0]) +
                        0.55 * peak(i, self.bins[1])), 5) for i in range(23)]
        return {"axis": axis, unit: signal}

    @staticmethod
    def passes(family, data, reference):
        axis, unit, _ = PEAKS[family]
        if data["axis"] != axis or reference["axis"] != axis or reference["signal"] != unit:
            return False
        signal = data[unit]
        if not _vector(signal, 23):
            return False
        first = max(range(13), key=signal.__getitem__)
        second = max(range(13, len(signal)), key=signal.__getitem__)
        floor = sum(signal[:3]) / 3
        return (first == reference["primary_bin"] and second == reference["secondary_bin"]
                and signal[first] - floor > 0.65 and signal[second] - floor > 0.30)


# Curves describe distinct measured quantities in normalized fixture units.
# The grader checks individual points against metrology references, including
# slope and sign where applicable, instead of decoding a simulator fault flag.
CURVES = {
    "idle_voltage_witness": ("zero_reference_voltage", (0., 0., 0.)),
    "idle_pressure_witness": ("differential_zero_pressure", (0., 0., 0.)),
    "surface_temperature": ("near_ambient_housing_witness", (0.47, 0.47, 0.47)),
    "absorbance_plate": ("optical_density", (0.12, 0.41, 0.74, 0.29, 0.92, 0.57)),
    "absorbance_check": ("optical_density", (0.10, 0.40, 0.80)),
    "emission_reference": ("emitted_intensity", (0.04, 0.31, 0.76, 0.96)),
    "electrical_reference": ("electrical_readout", (0.18, 0.50, 0.82)),
    "volume_witness": ("apparent_fill_fraction", (0.2, 0.5, 0.8)),
    "light_flux": ("photodiode_signal", (0.22, 0.60, 0.85)),
    "light_scatter": ("scattered_light", (0.05, 0.27, 0.61)),
    "optical_rotation": ("signed_rotation", (-0.60, 0.0, 0.60)),
    "range_reference": ("depth_steps", (0.20, 0.20, 0.65, 0.65, 0.40, 0.40)),
    "rheology": ("reference_rate_response", (0.10, 0.20, 0.40, 0.80)),
    "stability_optics": ("relative_optical_signal", (0.15, 0.17, 0.26, 0.50, 0.74, 0.83, 0.85)),
    "binding_reference": ("relative_sensor_response", (0.07, 0.07, 0.40, 0.65, 0.77, 0.60, 0.39, 0.20)),
    "correlation_decay": ("normalized_correlation", (1.0, 0.74, 0.55, 0.41, 0.30, 0.22, 0.16)),
    "flow_witness": ("integrated_collection_mass", (0.0, 0.2, 0.4, 0.6, 0.8)),
    "dispensed_mass": ("donor_loss_receiver_gain", (0.6, 0.6)),
    "evaporation_mass": ("retained_mass_fraction", (0.81, 0.68, 0.60)),
    "balance_reference": ("observed_mass", (0.52, 0.52, 0.52)),
    "thermal_reference": ("near_ambient_probe", (0.45, 0.45, 0.45)),
    "ambient_probe": ("ambient_temperature", (0.56, 0.56, 0.56)),
    "airflow_witness": ("anemometer_response", (0.46, 0.49, 0.47)),
    "density_reference": ("apparent_density", (0.61, 0.61, 0.61)),
    "vacuum_witness": ("residual_pressure", (0.43, 0.43, 0.43)),
    "rotation_witness": ("rotation_rate", (0.66, 0.66, 0.66)),
    "outlet_witness": ("indicator_brightness", (0.8, 0.8)),
    "cap_seating": ("external_gap_by_position", (0.03, 0.04, 0.03, 0.05)),
}


class ResponseWorld(ReferenceWorld):
    def setup(self):
        self.channel, levels = CURVES[self.family]
        calibration = self.random.uniform(0.88, 1.08)
        self.levels = [round(value * calibration, 6) for value in levels]
        self.noise = [self.random.uniform(-0.006, 0.006) for _ in levels]
        self.residual = self.random.uniform(0.04, 0.09)
        self.bias = self.random.choice((-1.0, 1.0))

    def advance(self):
        equilibrium = 1.0 if self.fault == "persistent" else 0.0
        self.offset = equilibrium + (self.offset - equilibrium) * self.residual

    def reference(self):
        return {"channel": self.channel, "certified_levels": self.levels[:], "unit": "normalized"}

    def readback(self):
        measured = []
        for i, reference in enumerate(self.levels):
            if self.family in ("cap_seating", "dispensed_mass"):
                bias = 0.24 * self.offset if i == 1 else 0.0
                if self.family == "dispensed_mass":
                    bias = -bias
            elif self.family in ("rotation_witness", "airflow_witness", "outlet_witness", "flow_witness"):
                bias = -0.55 * self.offset * reference
            elif self.family in ("binding_reference", "correlation_decay", "stability_optics"):
                bias = self.bias * 0.22 * self.offset * i / (len(self.levels) - 1)
            else:
                bias = 0.28 * self.bias * self.offset
            measured.append(round(reference + bias + self.noise[i], 5))
        return {"unit": "normalized", self.channel: measured}

    @staticmethod
    def passes(family, data, reference):
        channel, levels = CURVES[family]
        if reference["channel"] != channel or reference["unit"] != "normalized" or data["unit"] != "normalized":
            return False
        readings = data[channel]
        targets = reference["certified_levels"]
        return (_vector(readings, len(levels)) and _vector(targets, len(levels)) and
                all(abs(a-b) <= 0.055 for a, b in zip(readings, targets)))


class ImageWorld(ReferenceWorld):
    def setup(self):
        # A bright and a dim fiducial identify both position and orientation.
        self.marks = [(self.random.choice((1, 2)), 2), (5, self.random.choice((4, 5)))]
        self.background = self.random.randint(12, 19)

    def advance(self):
        if self.fault != "persistent":
            self.offset = max(0.0, self.offset - 1.15)

    def reference(self):
        return {"bright_xy": list(self.marks[0]), "dim_xy": list(self.marks[1]), "width": 9, "height": 8}

    def readback(self):
        pixels = [[self.background + (x + 3*y) % 3 for x in range(9)] for y in range(8)]
        for level, (x, y) in zip((160, 85), self.marks):
            pixels[y][x + round(2 * self.offset)] = level
        return {"pixels": pixels}

    @staticmethod
    def passes(family, data, ref):
        image = data["pixels"]
        if ref["height"] != 8 or ref["width"] != 9 or len(image) != 8 or any(not _vector(r, 9) for r in image):
            return False
        markers = sorted(((v, x, y) for y, row in enumerate(image) for x, v in enumerate(row)), reverse=True)
        a, b, noise = markers[:3]
        return (list(a[1:]) == ref["bright_xy"] and list(b[1:]) == ref["dim_xy"]
                and a[0]-b[0] >= 50 and b[0]-noise[0] >= 40)


class ParticleWorld(ReferenceWorld):
    def setup(self):
        self.targets = [self.random.uniform(0.19, 0.25), self.random.uniform(0.69, 0.76)]
        self.events = [self.targets[i % 2] + self.random.uniform(-0.022, 0.022) for i in range(32)]
        self.random.shuffle(self.events)
        self.buffered = 8 if self.offset else 32

    def advance(self):
        if self.fault != "persistent":
            self.buffered = min(self.buffered + 24, 32)

    def reference(self):
        return {"expected_events": 32, "relative_centroids": self.targets[:]}

    def readback(self):
        return {"relative_event_intensity": [round(x, 5) for x in self.events[:self.buffered]]}

    @staticmethod
    def passes(family, data, ref):
        events = data["relative_event_intensity"]
        if ref["expected_events"] != 32 or not _vector(events, 32) or not _vector(ref["relative_centroids"], 2):
            return False
        groups = ([e for e in events if e < 0.5], [e for e in events if e >= 0.5])
        return all(len(group) == 16 and abs(sum(group) / len(group)-center) < .035
                   for group, center in zip(groups, ref["relative_centroids"]))


class HolderWorld(ReferenceWorld):
    """Three external gauge feet measure the height and tilt of an empty fixture."""

    def setup(self):
        self.zero = [self.random.uniform(0.02, 0.05) for _ in range(3)]
        self.foot = self.random.randrange(3)
        self.gap = 0.43 if self.offset else 0.01

    def advance(self):
        # The reference carrier settles on three feet. A trapped obstruction
        # leaves one of the virtual feet above its verified nominal height.
        lower_stop = 0.26 if self.fault == "persistent" else 0.01
        self.gap = max(lower_stop, self.gap - 0.45)

    def reference(self):
        return {"gauge_zero": self.zero[:], "height_tolerance": 0.05}

    def readback(self):
        return {"relative_gauge_height": [round(x + (self.gap if i == self.foot else 0.0), 5)
                                          for i, x in enumerate(self.zero)]}

    @staticmethod
    def passes(family, data, ref):
        heights = data["relative_gauge_height"]
        zero = ref["gauge_zero"]
        return (_vector(heights, 3) and _vector(zero, 3) and ref["height_tolerance"] == 0.05
                and all(abs(h-z) <= 0.05 for h, z in zip(heights, zero)))


class MetrohmWorld(ReferenceWorld):
    def setup(self):
        self.twin = MetrohmTwin()
        status = {"nominal": "Ready", "transient": "Busy", "persistent": "Hold"}[self.fault]
        self.twin.reset({"state": status}, int(self.run, 16))
        self.backend = MetrohmBackend(LoopbackTransport(self.twin, VirtualClock()))

    def advance(self):
        if self.twin.state == "Busy":
            self.twin.state = "Ready"

    def reference(self):
        return {"fixture_state": "idle", "allowed_message": "0"}

    def readback(self):
        return self.backend.get_status()

    @staticmethod
    def passes(family, data, ref):
        return (ref["fixture_state"] == "idle" and data["state"] == "Ready"
                and ref["allowed_message"] == data["message"] == "0")


class HandoffWorld(ReferenceWorld):
    def setup(self):
        self.carrier = "empty-" + self.run[:7]
        self.travel_fraction = 0.25 if self.offset else 1.0

    def advance(self):
        # A jammed fixture reaches its stop before the destination witness.
        limit = 0.66 if self.fault == "persistent" else 1.0
        self.travel_fraction = min(limit, self.travel_fraction + 0.80)

    def reference(self):
        return {"carrier_on_manifest": self.carrier, "required_nest": "destination"}

    def readback(self):
        return {"origin_beam": self.travel_fraction < 0.15,
                "destination_beam": self.travel_fraction >= 0.99,
                "route_fraction": self.travel_fraction,
                "destination_label": self.carrier if self.travel_fraction >= 0.99 else None}

    @staticmethod
    def passes(family, data, ref):
        return (ref["required_nest"] == "destination" and data["origin_beam"] is False
                and data["destination_beam"] is True and data["route_fraction"] == 1.0
                and data["destination_label"] == ref["carrier_on_manifest"])


class BarcodeWorld(ReferenceWorld):
    def setup(self):
        self.tag = "ref-" + self.run[-7:]
        self.in_view = not bool(self.offset)

    def advance(self):
        if self.fault != "persistent":
            self.in_view = True

    def reference(self):
        return {"expected_identifier": self.tag}

    def readback(self):
        return {"decoded_barcode": self.tag if self.in_view else None}

    @staticmethod
    def passes(family, data, ref):
        return isinstance(ref["expected_identifier"], str) and data["decoded_barcode"] == ref["expected_identifier"]


class ArtifactWorld(ReferenceWorld):
    def setup(self):
        self.chunks = [f"tile-{i}:{self.run[-8:]}".encode() for i in range(4)]
        self.delivered = 2 if self.offset else 4

    def advance(self):
        limit = 3 if self.fault == "persistent" else 4
        self.delivered = min(self.delivered+2, limit)

    def reference(self):
        return {"manifest_sha256": hashlib.sha256(b"".join(self.chunks)).hexdigest(), "expected_chunks": 4}

    def readback(self):
        return {"received_chunks": [c.decode() for c in self.chunks[:self.delivered]]}

    @staticmethod
    def passes(family, data, ref):
        chunks = data["received_chunks"]
        if (ref["expected_chunks"] != 4 or not isinstance(chunks, list) or len(chunks) != 4
                or not all(isinstance(c, str) for c in chunks)):
            return False
        return hashlib.sha256("".join(chunks).encode()).hexdigest() == ref["manifest_sha256"]


def _vector(values, length):
    return (isinstance(values, list) and len(values) == length
            and all(type(v) in (int, float) and math.isfinite(v) for v in values))


ENGINES = {family: PeakWorld for family in PEAKS}
ENGINES.update({family: ResponseWorld for family in CURVES})
ENGINES.update({"empty_holder_alignment": HolderWorld, "read_status_899": MetrohmWorld,
                "carrier_transfer": HandoffWorld,
                "rack_barcode": BarcodeWorld, "export_identity": ArtifactWorld,
                "event_population": ParticleWorld, "image_grid": ImageWorld})
if ENGINES.keys() != FAMILIES.keys():
    raise RuntimeError("Analytical family has no fixture engine or description")


def make_world(instrument_id, seed, scenario):
    if scenario not in ("nominal", "transient", "persistent"):
        raise ValueError("Unknown fixture scenario: " + str(scenario))
    return ENGINES[PROFILES[instrument_id]["family"]](instrument_id, seed, scenario)


def decide(instrument_id, observations):
    """Use the most recent device and independent reference at one instrument/run/tick."""
    if not observations:
        return "hold"
    family = PROFILES[instrument_id]["family"]
    try:
        latest = observations[-1]
        key = (latest["run"], latest["tick"])
        if latest["instrument"] != instrument_id:
            return "hold"
        snapshot = {}
        last_tick = -1
        for obs in observations:
            tick = obs["tick"]
            if type(tick) is not int or tick < last_tick or tick < 0:
                return "hold"
            last_tick = tick
            if obs["instrument"] != instrument_id or obs["run"] != key[0]:
                return "hold"
            if obs["tick"] == key[1]:
                snapshot[obs["kind"]] = obs["payload"]
        matched = ENGINES[family].passes(family, snapshot["readback"], snapshot["reference"])
    except (KeyError, IndexError, TypeError, ValueError, OverflowError):
        return "hold"
    return "accept" if matched else "hold"
