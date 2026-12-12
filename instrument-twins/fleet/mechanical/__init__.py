"""Exact hall mappings for mechanical, logistics and empty-fixture metrology."""

import csv
from pathlib import Path

from .worlds import Closure, Indexed, Mass, Scalar

# A family supplies one testable operation per mapped instrument. This small
# scenario set models an already-issued fixture request, settling and readback.
DESCRIPTIONS = {
    "pipettor": (Mass, "Check one inert reference transfer by balance and spill collection."),
    "dispenser": (Mass, "Check one metered reference portion by receiver and spill collection."),
    "washer": (Mass, "Check a drain cycle by residual tracer and collected mass."),
    "arm": (Scalar, "Compare a marked tool position against one external fiducial."),
    "dock": (Scalar, "Compare a mobile base docking position against a fiducial."),
    "rail": (Scalar, "Check one rail displacement against an external gauge."),
    "gripper": (Scalar, "Check parallel jaw spacing against an external gauge."),
    "z_axis": (Scalar, "Compare dry head height against an external position gauge."),
    "magnet_lift": (Scalar, "Inspect magnet lift displacement with an external position gauge."),
    "passive_alignment": (Scalar, "Verify the seating of empty labware on the passive accessory."),
    "tilt": (Scalar, "Inspect one virtual platform angle with an independent inclinometer."),
    "heater": (Scalar, "Compare a stationary thermal surface to an external contact probe."),
    "chamber": (Scalar, "Check unoccupied chamber air at one point with an independent probe."),
    "bath": (Scalar, "Check the circulating bath against a virtual reference probe."),
    "centrifuge": (Scalar, "Compare a balanced inert rotor against a virtual tachometer."),
    "shaker": (Scalar, "Verify the motion frequency of an inert target against a stroboscope."),
    "stir": (Scalar, "Check rotating shaft speed against an independent optical pickup."),
    "pressure": (Scalar, "Compare positive pressure in a dry test port to a virtual reference."),
    "vacuum": (Scalar, "Compare negative gauge pressure in a dry test port to a reference."),
    "slot_bus": (Indexed, "Read back the identity of a reference module in one selected slot."),
    "chip_carousel": (Indexed, "Compare the requested chip slot with the tag at the access station."),
    "store": (Indexed, "Verify one empty carrier's identity at the storage transfer station."),
    "stack": (Indexed, "Verify one empty plate's identity and origin-vacancy after a handoff."),
    "barcode": (Indexed, "Compare a decode with the independent identity of a reference label."),
    "print_label": (Indexed, "Compare a reference job with the scanned print on a dummy container."),
    "seal": (Closure, "Inspect edge coverage of a film on an empty reference plate."),
    "peel": (Closure, "Inspect four rim positions for residual film after a virtual removal."),
    "recap": (Closure, "Inspect engagement at four positions on a dummy cap rim."),
    "delid": (Closure, "Inspect separation at four positions between a dummy lid and its plate."),
}

LIMITS = {
    Mass: "A single normalized inert portion is conserved among fixture reservoirs. Balance error and leakage are assumed.",
    Scalar: "One virtual channel settles toward an arbitrary reference. Lag, sensor resolution and tolerances are assumed.",
    Indexed: "Two distinguishable fixture tokens stand in for a sample-free unit. Routing and timing are assumed.",
    Closure: "Four synthetic contact witnesses assess the dummy rim. Forces, seal strength and leak tightness are unmeasured.",
}
SPECIFIC = {
    "passive_alignment": "A separate fixture moves the labware and reads the gauge. The accessory has no actuator.",
    "arm": "Only one projection of tool position is represented. Joint geometry and collision dynamics are unmeasured.",
    "slot_bus": "A synthetic identity tag and loopback module represent slot selection. Vendor wire framing is unmodeled.",
    "store": "One handoff from a single occupied location is modeled. Inventory capacity and storage climate are unmeasured.",
    "washer": "Inert tracer removal is measured in the fixture. Manifold, chamber and centrifugal mechanisms share this output check.",
    "chamber": "The synthetic chamber is empty. Gas control and any plate movement are outside the fixture.",
    "centrifuge": "The rotor contains balanced inert masses. The optical read represents a speed ratio to a fixture target.",
    "chip_carousel": "Only presented-slot identity is modeled. No chip dispenser or reagent path is included.",
}
SPECIAL_IDS = {
    "baker-ruskinn-invivo2-400": "The empty-chamber thermal fixture represents an externally observed manual setting.",
    "liconic-biolix-sab": "Handoff can involve an operator. A token match does not establish automated retrieval.",
    "opentrons-ot-one": "The OT-One row documents Z jogging. Only vertical position is modeled.",
    "agilent-vspin-access2-loader": "This loader transfers empty labware to the presentation position. Rotor speed belongs to the separate VSpin.",
    "thermo-fisher-scientific-heracell-vios-160i-250i": "The hall groups these two configurations. This chassis-level thermal fixture uses no serial protocol.",
}
PROFILES = {}
with Path(__file__).with_name("models.tsv").open(encoding="utf-8", newline="") as stream:
    for entry in csv.DictReader(stream, delimiter="\t"):
        instrument_id, family = entry["id"], entry["family"]
        model, operation = DESCRIPTIONS[family]
        if instrument_id in PROFILES:
            raise ValueError("duplicate mechanical profile: " + instrument_id)
        PROFILES[instrument_id] = {
            "family": family, "operation": operation,
            "assumption": " ".join(filter(None, (LIMITS[model], SPECIFIC.get(family), SPECIAL_IDS.get(instrument_id)))),
            "source_url": entry["source"], "device_type": entry["device_type"],
        }


def make_world(instrument_id, seed, scenario):
    if scenario not in ("nominal", "transient", "persistent"):
        raise ValueError("unknown mechanical scenario")
    family = PROFILES[instrument_id]["family"]
    cls, _ = DESCRIPTIONS[family]
    return cls(instrument_id, family, seed, scenario)


def decide(instrument_id, observations):
    """Accept only a fresh physical/reference observation for the requested instrument."""
    family = PROFILES[instrument_id]["family"]
    checker = DESCRIPTIONS[family][0]
    if not observations:
        return "hold"
    try:
        first, latest = observations[0], observations[-1]
        if latest["action"] != "inspect" or not isinstance(first["run_id"], str) or not first["run_id"]:
            return "hold"
        last_tick = -1
        for obs in observations:
            if (obs["run_id"] != first["run_id"] or obs["instrument_id"] != instrument_id
                    or obs["request"] != first["request"] or type(obs["tick"]) is not int
                    or obs["tick"] < max(0, last_tick)):
                return "hold"
            last_tick = obs["tick"]
        ok = checker.agrees(family, first["request"], latest["fixture"])
    except (TypeError, KeyError, IndexError, ValueError, OverflowError):
        ok = False
    return "accept" if ok else "hold"
