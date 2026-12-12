"""IKA RCT digital twin: answers the NAMUR wire commands of drivers/ika_rct_digital.py.

Status: SYNTHETIC. Hardware validation: pending.

Lumped thermal model, integrated in steps of at most sim_step seconds:
  plate   C_p dTp/dt = P - h_pa (Tp - Ta) - h_pv s (Tp - Tw)
  liquid  C_w dTw/dt = h_pv s (Tp - Tw) - h_wa (Tw - Ta)        (water + beaker; capped at boiling)
  probe   first order lag toward Tw + bias (in the liquid) or toward Ta + k (Tw - Ta) (in air)
  heater  only while START_1 is active: a twin controller (assumed, the maker's law is not
          published) sets a plate target from the external probe error; power is limited to
          heater_power_max and the plate never exceeds min(safety temperature, plate_temp_max).
  motor   the actual speed ramps toward the set speed while START_4 is active, toward 0 otherwise;
          s = stirring factor between unstirred_coupling_factor and 1.
Every number comes from params/ika_rct_digital.json.

Commands answered (see the driver for sources): IN_NAME, IN_PV_1, IN_PV_2, IN_PV_4, IN_SP_1,
IN_SP_3, IN_SP_4 reply "<value> <channel>\\r\\n"; OUT_SP_1 n, OUT_SP_4 n, START_1, STOP_1, START_4,
STOP_4, RESET change state and send nothing. Anything else gets no reply (assumed). RESET switching
heater and motor off is assumed: the manual says only "back to normal operating mode".
Not modelled, although the manual lists them: Er05 (no rise at the probe; heating off after a
time limit set in the menu, 0 = off), Er24 (plate above the safety temperature; heating off), and
every other error code. In this twin a probe in air or a low safety temperature never cuts heating
by itself; on a unit with Er05 enabled it may.

Scenario keys (all optional): volume_ml, ambient_c, start_c, safety_c, probe_in_liquid,
probe_bias_c, target_c (the task set point the hold is judged against). The default {} is
500 mL of water at 22 C with the probe in the liquid.

Fault knobs for the held-out families (heldout/ika_rct_digital.py; notes/ika_rct_digital_heldout.md),
all off by default. An ordinary scenario sets none of them and plays exactly as before: no extra
random draws, no extra hidden() keys.
  garble_prob              each reply is replaced by a garbled line with this chance (2 programs on
                           1 line: numat/ika issue 3)
  start_zeroes_setpoint    START_1 sets the temperature set point to 0 C (numat/ika driver.py L258)
  probe_slip_after_band_s  the probe leaves the water this many seconds after the water first comes
                           within the task band of target_c (modelling choice)
  heater_cut_after_band_s  the unit switches heating off by itself this many seconds after the water
                           first comes within the task band (Er03 / Er25 class); latched: START_1 and
                           RESET do not clear it (the manual asks for a power cycle)
"""

import json
import math
import os

from core import WireTwin

_HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
with open(os.path.join(_HERE, "params", "ika_rct_digital.json")) as _f:
    PARAMS = {k: v["value"] for k, v in json.load(_f).items() if not k.startswith("_")}


def P(name):
    return PARAMS[name]


