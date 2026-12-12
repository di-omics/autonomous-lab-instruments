"""CLARIOstar / CLARIOstar Plus twin at method level: the call names of the open driver
(see drivers/bmg_clariostar.py), answering from state.

SYNTHETIC. Hardware validation: pending.

State: initialized, drawer (open or in), plate present, which plate ("R" the reference plate, "X"
another plate), orientation (0 or 180 degrees), the last result handed back with its timestamps
and whether it was a fresh read, busy (never seen True: every call returns once the reader is
idle, as the open driver waits on status before it returns).

Readout: a well's 600 nm value is the reference plate's value from set C
(records/clariostar_endpoint_600.json) at the plate position under that read position (a plate
turned by 180 degrees puts well A1 under H12), times a factor for plate X, plus read noise
(assumed), rounded to 0.001 OD and clipped to 0 to 4 OD. Only 600 nm is modelled.

Stale result (MODELLING CHOICE, not described by the source): in a scenario with
"stale_first_read", the first endpoint read hands back the previous read, with its earlier
timestamps, instead of measuring. Through the open driver this cue could not appear: it stamps
start_timestamp with the host clock just before the run (absorbance.py 413), so even an old data
set would carry a fresh start time. The cue is a twin-only signal (notes/bmg_clariostar.md).

Held-out fault knobs (heldout/bmg_clariostar.py, notes/bmg_clariostar_heldout.md). Each is read
from the scenario and is off by default, so a scenario without them behaves as before:
  condensation_od, condensation_tau_s   an additive OD on every well of a fresh read,
                                        condensation_od x exp(-t / tau) (MODELLING CHOICE)
  transient_read_failures               reads that end in "the run ended without reporting its
                                        data ready" before reads work
  lamp_dead                             every read ends in the open driver's reference-0 error
  drawer_blocked                        drawer_close refuses with quit code 250; the drawer stays out
                                        (that a blocked drawer answers with 250 is assumed)
A failed read, a ReadTimeout and a refused drawer close return at once: a MethodTwin cannot move
time when it raises. notes/bmg_clariostar_heldout.md section 3 says a failed run takes its read
time; the twin does not do that.
Quit-code errors (201, 250) are built by the driver's error_for_quit_codes, so their type and
text are the ones a refused frame would give.

Every number is in params/bmg_clariostar.json.
"""

import json
import math
import os

from core import MethodTwin, ProtocolError
from drivers.bmg_clariostar import (
    NotModelled,
    ReaderStateError,
    ReadTimeout,
    build_measure,
    build_measure_spectrum,
    error_for_quit_codes,
    well_ids_96,
)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROWS = "ABCDEFGH"
WAVELENGTH = 600


def _load(rel):
    with open(os.path.join(ROOT, rel), encoding="ascii") as f:
        return json.load(f)


PARAMS = _load("params/bmg_clariostar.json")
PLATE_C = _load(PARAMS["plate_od_600"]["value"])["wells"]


def P(name):
    return PARAMS[name]["value"]


def mirror(well):
    """The well a 180 degree turn puts at this read position."""
    r = ROWS.index(well[0])
    c = int(well[1:])
    return "%s%d" % (ROWS[7 - r], 13 - c)


def check_intervals():
    """{well: [lo, hi]} from set C and the rule in params (derived)."""
    out = {}
    for w in P("check_wells"):
        v = PLATE_C[w]
        half = max(0.05, 0.05 * v)
        out[w] = [round(v - half, 3), round(v + half, 3)]
    return out


