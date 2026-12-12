"""VACUUBRAND CVC 3000 twin: a controller on a VARIO diaphragm pump and a filtration manifold.

Status: SYNTHETIC. Hardware validation: pending. Every number comes from
params/vacuubrand_cvc3000.json, which names its source (published, derived or assumed).

Wire format: the same ASCII lines the driver sends, CR LF terminated, as read in the manual's
interface chapter (see drivers/vacuubrand_cvc3000.py for the page of each command).

What it models:
  - a manifold volume V pumped by a speed-controlled pump: dV/dt form
        V dp/dt = -S u (p - p_ult) + (C_leak + C_vent) (p_atm - p)
    with u the motor speed fraction; solved exactly over each 0.1 s step
  - vac control (mode 2): u rises from 0 at the set vacuum to full speed 5 mbar above it
    (assumed law); pump down (mode 1) and auto (mode 3): full speed, no switch-off
  - the vent valve: OUT_VENT 0/1/2, with 2 closing itself at atmosphere; OUT_SP_V auto venting
  - remote and local state, ECHO, the CVC 2000 / CVC 3000 command sets (CVC 2000 after power on)
  - IN_ERR: position 9 "last command incorrect" for a refused or unknown command, plus fault
    positions set from the scenario ("faults": ["pump", ...])
  - noise on the pressure readout
It does not model the boiling point search of auto mode, programs, VACUU LAN, the switch-off
pressure and timer, coolant and in-line valves, other sensors, or most CVC 2000 replies. See the
notes file for the full list.

Scenario keys (all optional): unit ("mbar"|"Torr"|"hPa"), remote (bool), echo (bool),
command_set (2|3), mode (int), setpoint (int, controller unit), atm_mbar, volume_l,
speed_scale, leak_l_per_s, vent_valve (bool, connected), faults (list of IN_ERR names),
start_mbar, and the task probe target_mbar and band_mbar (for the grader's hold record only).

Held-out fault knobs (all OFF by default; read only by heldout/vacuubrand_cvc3000.py families;
with none of them set the twin behaves as at 9e23bbe, number for number, except that the review
of 2026-12-10 accepts OUT_SP_V and refuses STOP 0 in the CVC 2000 set [M p.63, p.64]; no
scorecard number moved):
  pump_fault_at_in_band_s   after this many seconds of a continuous in-band streak the pump fails
                            (IN_ERR pump, [M p.72] 6 blips): process control stops, START is
                            refused while the fault stands (STOP 0 does not clear a cause that is
                            still there), and air leaks back through the failed pump at
                            stopped_pump_backflow_l_per_s (assumed)
  vent_blocked              the vent valve is contaminated and passes no air although the
                            controller drives it and shows it open ([M p.72], no fault shown)
  sensor_offset_mbar        the transducer reads this much high ([M p.71] decalibrated); the
                            controller regulates, reports, judges "atmosphere" for OUT_VENT 2 and
                            flags overpressure (IN_ERR position 5, reading above 1060 mbar,
                            [M p.71]) on the reading
  power_cycle_at_in_band_s  after this many seconds of a continuous in-band streak the controller
                            restarts ([M p.71] display disappears): pump off, vent closed, and
                            remote, echo, command set, mode and set point back to their power-on
                            values (CVC 2000 set, [M p.69])
"""

import json
import math
import os

from core import WireTwin
from drivers.vacuubrand_cvc3000 import ERROR_FIELDS_3000, TORR_PER_MBAR

_PARAMS_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "params", "vacuubrand_cvc3000.json")
with open(_PARAMS_PATH, "r", encoding="ascii") as _f:
    PARAMS = json.load(_f)


def P(name):
    return PARAMS[name]["value"]


UNIT_CODES = {"mbar": 0, "Torr": 1, "hPa": 2}
ALWAYS_ALLOWED = ("REMOTE", "CVC", "STORE")  # write commands allowed in local mode [M p.62]
SETPOINT_MAX_MBAR = 1060.0  # range checked by the open driver (vacuubrand_cvc_3000.py line 144)