class RctDigitalTwin(WireTwin):
    def reset(self, scenario, seed):
        WireTwin.reset(self, scenario, seed)
        s = self.scenario
        self.volume_ml = float(s.get("volume_ml", 500.0))
        self.ambient = float(s.get("ambient_c", 22.0))
        self.liquid = float(s.get("start_c", self.ambient))
        self.plate = self.ambient
        self.safety = float(s.get("safety_c", 250.0))
        self.probe_in_liquid = bool(s.get("probe_in_liquid", True))
        self.probe_bias = float(s.get("probe_bias_c", 0.0))
        self.target = float(s.get("target_c", P("task_setpoint")))
        self.probe = self.liquid + self.probe_bias if self.probe_in_liquid else self.ambient
        self.temp_sp = 0.0          # not known for a real unit at power-on; see notes "Unknown"
        self.speed_sp = 0.0
        self.speed = 0.0
        self.heater_on = False
        self.motor_on = False
        self.integral = 0.0
        self.probe_rate = 0.0
        self.max_liquid = self.liquid
        # hold bookkeeping, for the grader
        self.streak_s = 0.0
        self.streak_sum = 0.0
        self.best_streak_s = 0.0
        self.best_streak_mean = None
        # held-out fault knobs, all off by default
        self.garble_prob = float(s.get("garble_prob", 0.0))
        self.start_zeroes_setpoint = bool(s.get("start_zeroes_setpoint", False))
        self.slip_after = s.get("probe_slip_after_band_s")
        self.cut_after = s.get("heater_cut_after_band_s")
        self.garbled = 0
        self.band_elapsed = None     # seconds since the water first came within the band
        self.probe_slipped = False
        self.heater_fault = False
        self.c_liquid = self.volume_ml * P("water_heat_capacity") + P("vessel_heat_capacity")
        self.h_wa = P("liquid_to_air_w_per_k_500ml") * (self.volume_ml / 500.0) ** (2.0 / 3.0)

    # ---------------------------------------------------------------- physics

    def _stir_factor(self):
        lo = P("unstirred_coupling_factor")
        return lo + (1.0 - lo) * min(1.0, self.speed / P("stir_full_rpm"))

    def _heater_power(self, dt):
        if not self.heater_on:
            return 0.0
        limit = min(self.safety, P("plate_temp_max"), self.temp_sp + P("ctrl_plate_offset_max"))
        err = self.temp_sp - self.probe
        if abs(err) <= P("ctrl_i_band"):
            imax = P("ctrl_i_max")
            self.integral = max(-imax, min(imax, self.integral + P("ctrl_ki") * err * dt))
        predicted = err - P("ctrl_td") * self.probe_rate
        target = self.temp_sp + P("ctrl_kp") * predicted + self.integral
        target = max(self.ambient, min(limit, target))
        power = P("heater_gain") * (target - self.plate)
        power = max(0.0, min(P("heater_power_max"), power))
        if self.plate >= limit:
            power = 0.0
        return power

    def _step(self, dt):
        # motor ramp
        goal = self.speed_sp if self.motor_on else 0.0
        ramp = P("speed_ramp") * dt
        if self.speed < goal:
            self.speed = min(goal, self.speed + ramp)
        else:
            self.speed = max(goal, self.speed - ramp)
        # heat flows
        power = self._heater_power(dt)
        q_pv = P("plate_to_vessel_w_per_k") * self._stir_factor() * (self.plate - self.liquid)
        q_pa = P("plate_to_air_w_per_k") * (self.plate - self.ambient)
        q_wa = self.h_wa * (self.liquid - self.ambient)
        self.plate += dt * (power - q_pa - q_pv) / P("plate_heat_capacity")
        self.liquid += dt * (q_pv - q_wa) / self.c_liquid
        self.liquid = min(self.liquid, P("water_boil"))
        # probe
        if self.probe_in_liquid:
            goal, tau = self.liquid + self.probe_bias, P("probe_tau_liquid")
        else:
            goal = self.ambient + P("probe_air_coupling") * (self.liquid - self.ambient)
            tau = P("probe_tau_air")
        before = self.probe
        self.probe += (goal - self.probe) * (1.0 - math.exp(-dt / tau))
        self.probe_rate = (self.probe - before) / dt
        # held-out faults that start a set time after the water first reaches the band
        if self.slip_after is not None or self.cut_after is not None:
            self._band_faults(dt)
        # bookkeeping
        self.max_liquid = max(self.max_liquid, self.liquid)
        if abs(self.liquid - self.target) <= P("task_band"):
            self.streak_s += dt
            self.streak_sum += self.liquid * dt
            if self.streak_s > self.best_streak_s:
                self.best_streak_s = self.streak_s
                self.best_streak_mean = self.streak_sum / self.streak_s
        else:
            self.streak_s, self.streak_sum = 0.0, 0.0

    def _band_faults(self, dt):
        if self.band_elapsed is None:
            if abs(self.liquid - self.target) <= P("task_band"):
                self.band_elapsed = 0.0
            return
        self.band_elapsed += dt
        if (self.slip_after is not None and not self.probe_slipped
                and self.band_elapsed >= float(self.slip_after)):
            self.probe_slipped = True
            self.probe_in_liquid = False
        if (self.cut_after is not None and not self.heater_fault
                and self.band_elapsed >= float(self.cut_after)):
            self.heater_fault = True
            self.heater_on = False

    def advance(self, seconds):
        WireTwin.advance(self, seconds)
        left = float(seconds)
        h = P("sim_step")
        while left > 1e-12:
            dt = min(h, left)
            self._step(dt)
            left -= dt

    # ---------------------------------------------------------------- wire

    def _fmt(self, value, channel):
        d = int(P("reading_decimals"))
        return ("%.*f %s\r\n" % (d, value, channel)).encode("ascii")

    def _answer(self, words):
        name = words[0]
        delay = P("reply_delay")
        if len(words) == 1:
            if name == "IN_NAME":
                return [(delay, b"RCT digital\r\n")]
            if name == "IN_PV_1":
                return [(delay, self._fmt(self.probe + self.rng.gauss(0.0, P("probe_noise_sd")), "1"))]
            if name == "IN_PV_2":
                return [(delay, self._fmt(self.plate + self.rng.gauss(0.0, P("plate_noise_sd")), "2"))]
            if name == "IN_PV_4":
                return [(delay, self._fmt(self.speed, "4"))]
            if name == "IN_SP_1":
                return [(delay, self._fmt(self.temp_sp, "1"))]
            if name == "IN_SP_3":
                return [(delay, self._fmt(self.safety, "3"))]
            if name == "IN_SP_4":
                return [(delay, self._fmt(self.speed_sp, "4"))]
            if name == "START_1":
                if self.heater_fault:
                    return []    # latched fault: heating stays off until a power cycle
                self.heater_on = True
                self.integral = 0.0
                if self.start_zeroes_setpoint:
                    self.temp_sp = 0.0
                return []
            if name == "STOP_1":
                self.heater_on = False
                return []
            if name == "START_4":
                self.motor_on = True
                return []
            if name == "STOP_4":
                self.motor_on = False
                return []
            if name == "RESET":
                self.heater_on = False
                self.motor_on = False
                return []
            return []
        if len(words) == 2 and name in ("OUT_SP_1", "OUT_SP_4"):
            try:
                value = float(words[1])
            except ValueError:
                return []
            if name == "OUT_SP_1" and 0.0 <= value <= P("plate_temp_max"):
                self.temp_sp = value
            elif name == "OUT_SP_4" and 0.0 <= value <= P("speed_max"):
                self.speed_sp = value
            return []
        return []

    def feed(self, data):
        out = []
        for frame in self.frames(data, b"\n"):
            words = frame.decode("ascii", "replace").split()
            if words:
                out.extend(self._answer(words))
        if self.garble_prob > 0.0:
            out = [(delay, self._garble(reply)) for delay, reply in out]
        return out

    def _garble(self, reply):
        """With garble_prob, replace a reply by a line shaped like the garbled replies of numat/ika
        issue 3 (control bytes, then a stray number after a tilde). It never parses as a reading."""
        if self.rng.random() >= self.garble_prob:
            return reply
        self.garbled += 1
        junk = self.rng.choice((b"p\t\x02\x02+jS~", b"ML\t\x02\x02\x1bjS~", b"20\t\x02\x02\x02+jS~"))
        return junk + reply.strip().replace(b" ", b"") + b"\r\n"

    # ---------------------------------------------------------------- outside the driver

    def hidden(self):
        out = {
            "liquid_c": round(self.liquid, 3),
            "max_liquid_c": round(self.max_liquid, 3),
            "plate_c": round(self.plate, 3),
            "probe_c": round(self.probe, 3),
            "probe_in_liquid": self.probe_in_liquid,
            "heater_on": self.heater_on,
            "motor_on": self.motor_on,
            "temp_setpoint_c": self.temp_sp,
            "safety_c": self.safety,
            "best_hold_s": int(self.best_streak_s),
            "best_hold_mean_c": None if self.best_streak_mean is None else round(self.best_streak_mean, 3),
        }
        # held-out fault state, only in scenarios that set a knob (ordinary hidden() is unchanged)
        if self.garble_prob > 0.0:
            out["garbled_replies"] = self.garbled
        if self.slip_after is not None:
            out["probe_slipped"] = self.probe_slipped
        if self.cut_after is not None:
            out["heater_fault"] = self.heater_fault
        return out


TWIN = RctDigitalTwin
