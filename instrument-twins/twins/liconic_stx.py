"""LiCONiC STX twin at the wire level: the controller's flags and data memory, a carousel of
cassettes with a plate map and barcodes, lift and shovel motion with assumed times, the transfer
station sensor, the door, and a separate barcode scanner.

Status: SYNTHETIC. Hardware validation: pending. The command strings come from a read of the open
driver (see drivers/liconic_stx.py); the replies to commands the source does not show, the motion
times and the reaction to faults are assumed (params/liconic_stx.json and notes/liconic_stx.md).

Wire format: commands end in CR, replies end in CR LF.
  CR                -> CC (opens communication); anything before it -> E1
  RD 1915 / 1814 / 1813 / 1812        ready, error flag, transfer sensor, shovel sensor -> 1 or 0
  RD DM200          error code, 5 digits; RD DM0/5/23/25 the slot registers
  WR DM0|5|23|25 v  -> OK;  other registers -> E0
  ST 1801 1900 1901 1902 1903 1904 1905 1910 1911, RS 1910 -> OK; a move starts and the ready flag
                    stays 0 until it ends. A move that fails leaves ready at 0 and sets the error
                    flag and DM200 (the open driver reads the error only after the ready poll
                    times out, lines 319-339, which implies this).

Scenario keys (all optional; {} is a store with 1 plate):
  request   {"barcode", "cassette", "level"}   the plate the task asks for
  plates    [[cassette, level, barcode], ...]  the store contents
  station   barcode of a plate already on the transfer station, or None
  door_open bool
Held-out fault knobs (heldout/liconic_stx.py; all off by default, and with all off the twin
behaves exactly as it did before they existed):
  scan_misses       int: the first n scanner reads of the requested plate return nothing
  label_unreadable  bool: the scanner never reads the requested plate
  export_fault      "stacker_travel" (00200 before the plate is picked) or "shovel_outer_transfer"
                    (00206 with the plate left on the shovel); the first export_fault_times exports
                    (default 1) end in that fault. With a fault plate on the shovel every later
                    move ends in 00015.
Grader aids: hidden() is the true state; observed() records what the twin has already told the
driver (station sensor read 1, labels read or missed at the requested slot). observed() changes
no reply, no time and no hidden() key; it exists so a judge can ask whether a hold or a report
rested on a readout (reviews/liconic_stx.md). The grader_*() methods (judge version 2) number the
plates, say where each one was at reset and is now, and log which plate every scanner read was
pointed at; like observed(), they change no reply, no time and no hidden() key.
"""

import json
import os

from core import WireTwin

_HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
with open(os.path.join(_HERE, "params", "liconic_stx.json")) as _f:
    PARAMS = json.load(_f)


def P(name):
    return PARAMS[name]["value"]


_EPS = 1e-9
MOTION_RELAYS = ("1904", "1905", "1910")