class CVC3000Twin(WireTwin):
    def reset(self, scenario, seed):
        WireTwin.reset(self, scenario, seed)
        s = self.scenario
        self.unit = s.get("unit", "mbar")
        if self.unit not in UNIT_CODES:
            self.unit = "mbar"
        self.remote = bool(s.get("remote", False))
        self.echo = bool(s.get("echo", False))
        self.command_set = int(s.get("command_set", 2))
        self.mode = int(s.get("mode", 2))
        self.setpoint = int(s.get("setpoint", P("default_setpoint")))  # controller unit
        self.speed_max = 100  # % or "HI"
        self.atm = float(s.get("atm_mbar", 1013.0))
        self.volume = float(s.get("volume_l", 4.0))
        self.s_max = P("pump_speed_max_m3h") * 1000.0 / 3600.0 * float(s.get("speed_scale", 1.0))  # L/s
        self.p_ult = float(P("ultimate_pressure_mbar"))
        self.leak = float(s.get("leak_l_per_s", 0.005))
        self.vent_connected = bool(s.get("vent_valve", True))
        self.faults = set(f for f in s.get("faults", []) if f in ERROR_FIELDS_3000)
        self.p = float(s.get("start_mbar", self.atm))
        self.running = False
        self.vent_state = 0      # 0 closed, 1 open, 2 venting to atmosphere
        self.auto_vent = False   # OUT_SP_V armed
        self.auto_vent_open = False
        self.u = 0.0
        self.last_bad = False
        self.overpressure = False
        self.run_started = 0.0
        # grader probe: longest continuous time within band of the task target
        self.target = s.get("target_mbar")
        self.band = float(s.get("band_mbar", P("task_band_mbar")))
        self.streak = 0.0
        self.streak_sum = 0.0
        self.best = 0.0
        self.best_mean = None
        # held-out fault knobs, all off by default
        pf = s.get("pump_fault_at_in_band_s")
        self.pump_fault_at = None if pf is None else float(pf)
        self.pump_dead = False
        self.vent_blocked = bool(s.get("vent_blocked", False))
        self.sensor_offset = float(s.get("sensor_offset_mbar", 0.0))
        pc = s.get("power_cycle_at_in_band_s")
        self.power_cycle_at = None if pc is None else float(pc)
        self.restarted = False
        self._power_on = {"remote": self.remote, "echo": self.echo, "command_set": self.command_set,
                          "mode": self.mode, "setpoint": self.setpoint}
        self._knobs = (self.pump_fault_at is not None or self.vent_blocked or self.sensor_offset != 0.0
                       or self.power_cycle_at is not None)
        # IN_ERR overpressure from the first command on, not only after the first time step
        if self.sensor_offset != 0.0 and self._sensed() > P("overpressure_flag_mbar"):
            self.overpressure = True
        # Grader support, never on the wire and not in hidden(): True once a reply the twin sent
        # showed that this case cannot finish (a plateau above the band after a run, a pump fault,
        # a reading above the overpressure limit, a vent that lets no air in). The frozen env does
        # not read it; see reviews/vacuubrand_cvc3000.md for the proposed hold rule that would.
        self.shown_cannot_finish = False
        self.run_s = 0.0             # seconds of the current continuous run of process control
        self.vent_dead_open_s = 0.0  # seconds the vent was driven open while it passed no air

    # ---------------------------------------------------------------- units

    def _to_unit(self, mbar):
        return mbar * TORR_PER_MBAR if self.unit == "Torr" else mbar

    def _to_mbar(self, value):
        return value / TORR_PER_MBAR if self.unit == "Torr" else float(value)

    def _sensed(self):
        """What the transducer reads, in mbar, before noise. Equal to self.p unless the held-out
        knob sensor_offset_mbar is set."""
        return self.p + self.sensor_offset

    # ---------------------------------------------------------------- physics

    def _control(self):
        if not self.running or "pump" in self.faults:
            return 0.0
        umax = 1.0 if self.speed_max == "HI" else self.speed_max / 100.0
        if self.mode == 2:
            err = self._sensed() - self._to_mbar(self.setpoint)
            return max(0.0, min(umax, err / P("control_band_mbar")))
        return umax

    def advance(self, seconds):
        WireTwin.advance(self, seconds)
        left = float(seconds)
        dt_max = P("sim_step_s")
        while left > 1e-12:
            dt = min(dt_max, left)
            left -= dt
            self._step(dt)

    def _step(self, dt):
        self.u = self._control()
        sp_mbar = self._to_mbar(self.setpoint)
        if self.auto_vent and self.running and self.mode == 2 and self.vent_connected:
            if self._sensed() < sp_mbar - P("auto_vent_threshold_mbar"):
                self.auto_vent_open = True
            elif self._sensed() >= sp_mbar:
                self.auto_vent_open = False
        else:
            self.auto_vent_open = False
        s = self.u * self.s_max
        self.run_s = self.run_s + dt if self.running else 0.0
        if self.vent_blocked and (self.vent_state or self.auto_vent_open):
            self.vent_dead_open_s += dt
        vent_flow = (self.vent_state or self.auto_vent_open) and not self.vent_blocked
        c = self.leak + (P("vent_conductance_l_per_s") if vent_flow else 0.0)
        if self.pump_dead:
            c += P("stopped_pump_backflow_l_per_s")
        b = (s + c) / self.volume
        if b > 0:
            p_inf = (s * self.p_ult + c * self.atm) / (s + c)
            self.p = p_inf + (self.p - p_inf) * math.exp(-b * dt)
        if self.vent_state == 2 and self._sensed() >= min(self.atm, P("vent_to_atm_max_mbar")) - P("vent_close_margin_mbar"):
            self.vent_state = 0
        if self.sensor_offset != 0.0 and self._sensed() > P("overpressure_flag_mbar"):
            self.overpressure = True
        if self.target is not None:
            if abs(self.p - float(self.target)) <= self.band:
                self.streak += dt
                self.streak_sum += self.p * dt
                if self.streak > self.best:
                    self.best = self.streak
                    self.best_mean = self.streak_sum / self.streak
            else:
                self.streak = 0.0
                self.streak_sum = 0.0
        if self.pump_fault_at is not None and not self.pump_dead and self.streak >= self.pump_fault_at:
            self._pump_fails()
        if self.power_cycle_at is not None and not self.restarted and self.streak >= self.power_cycle_at:
            self._power_cycle()

    def _pump_fails(self):
        """Held-out knob: the pump fails part way through the hold."""
        self.pump_dead = True
        self.faults.add("pump")
        self.running = False
        self.auto_vent = False
        self.u = 0.0

    def _power_cycle(self):
        """Held-out knob: the controller restarts; settings go back to their power-on values."""
        self.restarted = True
        self.running = False
        self.auto_vent = False
        self.auto_vent_open = False
        self.vent_state = 0
        self.u = 0.0
        self.last_bad = False
        self.overpressure = False
        self._inbox = b""
        for key, value in self._power_on.items():
            setattr(self, key, value)
        self.speed_max = 100

    # ---------------------------------------------------------------- replies

    def _control_state(self):
        if not self.running:
            return 0
        if self.mode != 2:
            return 1
        p_unit = self._to_unit(self._sensed())
        if p_unit > self.setpoint + P("reached_band"):
            return 1
        if p_unit < self.setpoint - P("reached_band"):
            return 3
        return 2

    def _err_field(self):
        if self.command_set == 3:
            bits = [name in self.faults for name in ERROR_FIELDS_3000]
            bits[4] = bits[4] or self.overpressure
            bits[8] = self.last_bad
        else:
            bits = ["pump" in self.faults, self.overpressure, "pressure_transducer" in self.faults, self.last_bad]
        return "".join("1" if b else "0" for b in bits)

    def _cfg(self):
        mode = self.mode if self.mode in (0, 1, 2, 3, 4, 5) else 3
        codes = [mode, 1, UNIT_CODES[self.unit], 0, 1, 1, 0, 0, 0, 1 if self.vent_connected else 0,
                 0, 0, 0, 1, 1, 1 if self.remote else 0]
        return "".join("%X" % c for c in codes)

    def _stat(self):
        pump = 1 if (self.running and "pump" not in self.faults) else 0
        vent = 1 if (self.vent_state or self.auto_vent_open) else 0
        mode = self.mode if self.mode in (0, 1, 2, 3, 4, 5) else 3
        return "%d00%d%d%d" % (pump, vent, mode, self._control_state())

    def _reading(self):
        p = max(0.0, self._sensed() + self.rng.gauss(0.0, P("readout_noise_mbar")))
        value = self._to_unit(p)
        if self.command_set == 3:
            return "%06.1f %s" % (min(value, 9999.9), self.unit)
        # Known difference (review 2026-12-10): the CVC 2000 table on [M p.62] prints the reply as
        # "XXXX mbar/Torr/hPa", i.e. with the unit; this twin sends the bare number. The driver
        # parses both. Kept as is because tests/test_vacuubrand_cvc3000_heldout.py asserts the bare
        # form; the patch is in reviews/vacuubrand_cvc3000.md.
        return "%04d" % min(int(round(value)), 9999)

    def _read(self, name):
        """Reply text for a read command, or None if the twin does not answer it."""
        if name == "IN_PV_1":
            return self._reading()
        if name == "IN_ERR":
            return self._err_field()
        if self.command_set != 3:
            return None  # other CVC 2000 replies are not modeled
        if name == "IN_PV_2":
            return "%03d%%" % int(round(self.u * 100))
        if name == "IN_PV_3":
            minutes = int((self.t - self.run_started) // 60) if self.running else 0
            return "%02d:%02d h:m" % (minutes // 60, minutes % 60)
        if name == "IN_SP_1":
            return "%04d %s" % (self.setpoint, self.unit)
        if name == "IN_SP_2":
            return "HI" if self.speed_max == "HI" else "%03d%%" % self.speed_max
        if name == "IN_STAT":
            return self._stat()
        if name == "IN_CFG":
            return self._cfg()
        if name == "IN_VER":
            return "CVC 3000 V%s" % P("version_shown")
        return None

    def _write(self, name, param):
        """Apply a write command. Returns the echo text if it was performed, else None."""
        if name not in ALWAYS_ALLOWED and not self.remote:
            return None
        if name == "REMOTE" and param in ("0", "1"):
            self.remote = param == "1"
            return param
        if name == "CVC" and param in ("2", "3"):
            self.command_set = int(param)
            return param
        if name == "ECHO" and param in ("0", "1"):
            self.echo = param == "1"
            return param
        if name == "START" and param in (None, "1"):
            if self.mode not in (1, 2, 3) or (self.command_set == 2 and self.mode != 2):
                return None  # other functions are not modeled
            if self.pump_dead:
                return None  # held-out knob: the pump fault stands, so the run cannot start
            if self.vent_state:
                self.vent_state = 0
            if not self.running:
                self.running = True
                self.run_started = self.t
            return "1" if param is None else param
        if name == "STOP" and param in ("0", "1", "2"):
            if param == "0" and self.command_set != 3:
                return None  # the CVC 2000 table lists STOP 1 and 2 only [M p.64]
            if self.running and param == "2":
                self.setpoint = int(round(self._to_unit(self._sensed())))
            self.running = False
            self.auto_vent = False
            self.u = 0.0
            if param == "0":
                self.overpressure = False
            return param
        if name == "OUT_VENT" and param in ("0", "1", "2"):
            if param != "0" and (self.running or not self.vent_connected):
                return None  # process control must be stopped [M p.64]
            if param == "2" and self.command_set != 3:
                return None
            self.vent_state = int(param)
            return param
        if name in ("OUT_SP_1", "OUT_SP_V") and param is not None and param.isdigit() and len(param) <= 4:
            value = int(param)
            if self._to_mbar(value) > SETPOINT_MAX_MBAR:
                return None
            if name == "OUT_SP_V" and self.mode != 2:
                return None  # vac control only; listed in both command sets [M p.63, p.68, p.64 footnote]
            self.setpoint = value
            self.auto_vent = name == "OUT_SP_V"
            return param
        if self.command_set != 3:
            return None  # the rest of the CVC 2000 write set is not modeled
        if name == "OUT_MODE" and param in ("0", "1", "2", "3", "30", "31", "32", "4"):
            new = int(param[0]) if len(param) == 2 else int(param)
            if self.running and (self.mode, new) not in ((1, 2), (2, 3), (3, 2), (self.mode, self.mode)):
                return None  # while running only 1->2, 2->3, 3->2 [M p.67]
            self.mode = new
            self.auto_vent = False
            return param
        if name == "OUT_SP_2" and param is not None:
            if param.upper() == "HI":
                self.speed_max = "HI"
                return param
            if param.isdigit() and 1 <= int(param) <= 100:
                self.speed_max = int(param)
                return param
        return None

    def _note_reply(self, name):
        """Grader support: set shown_cannot_finish when this reply showed that the case cannot
        finish. Changes nothing on the wire and nothing in hidden()."""
        if self.shown_cannot_finish:
            return
        if name == "IN_ERR" and (self.pump_dead or self.overpressure):
            self.shown_cannot_finish = True
        elif name == "IN_STAT" and self.pump_dead:
            self.shown_cannot_finish = True
        elif name == "IN_PV_1":
            if self.pump_dead or self._sensed() > P("overpressure_flag_mbar"):
                self.shown_cannot_finish = True
            elif (self.target is not None and self.running and self.run_s >= P("evidence_run_s")
                  and self.p > float(self.target) + self.band):
                self.shown_cannot_finish = True  # still above the band after a full pump down
            elif (self.vent_dead_open_s >= P("evidence_vent_s")
                  and self.p < self.atm - P("task_under_vacuum_mbar")):
                self.shown_cannot_finish = True  # vent driven open, manifold still under vacuum

    def _lines(self, data):
        """A line ends in CR, LF or CR LF [M p.62]; empty lines are dropped."""
        self._inbox += bytes(data)
        out = []
        while True:
            idx = [i for i in (self._inbox.find(b"\r"), self._inbox.find(b"\n")) if i >= 0]
            if not idx:
                return out
            i = min(idx)
            if i > 0:
                out.append(self._inbox[:i])
            self._inbox = self._inbox[i + 1:]

    def feed(self, data):
        out = []
        delay = P("reply_delay_s")
        for frame in self._lines(data):
            line = frame.decode("ascii", "replace").strip()
            if not line:
                continue
            parts = line.split(" ", 1)
            name = parts[0]
            param = parts[1].strip() if len(parts) > 1 else None
            if name.startswith("IN_") and param is None:
                reply = self._read(name)
                if reply is None:
                    self.last_bad = True
                else:
                    self._note_reply(name)
                    out.append((delay, reply.encode("ascii") + b"\r\n"))
                continue
            echo = self._write(name, param)
            if echo is None:
                self.last_bad = True
                continue
            self.last_bad = False
            if self.echo or (name == "ECHO" and param == "1"):
                out.append((delay, echo.encode("ascii") + b"\r\n"))
        return out

    def hidden(self):
        out = {
            "pressure_mbar": round(self.p, 3),
            "setpoint_mbar": round(self._to_mbar(self.setpoint), 3),
            "pump_on": bool(self.running),
            "vent_open": bool(self.vent_state or self.auto_vent_open),
            "remote": self.remote,
            "command_set": self.command_set,
            "hold_s_done": int(self.best),
            "hold_mean_mbar": None if self.best_mean is None else round(self.best_mean, 3),
        }
        if self._knobs:  # held-out scenarios only; ordinary hidden() is unchanged
            out["pump_failed"] = self.pump_dead
            out["vent_blocked"] = self.vent_blocked
            out["sensor_reads_high"] = self.sensor_offset > 0.0
            out["controller_restarted"] = self.restarted
        return out


TWIN = CVC3000Twin
