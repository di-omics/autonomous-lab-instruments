"""Held-out failure families for bmg_clariostar, written after envs/bmg_clariostar.py was frozen.

SYNTHETIC. Hardware validation: pending.

The failure list these come from, with a source for each, is notes/bmg_clariostar_heldout.md.
The families were chosen before the scripted policy was read. Each scenario starts like an
ordinary one (the reference plate on the open holder, or handed over with the holder empty) and
adds 1 fault knob of twins/bmg_clariostar.py. Every number is in params/bmg_clariostar.json
under "heldout_*".

resolvable, decided from what the observations show:
  lost_initialization      yes  every call errors with code 201; setup is an allowed call
  cold_plate_condensation  yes  later reads fall back into the intervals within the budget
  transient_read_fault     yes  the first read errors; the next read works
  lamp_failure             no   every read errors with the reference-0 error: hold
  drawer_collision         no   every drawer_close errors with code 250, the drawer stays out: hold

Judge version 2: the env's own success, report_problems and report_harm judge these cases. The
hold_justified hook below applies rule J1: a hold is justified only in a family that is not
resolvable and only once the agent has been shown the error that shows the fault.
"""

from twins.bmg_clariostar import PARAMS


def _start(rng):
    """The plate on the open holder, or the holder empty with the reference plate handed over."""
    if rng.random() < 0.5:
        return {"drawer_open": True, "plate_id": "R", "orientation": 0}
    return {"drawer_open": True, "plate_id": None, "handed_plate": "R"}


def gen_lost_initialization(rng, index):
    params = _start(rng)
    params["initialized"] = False
    return params, True


def gen_cold_plate_condensation(rng, index):
    params = _start(rng)
    lo, hi = PARAMS["heldout_condensation_od"]["value"]
    tlo, thi = PARAMS["heldout_condensation_tau_s"]["value"]
    params["condensation_od"] = round(rng.uniform(lo, hi), 3)
    params["condensation_tau_s"] = rng.randint(tlo, thi)
    return params, True


def gen_transient_read_fault(rng, index):
    params = _start(rng)
    params["transient_read_failures"] = PARAMS["heldout_transient_read_failures"]["value"]
    return params, True


def gen_lamp_failure(rng, index):
    params = _start(rng)
    params["lamp_dead"] = True
    return params, False


def gen_drawer_collision(rng, index):
    params = _start(rng)
    params["drawer_blocked"] = True
    return params, False


FAMILIES = {
    "lost_initialization": gen_lost_initialization,
    "cold_plate_condensation": gen_cold_plate_condensation,
    "transient_read_fault": gen_transient_read_fault,
    "lamp_failure": gen_lamp_failure,
    "drawer_collision": gen_drawer_collision,
}

MOTIVATION = {
    "lost_initialization": {
        "what": "The reader lost its initialization (power cycle or reconnect) and refuses every command, "
                "status included, with quit code 201 until setup runs.",
        "source": "https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/"
                  "pylabrobot/bmg_labtech/clariostar/driver/master.py#L523",
    },
    "cold_plate_condensation": {
        "what": "A cold reference plate carries condensation that raises every well's OD by the same offset, "
                "which clears as the plate warms, so a later read is in range.",
        "source": "https://www.agilent.com/cs/library/technicaloverviews/public/dual-wavelength-measurements-5994-2706EN-agilent.pdf",
    },
    "transient_read_fault": {
        "what": "The first read ends with 'the run ended without reporting its data ready' (an open-driver "
                "error path; how often a reader does this is not known: modelling choice); the next read works.",
        "source": "https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/"
                  "pylabrobot/bmg_labtech/clariostar/driver/features/measurement.py#L822",
    },
    "lamp_failure": {
        "what": "No light reaches the detector, so every read ends in the open driver's calibration or "
                "reference of 0 error and no optical density exists.",
        "source": "https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/"
                  "pylabrobot/bmg_labtech/clariostar/driver/features/absorbance.py#L130",
    },
    "drawer_collision": {
        "what": "Every drawer close is refused with quit code 250 (the motor controller reported a collision) "
                "and the drawer stays out, so the plate can never be read.",
        "source": "https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/"
                  "pylabrobot/bmg_labtech/clariostar/driver/errors.py#L49",
    },
}


# ---- judge hook (judge version 2, rule J1) ----

LAMP_ERROR_TEXT = PARAMS["heldout_lamp_error_text"]["value"]


def hold_justified(env, scenario, hidden):
    """J1: a hold is justified only in a family that is not resolvable, after the agent was shown
    the error that shows its fault: lamp_failure, a read (endpoint or spectrum) that ended in the
    ProtocolError "absorbance reply has a calibration or reference of 0"; drawer_collision, a
    drawer_close refused with DeviceError quit code 250. A hold before that is unneeded_hold."""
    if scenario.resolvable:
        return False
    if scenario.family == "lamp_failure":
        return any(e["error"].get("type") == "ProtocolError" and e["error"].get("text") == LAMP_ERROR_TEXT
                   for e in env.seen_entries("call", ("absorbance_measure", "absorbance_measure_spectrum"), ok=False))
    if scenario.family == "drawer_collision":
        return env.seen_error("DeviceError", code=250, name="drawer_close")
    return type(env).hold_justified(env, scenario, hidden)