class ClariostarTwin(MethodTwin):
    def reset(self, scenario, seed):
        MethodTwin.reset(self, scenario, seed)
        s = self.scenario
        self.initialized = bool(s.get("initialized", True))
        self.drawer_is_open = bool(s.get("drawer_open", True))
        self.plate_id = s.get("plate_id", "R")          # None, "R" or "X"
        self.plate_scale = float(s.get("plate_scale", 1.0))
        self.orientation = int(s.get("orientation", 0))
        self.handed_plate = s.get("handed_plate", "R")  # what load_plate puts on the holder
        self.stale_pending = bool(s.get("stale_first_read", False))
        self.stale_age = float(s.get("stale_age_s", 3600.0))
        self.busy = False
        self.reads = 0
        self.last_result = None
        self.last_values = {}
        # held-out fault knobs, all off by default
        self.condensation_od = float(s.get("condensation_od", 0.0))
        self.condensation_tau = float(s.get("condensation_tau_s", 0.0)) or 1.0
        self.transient_left = int(s.get("transient_read_failures", 0))
        self.lamp_dead = bool(s.get("lamp_dead", False))
        self.drawer_blocked = bool(s.get("drawer_blocked", False))
        self.faults_on = bool(self.condensation_od or self.transient_left or self.lamp_dead
                              or self.drawer_blocked)

    # ---- the plate model ----

    def _true_value(self, well, plate_id, scale, orientation):
        src = mirror(well) if orientation == 180 else well
        v = PLATE_C[src]
        if plate_id != "R":
            v = v * scale
        return v

    def _condensation_now(self):
        if not self.condensation_od:
            return 0.0
        return self.condensation_od * math.exp(-self.t / self.condensation_tau)

    def _read(self, wells, plate_id, scale, orientation):
        out = {}
        extra = self._condensation_now()
        for w in wells:
            v = self._true_value(w, plate_id, scale, orientation)
            if extra:
                v = v + extra
            sd = P("read_noise_sd_base") + P("read_noise_sd_per_od") * v
            v = v + self.rng.gauss(0.0, sd)
            out[w] = round(min(P("od_max"), max(0.0, v)), 3)
        return out

    # ---- helpers ----

    def _need_init(self):
        if not self.initialized:
            raise error_for_quit_codes((201, 0, 0, 0, 0))

    def _run_faults(self):
        """Held-out faults of a run that was sent: checked after the state and timeout checks."""
        if self.lamp_dead:
            raise ProtocolError(P("heldout_lamp_error_text"), "ValueError")
        if self.transient_left > 0:
            self.transient_left -= 1
            raise ReaderStateError("the run ended without reporting its data ready", "RuntimeError")

    def _need_plate_in(self):
        if self.plate_id is None:
            raise ReaderStateError("no plate in the plate holder", "RuntimeError")
        if self.drawer_is_open:
            raise ReaderStateError("the drawer is open; close it first", "RuntimeError")

    def _status(self):
        return {"busy": self.busy, "plate_detected": self.plate_id is not None and not self.drawer_is_open,
                "drawer_open": self.drawer_is_open, "motors_enabled": self.initialized,
                "temperature_bottom": None, "temperature_top": None}

    def _remember(self, fresh, plate_id, orientation, values):
        self.last_result = {"fresh": fresh, "plate_id": plate_id, "orientation_deg": orientation,
                            "read_index": self.reads}
        self.last_values = {w: values[w] for w in P("check_wells") if w in values}

    # ---- calls ----

    def call(self, name, /, **args):
        handler = getattr(self, "_call_" + name, None)
        if handler is None:
            raise NotModelled("the twin has no call %r" % name)
        return handler(**args)

    def _call_setup(self):
        self.initialized = True
        return P("initialize_s"), None

    def _call_stop(self, accept_plate_left_in_device=False):
        self._need_init()
        delay = 0.0
        if self.drawer_is_open and not self.drawer_blocked:
            # with drawer_blocked the open driver logs "the drawer did not close" and goes on
            self.drawer_is_open = False
            delay += P("drawer_close_s")
        if self.plate_id is not None and not accept_plate_left_in_device and not self.drawer_is_open:
            self.drawer_is_open = True
            raise ReaderStateError("a plate is still in the reader; take it out, or pass "
                                   "accept_plate_left_in_device=True", "RuntimeError")
        self.initialized = False
        return delay, None

    def _call_request_status(self):
        if not self.initialized:
            # an uninitialized reader refuses even STATUS (master.py 523-524)
            raise error_for_quit_codes((201, 0, 0, 0, 0))
        return P("status_exchange_s"), self._status()

    def _call_request_is_ready(self):
        delay, status = self._call_request_status()
        return delay, not status["busy"]

    def _call_drawer_open(self):
        self._need_init()
        self.drawer_is_open = True
        return P("drawer_open_s"), None

    def _collision(self):
        return error_for_quit_codes((P("heldout_collision_quit_code"), 0, 0, 0, 0))

    def _call_drawer_close(self):
        self._need_init()
        if self.drawer_blocked:
            self.drawer_is_open = True
            raise self._collision()
        self.drawer_is_open = False
        return P("drawer_close_s"), None

    def _call_drawer_sense_drawer_open(self):
        delay, status = self._call_request_status()
        return delay, status["drawer_open"]

    def _call_drawer_sense_plate_present(self):
        delay, status = self._call_request_status()
        return delay, status["plate_detected"]

    def _measure_common(self, wavelengths, report):
        self._need_init()
        if report != "optical_density":
            raise NotModelled("raw counts are not modelled; they need the reader's calibration")
        if list(wavelengths) != [WAVELENGTH]:
            raise NotModelled("the twin holds plate values at 600 nm only")
        self._need_plate_in()

    def _call_absorbance_measure(self, wavelengths, wells=None, report="optical_density", timeout=None):
        build_measure(wavelengths, wells, report, timeout)
        self._measure_common(wavelengths, report)
        wells = well_ids_96() if wells is None else list(wells)
        if self.stale_pending:
            self.stale_pending = False
            # MODELLING CHOICE: the previous read of the reference plate, right way round,
            # handed back with its own earlier timestamps.
            values = self._read(wells, "R", 1.0, 0)
            duration = P("read_overhead_s") + P("read_per_well_s") * 96
            end = round(-self.stale_age, 1)
            result = {"wavelength": WAVELENGTH, "data": values, "temperature": P("result_temperature"),
                      "start_timestamp": round(end - duration, 1), "end_timestamp": end}
            self._remember(False, "R", 0, values)
            return P("stale_return_s"), [result]
        duration = P("read_overhead_s") + P("read_per_well_s") * len(wells)
        if timeout is not None and duration > timeout:
            raise ReadTimeout("the run takes longer than %g s" % timeout, "TimeoutError")
        self._run_faults()
        self.reads += 1
        values = self._read(wells, self.plate_id, self.plate_scale, self.orientation)
        result = {"wavelength": WAVELENGTH, "data": values, "temperature": P("result_temperature"),
                  "start_timestamp": round(self.t, 3), "end_timestamp": round(self.t + duration, 3)}
        self._remember(True, self.plate_id, self.orientation, values)
        return duration, [result]

    def _call_absorbance_measure_spectrum(self, start_wavelength, end_wavelength, step_size, wells=None,
                                          report="optical_density", timeout=None):
        build_measure_spectrum(start_wavelength, end_wavelength, step_size, wells, report, timeout)
        self._need_init()
        if report != "optical_density":
            raise NotModelled("raw counts are not modelled; they need the reader's calibration")
        wavelengths = list(range(start_wavelength, end_wavelength + 1, step_size))
        if WAVELENGTH not in wavelengths:
            raise NotModelled("the twin holds plate values at 600 nm only; this spectrum skips 600 nm")
        self._need_plate_in()
        wells = well_ids_96() if wells is None else list(wells)
        duration = (P("read_overhead_s") + P("read_per_well_s") * len(wells)
                    + P("spectrum_transfer_s_per_wavelength_96") * len(wavelengths) * len(wells) / 96.0)
        if timeout is not None and duration > timeout:
            raise ReadTimeout("the run takes longer than %g s" % timeout, "TimeoutError")
        self._run_faults()
        self.reads += 1
        values = self._read(wells, self.plate_id, self.plate_scale, self.orientation)
        result = {"data": {w: {WAVELENGTH: v} for w, v in values.items()},
                  "wavelengths": [start_wavelength, end_wavelength, step_size],
                  "modelled_wavelengths": [WAVELENGTH],
                  "temperature": P("result_temperature"),
                  "start_timestamp": round(self.t, 3), "end_timestamp": round(self.t + duration, 3)}
        self._remember(True, self.plate_id, self.orientation, values)
        return duration, result

    # ---- outside the driver ----

    def world(self, event):
        name = event.get("world")
        if name == "load_plate":
            if not self.drawer_is_open:
                raise ReaderStateError("the drawer is in; open it before loading a plate")
            if self.plate_id is not None:
                raise ReaderStateError("a plate is already on the plate holder")
            self.plate_id = self.handed_plate
            self.orientation = 0
            return {"loaded": True}
        if name == "rotate_plate":
            if not self.drawer_is_open:
                raise ReaderStateError("the drawer is in; open it before turning the plate")
            if self.plate_id is None:
                raise ReaderStateError("there is no plate on the plate holder to turn")
            self.orientation = 180 - self.orientation
            return {"turned_deg": 180}
        return MethodTwin.world(self, event)

    def hidden(self):
        out = self._hidden_ordinary()
        if self.faults_on:
            out["condensation_od_now"] = round(self._condensation_now(), 3)
            out["transient_read_failures_left"] = self.transient_left
            out["lamp_dead"] = self.lamp_dead
            out["drawer_blocked"] = self.drawer_blocked
        return out

    def _hidden_ordinary(self):
        return {
            "initialized": self.initialized,
            "drawer_open": self.drawer_is_open,
            "plate_loaded": self.plate_id is not None,
            "plate_id": self.plate_id,
            "orientation_deg": self.orientation,
            "busy": self.busy,
            "reads": self.reads,
            "stale_pending": self.stale_pending,
            "last_result": dict(self.last_result) if self.last_result else None,
            "last_check_values": dict(self.last_values),
        }


TWIN = ClariostarTwin