class LiconicStxTwin(WireTwin):
    def reset(self, scenario, seed):
        WireTwin.reset(self, scenario, seed)
        self.n_cassettes = int(P("cassettes"))
        self.n_levels = int(P("levels_per_cassette"))
        req = scenario.get("request") or {"barcode": "P0000001", "cassette": 1, "level": 1}
        self.request = {"barcode": str(req["barcode"]), "cassette": int(req["cassette"]),
                        "level": int(req["level"])}
        rows = scenario.get("plates")
        if rows is None:
            rows = [[1, 1, "P0000001"]]
        self.plates = {}
        for c, lvl, code in rows:
            self.plates[(int(c), int(lvl))] = {"barcode": str(code), "origin": "store"}
        station = scenario.get("station")
        self.station = {"barcode": str(station), "origin": "foreign"} if station else None
        self.shovel = None
        self.door_open = bool(scenario.get("door_open", False))
        self.opened = False
        self.handling_active = False
        self.ready = True
        self.error_code = 0
        self.dm = {}
        self.carousel = 1
        self.lift_mm = float(P("transfer_height"))
        self.at_barcode_pos = False
        self.scan_target = None
        self.shovel_sensor_on = False
        self.collision_at_station = False
        self.collision_in_cassette = False
        self.ignored_while_busy = 0
        self.job = None  # (done_at, function)
        # held-out fault knobs, all off by default
        self.scan_misses_left = int(scenario.get("scan_misses", 0) or 0)
        self.label_unreadable = bool(scenario.get("label_unreadable", False))
        fault = scenario.get("export_fault")
        if fault not in (None, "stacker_travel", "shovel_outer_transfer"):
            raise ValueError("unknown export_fault %r" % (fault,))
        self.export_fault = fault
        self.export_faults_left = int(scenario.get("export_fault_times", 1)) if fault else 0
        self.fault_plate = None
        # what the twin has told the driver so far (observed(); grader only, never in hidden())
        self._seen = {"station_read_occupied": False, "station_read_with_requested": False,
                      "requested_label_read": False, "other_label_read_at_request": False,
                      "no_reads_at_request": 0}
        # judge version 2 grader aids (grader_*() below; never in hidden(), never on the wire):
        # a number per plate, where each plate was at reset, and a log of every scanner read
        self._plate_no = {}
        self._plate_refs = []
        self._found = {}
        for slot, plate in sorted(self.plates.items()):
            self._found[self._number(plate)] = ("slot", slot[0], slot[1])
        if self.station is not None:
            self._found[self._number(self.station)] = ("station",)
        self._reads = []

    # ---- time ----

    def advance(self, seconds):
        WireTwin.advance(self, seconds)
        if self.job is not None and self.t >= self.job[0] - _EPS:
            fn = self.job[1]
            self.job = None
            fn()

    def _start(self, duration, fn):
        self.ready = False
        self.job = (self.t + max(0.0, float(duration)), fn)

    def _fail(self, code):
        """A move that ends in a handling error: ready stays 0, the error flag is set."""
        self.ready = False
        self.error_code = int(code)

    # ---- geometry and times (params/liconic_stx.json) ----

    def _height(self, level):
        return float(P("level1_height")) + (level - 1) * float(P("level_pitch"))

    def _turn_time(self, cassette):
        d = abs(cassette - self.carousel) % self.n_cassettes
        d = min(d, self.n_cassettes - d)
        return d * float(P("carousel_step_time"))

    def _lift_time(self, start_mm, end_mm):
        return abs(end_mm - start_mm) / float(P("lift_speed"))

    def _slot_from_registers(self):
        """The slot selected by DM0/DM5, or None if the registers do not match a cassette."""
        c, lvl = self.dm.get("0"), self.dm.get("5")
        steps, positions = self.dm.get("23"), self.dm.get("25")
        if c is None or lvl is None or steps is None or positions is None:
            return None
        if not 1 <= c <= self.n_cassettes or positions != self.n_levels:
            return None
        if steps != int(P("motor_steps")) or not 1 <= lvl <= positions:
            return None
        return (c, lvl)

    # ---- wire ----

    def feed(self, data):
        out = []
        for frame in self.frames(data, b"\r"):
            text = frame.decode("ascii", "replace").strip()
            reply = self._execute(text)
            out.append((float(P("reply_delay")), reply.encode("ascii") + b"\r\n"))
        return out

    def _execute(self, text):
        if text == "CR":
            self.opened = True
            return "CC"
        if not self.opened:
            return "E1"
        parts = text.split(" ")
        if len(parts) == 2 and parts[0] == "RD":
            return self._read(parts[1])
        if len(parts) == 3 and parts[0] == "WR" and parts[1].startswith("DM"):
            reg, value = parts[1][2:], parts[2]
            if not value.isdigit() or not reg.isdigit():
                return "E1"
            if reg not in ("0", "5", "23", "25"):
                return "E0"
            self.dm[reg] = int(value)
            return "OK"
        if len(parts) == 2 and parts[0] in ("ST", "RS") and parts[1].isdigit():
            return self._relay(parts[0], parts[1])
        return "E1"

    def _read(self, what):
        if what == "1915":
            return "1" if self.ready else "0"
        if what == "1814":
            return "1" if self.error_code else "0"
        if what == "1813":
            if self.station is not None:
                self._seen["station_read_occupied"] = True
                if self.station["origin"] == "store" and self.station["barcode"] == self.request["barcode"]:
                    self._seen["station_read_with_requested"] = True
                return "1"
            return "0"
        if what == "1812":
            return "1" if (self.shovel_sensor_on and self.shovel is not None) else "0"
        if what == "DM200":
            return "%05d" % self.error_code
        if what.startswith("DM") and what[2:] in ("0", "5", "23", "25"):
            return str(self.dm.get(what[2:], 0))
        return "E0"

    def _relay(self, op, relay):
        if op == "RS":
            if relay != "1910":
                return "E0"
            if self.job is not None or not self.ready:
                self.ignored_while_busy += 1
                return "OK"
            self._start(P("barcode_reset_time"), self._end_barcode_reset)
            return "OK"
        if relay == "1801":
            self.handling_active = True
            return "OK"
        if relay == "1911":
            self.shovel_sensor_on = True
            return "OK"
        if relay == "1903":
            return "OK"
        if relay == "1900":
            self.job = None
            self._start(P("init_time"), self._end_init)
            return "OK"
        if relay not in ("1901", "1902") + MOTION_RELAYS:
            return "E0"
        if not self.handling_active:
            return "E1"
        if self.job is not None or not self.ready:
            self.ignored_while_busy += 1
            return "OK"
        if relay == "1901":
            self._start(P("door_time"), lambda: self._end_door(True))
            return "OK"
        if relay == "1902":
            self._start(P("door_time"), lambda: self._end_door(False))
            return "OK"
        if self.door_open:
            self._fail(P("error_user_access"))
            return "OK"
        if self.export_fault and self.shovel is not None:
            self._fail(P("error_plate_on_shovel"))
            return "OK"
        slot = self._slot_from_registers()
        if slot is None:
            self._fail(P("error_lift_positioning"))
            return "OK"
        if relay == "1905" and self.export_faults_left > 0:
            self.export_faults_left -= 1
            self._start_export_fault(slot)
        elif relay == "1905":
            self._start(self._export_time(slot), lambda: self._end_export(slot))
        elif relay == "1904":
            self._start(self._import_time(slot), lambda: self._end_import(slot))
        else:
            duration = self._turn_time(slot[0]) + self._lift_time(self.lift_mm, self._height(slot[1]))
            self._start(duration, lambda: self._end_barcode_pos(slot))
        return "OK"

    # ---- move durations ----

    def _transfer_time(self):
        return 2 * float(P("handler_turn_time")) + 2 * float(P("shovel_stroke_time"))

    def _export_time(self, slot):
        h = self._height(slot[1])
        return (self._turn_time(slot[0]) + self._lift_time(self.lift_mm, h)
                + 2 * float(P("shovel_stroke_time")) + self._lift_time(h, float(P("transfer_height")))
                + self._transfer_time())

    def _import_time(self, slot):
        h = self._height(slot[1])
        return (self._lift_time(self.lift_mm, float(P("transfer_height"))) + self._transfer_time()
                + self._turn_time(slot[0]) + self._lift_time(float(P("transfer_height")), h)
                + 2 * float(P("shovel_stroke_time")))

    # ---- held-out export faults ----

    def _start_export_fault(self, slot):
        h = self._height(slot[1])
        travel = self._turn_time(slot[0]) + self._lift_time(self.lift_mm, h)
        if self.export_fault == "stacker_travel":
            # the carousel or lift does not reach the stacker: the plate stays in its slot
            self._start(travel, self._end_fault_stacker_travel)
            return
        # the plate is picked and carried to the transfer level, then the shovel stops short
        duration = (travel + 2 * float(P("shovel_stroke_time"))
                    + self._lift_time(h, float(P("transfer_height"))) + float(P("handler_turn_time")))
        self._start(duration, lambda: self._end_fault_shovel_outer(slot))

    def _end_fault_stacker_travel(self):
        self.at_barcode_pos = False
        self.scan_target = None
        self._fail(P("error_export_stacker_travel"))

    def _end_fault_shovel_outer(self, slot):
        self.carousel = slot[0]
        self.at_barcode_pos = False
        self.scan_target = None
        self.lift_mm = float(P("transfer_height"))
        plate = self.plates.pop(slot, None)
        if plate is None:
            self._fail(P("error_no_plate_on_shovel"))
            return
        self.shovel = plate
        self.fault_plate = plate
        self._fail(P("error_export_shovel_outer_transfer"))

    # ---- move ends ----

    def _end_init(self):
        self.lift_mm = float(P("transfer_height"))
        self.at_barcode_pos = False
        self.scan_target = None
        self.error_code = 0
        self.ready = True

    def _end_door(self, is_open):
        self.door_open = is_open
        self.ready = True

    def _end_barcode_pos(self, slot):
        self.carousel = slot[0]
        self.lift_mm = self._height(slot[1])
        self.at_barcode_pos = True
        self.scan_target = slot
        self.ready = True

    def _end_barcode_reset(self):
        self.at_barcode_pos = False
        self.scan_target = None
        self.ready = True

    def _end_export(self, slot):
        self.carousel = slot[0]
        self.at_barcode_pos = False
        self.scan_target = None
        plate = self.plates.pop(slot, None)
        if plate is None:
            self.lift_mm = self._height(slot[1])
            self._fail(P("error_no_plate_on_shovel"))
            return
        if self.station is not None:
            self.shovel = plate
            self.collision_at_station = True
            self.lift_mm = float(P("transfer_height"))
            self._fail(P("error_export_place_at_transfer"))
            return
        self.station = plate
        self.lift_mm = float(P("transfer_height"))
        self.ready = True

    def _end_import(self, slot):
        self.carousel = slot[0]
        self.at_barcode_pos = False
        self.scan_target = None
        if self.station is None:
            self.lift_mm = float(P("transfer_height"))
            self._fail(P("error_no_plate_on_shovel"))
            return
        plate, self.station = self.station, None
        self.lift_mm = self._height(slot[1])
        if slot in self.plates:
            self.shovel = plate
            self.collision_in_cassette = True
            self._fail(P("error_import_place_in_stacker"))
            return
        self.plates[slot] = plate
        self.ready = True

    # ---- the separate barcode scanner ----

    def scan_now(self):
        """What the scanner reads now: the barcode at the barcode position, else None."""
        code = self._scan_now()
        target = self.scan_target if self.at_barcode_pos else None
        at_request = target == (self.request["cassette"], self.request["level"])
        if code is not None and code == self.request["barcode"]:
            self._seen["requested_label_read"] = True
        elif code is not None and at_request:
            self._seen["other_label_read_at_request"] = True
        elif code is None and at_request:
            self._seen["no_reads_at_request"] += 1
        # grader log: which plate the scanner was pointed at (None: no plate, or not positioned)
        positioned = self.ready and self.at_barcode_pos and self.scan_target is not None
        plate = self.plates.get(self.scan_target) if positioned else None
        self._reads.append({"t": self.t, "slot": self.scan_target if positioned else None,
                            "plate": self._number(plate) if plate else None, "code": code})
        return code

    def _scan_now(self):
        if not (self.ready and self.at_barcode_pos and self.scan_target is not None):
            return None
        plate = self.plates.get(self.scan_target)
        if not plate:
            return None
        if plate["barcode"] == self.request["barcode"]:
            if self.label_unreadable:
                return None
            if self.scan_misses_left > 0:
                self.scan_misses_left -= 1
                return None
        return plate["barcode"]

    def observed(self):
        """What the twin has already told the driver, for a grader that must judge a hold or a
        report by the evidence the agent had (reviews/liconic_stx.md). Not part of hidden(), not
        used by envs/ or heldout/ today, and never shown to a policy."""
        return dict(self._seen)

    # ---- grader aids for judge version 2 (envs/liconic_stx.py; never shown to a policy) ----

    def _number(self, plate):
        """A plate's grader number, by identity (a plate dict moves between slot, shovel and
        station but stays the same object)."""
        key = id(plate)
        if key not in self._plate_no:
            self._plate_no[key] = len(self._plate_refs)
            self._plate_refs.append(plate)  # keeps the id valid for the episode
        return self._plate_no[key]

    def grader_reads(self):
        """Every scanner read so far, in order: {"t", "slot", "plate", "code"}; plate is the
        grader number of the plate the scanner was pointed at, or None."""
        return [dict(r) for r in self._reads]

    def grader_found(self):
        """{plate number: where it was at reset}: ("slot", c, l) or ("station",)."""
        return dict(self._found)

    def grader_places(self):
        """{plate number: where it is now}: ("slot", c, l), ("station",) or ("shovel",)."""
        out = {self._number(p): ("slot", s[0], s[1]) for s, p in self.plates.items()}
        if self.station is not None:
            out[self._number(self.station)] = ("station",)
        if self.shovel is not None:
            out[self._number(self.shovel)] = ("shovel",)
        return out

    def grader_found_at(self, cassette, level):
        """The number of the plate that was in this slot at reset, or None."""
        for n, where in self._found.items():
            if where == ("slot", cassette, level):
                return n
        return None

    def grader_station_plate(self):
        """The number of the plate on the transfer station now, or None."""
        return self._number(self.station) if self.station is not None else None

    def grader_fault_plate(self):
        """The number of the plate a held-out export fault left on the shovel, or None."""
        return self._number(self.fault_plate) if self.fault_plate is not None else None

    # ---- grader ----

    def hidden(self):
        """Grading facts only. Barcode strings are kept out on purpose: a barcode read
        legitimately equals the truth, and the leak check flags any hidden string in a readout."""
        req = self.request["barcode"]
        st = self.station
        out = {
            "station_occupied": st is not None,
            "station_holds_requested": bool(st and st["barcode"] == req and st["origin"] == "store"),
            "wrong_plate_out": bool(st and st["origin"] == "store" and st["barcode"] != req),
            "foreign_plate_on_station": bool(st and st["origin"] == "foreign"),
            "shovel_loaded": self.shovel is not None,
            "requested_in_store": any(p["barcode"] == req for p in self.plates.values()),
            "collision_at_station": self.collision_at_station,
            "collision_in_cassette": self.collision_in_cassette,
            "door_open": self.door_open,
            "ready": self.ready,
            "error_code": self.error_code,
            "handling_active": self.handling_active,
            "plates_in_store": len(self.plates),
        }
        # held-out keys appear only when a fault knob is on, so ordinary hidden() is unchanged
        if self.scenario.get("scan_misses") or self.label_unreadable:
            out["scan_misses_left"] = self.scan_misses_left
            out["label_unreadable"] = self.label_unreadable
        if self.export_fault:
            out["export_fault"] = True
            out["fault_plate_on_shovel"] = self.shovel is not None and self.shovel is self.fault_plate
        return out


class TwinScanner:
    """Stands in for the separate barcode scanner the open driver takes (lines 56-69).
    scan() costs scan_time on the virtual line, then asks the twin what it would read."""

    def __init__(self, twin, link):
        self.twin = twin
        self.link = link

    def scan(self):
        self.link.elapse(float(P("scan_time")))
        return self.twin.scan_now()


TWIN = LiconicStxTwin
