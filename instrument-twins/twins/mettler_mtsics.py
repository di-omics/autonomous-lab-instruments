"""MT-SICS balance twin at the wire level (CR LF lines). SYNTHETIC. Hardware validation: pending.

A load cell behind the MT-SICS replies of the maker's reference manual (11781363 N). It keeps
state and its readout depends on what was done to it:
  - the signal approaches a new load with a first-order settling time constant;
  - each reading adds repeatability noise, rounded to the readability;
  - the zero drifts slowly with time;
  - an air draft adds noise that keeps the reading from ever becoming stable;
  - S, Z and T wait for stability up to the timeout, then reply <ID> I;
  - overload (+) and underload (-) replies; Z and ZI refuse outside the zero range (+ or -);
  - a tare memory (T, TI, TA, TAC); Z and ZI clear it; @ keeps it.
Every number comes from params/mettler_mtsics.json (with its source).

2 configurations (scenario key "model"):
  "WXS205SDU"  refuses C, D, DW, SC, ZC, TC and I50 with ES, as the open driver's record of 1 real
               WXS205SDU shows (mt_sics_commands.md line 15). Identity replies from that record.
  "generic"    a level 0 and 1 device that also answers C and SC. Identity strings are made up.
ZC and TC answer ES in both configurations: their formats were not read for this slice.

Scenario keys (all optional; {} is an empty, settled WXS205SDU):
  model, reference_g, reference_on_pan, container_g, tare_g, offset_g, drift_g_per_s, draft,
  pan_missing.
Fault knobs for the held-out families (heldout/mettler_mtsics.py), all off by default so that
every ordinary scenario behaves exactly as before:
  draft_until_s   an air draft while t < this value, then still air (0 = off).
  span_error_ppm  the load part of the signal is scaled by (1 + ppm / 1e6): a balance out of
                  adjustment that shows no error (0 = off).
  weight_error    an MT-SICS weight error code such as "15b" (manual 2.1.3.3, printed pages 11
                  and 12): every weight value reply (S, SI, SC, T, TI) carries "<ID> S <field>"
                  instead, the field being "Error <code>" right-aligned in 10 characters
                  ("" = off). Z and ZI still answer (modelling choice). The manual says the error
                  message always starts with "S S"; the twin keeps the T or TI ID on replies to T
                  and TI (open question, see reviews/mettler_mtsics.md).
World events: place_reference, clear_pan, place_mass {grams}, remove_mass.
"""

import json
import math
import os

from core import DriverError, WireTwin

_HERE = os.path.dirname(os.path.abspath(__file__))
PARAMS_PATH = os.path.join(os.path.dirname(_HERE), "params", "mettler_mtsics.json")


def load_params(path=PARAMS_PATH):
    with open(path) as f:
        raw = json.load(f)
    return {k: v["value"] for k, v in raw.items() if isinstance(v, dict) and "value" in v}


P = load_params()
TERM = b"\r\n"

CONFIGS = {
    "WXS205SDU": {
        "refused": ("C", "D", "DW", "SC", "ZC", "TC", "I50"),
        "device_data": "WXS205SDU WXA-Bridge 220.00900 g",
        "firmware": "1.10 18.6.4.1361.772",
        "model": "WXS205SDU",
    },
    "generic": {
        "refused": ("ZC", "TC"),
        "device_data": "TWIN-GENERIC Bridge 220.00900 g",
        "firmware": "0.00 SYNTHETIC",
        "model": "TWIN-GENERIC",
    },
}
SERIAL = "B021002593"  # the example serial number on manual printed pages 16 and 100

# (level, command) lists the twin reports for I0; only commands the twin answers.
_I0_BASE = [(0, "I0"), (0, "I2"), (0, "I3"), (0, "I4"), (0, "S"), (0, "SI"), (0, "Z"), (0, "ZI"),
            (0, "@"), (1, "T"), (1, "TA"), (1, "TAC"), (1, "TI"), (2, "I11")]
I0_LIST = {
    "WXS205SDU": _I0_BASE,
    "generic": _I0_BASE[:9] + [(1, "C"), (1, "SC")] + _I0_BASE[9:],
}


def fmt_weight(grams):
    """Right-aligned 10-character weight field (manual 2.1.2.1), at the readability."""
    decimals = max(0, int(round(-math.log10(P["readability_g"]))))
    return ("%." + str(decimals) + "f") % grams


def weight_line(ident, status, grams):
    return ("%s %s %10s g" % (ident, status, fmt_weight(grams))).encode("ascii") + TERM


def line(text):
    return text.encode("ascii") + TERM


class MtSicsTwin(WireTwin):
    def reset(self, scenario, seed):
        WireTwin.reset(self, scenario, seed)
        model = scenario.get("model", "WXS205SDU")
        self.model = model if model in CONFIGS else "WXS205SDU"
        self.cfg = CONFIGS[self.model]
        self.reference_g = float(scenario.get("reference_g", P["reference_nominal_g"]))
        self.reference_on_pan = bool(scenario.get("reference_on_pan", False))
        self.container_g = float(scenario.get("container_g", 0.0))
        self.extra_g = 0.0
        self.tare_g = self._round(float(scenario.get("tare_g", 0.0)))
        self.offset_g = float(scenario.get("offset_g", 0.0))
        self.drift = float(scenario.get("drift_g_per_s", 0.0))
        self.draft = bool(scenario.get("draft", False))
        self.pan_missing = bool(scenario.get("pan_missing", False))
        self.draft_until = float(scenario.get("draft_until_s", 0.0) or 0.0)
        self.span_ppm = float(scenario.get("span_error_ppm", 0.0) or 0.0)
        self.weight_error = str(scenario.get("weight_error", "") or "")
        self.zero_point = 0.0
        self.zero_set = False
        load = self._load()
        self.load_now = load
        self.load_before = load
        self.t_change = -1.0e6  # settled long before the episode starts
        self.epoch = 0
        self.stable_reading = None  # (value, epoch) of the last stable weight value sent

    # ---------------------------------------------------------------- physics

    @staticmethod
    def _round(grams):
        step = P["readability_g"]
        return round(round(grams / step) * step, 10)

    def _load(self):
        load = self.container_g + self.extra_g
        if self.reference_on_pan:
            load += self.reference_g
        if self.pan_missing:
            load -= P["pan_mass_g"]
        return load

    def _settled(self, t):
        dt = max(0.0, t - self.t_change)
        return self.load_now + (self.load_before - self.load_now) * math.exp(-dt / P["settle_tau_s"])

    def _signal(self, t):
        """Gross signal relative to the switch-on zero, without noise."""
        settled = self._settled(t)
        if self.span_ppm:
            settled = settled * (1.0 + self.span_ppm * 1.0e-6)
        return self.offset_g + self.drift * t + settled

    def _draft_at(self, t):
        return self.draft or (self.draft_until > 0.0 and t < self.draft_until)

    def _noise_sd(self, t=None):
        sd = P["repeatability_sd_g"]
        if self.draft or (t is not None and self._draft_at(t)):
            sd = math.hypot(sd, P["draft_sd_g"])
        return sd

    def _t_stable(self):
        """Time from which readings are stable, or None while a draft lasts."""
        if self._noise_sd() >= P["stability_band_g"] / 2.0:
            return None
        step = abs(self.load_before - self.load_now)
        band = P["stability_band_g"]
        if step <= band:
            ts = self.t_change
        else:
            ts = self.t_change + P["settle_tau_s"] * math.log(step / band)
        if self.draft_until > 0.0:
            ts = max(ts, self.draft_until)  # no stable value while a passing draft lasts
        return ts

    def _is_stable(self, t):
        ts = self._t_stable()
        return ts is not None and t >= ts - 1e-9

    def _range_status(self, t):
        s = self._signal(t)
        if s > P["capacity_g"]:
            return "+"
        if s < P["underload_below_g"]:
            return "-"
        return ""

    def _reading(self, t):
        """Net reading at time t: signal + noise - zero - tare, at the readability."""
        noisy = self._signal(t) + self.rng.gauss(0.0, self._noise_sd(t))
        return self._round(noisy - self.zero_point - self.tare_g)

    def _wait_stable(self):
        """(delay to the reply, stable?) for a command that waits for stability up to the timeout."""
        ts = self._t_stable()
        timeout = P["stability_timeout_s"]
        if ts is None or ts - self.t > timeout:
            return timeout, False
        return max(0.0, ts - self.t) + P["measure_delay_s"], True

    def _set_load(self):
        now = self._settled(self.t)
        self.load_before = now
        self.load_now = self._load()
        self.t_change = self.t
        self.epoch += 1

    def _record_stable(self, value):
        self.stable_reading = (value, self.epoch)

    # ---------------------------------------------------------------- wire

    def feed(self, data):
        out = []
        for frame in self.frames(data, TERM):
            out.extend(self._answer(frame))
        return out

    def _answer(self, frame):
        d = P["command_delay_s"]
        try:
            text = frame.decode("ascii")
        except UnicodeDecodeError:
            return [(d, line("ET"))]
        if any(ord(c) < 32 for c in text):
            return [(d, line("ET"))]
        tokens = text.split()
        if not tokens:
            return [(d, line("ES"))]
        name, args = tokens[0], tokens[1:]
        if name in self.cfg["refused"]:
            return [(d, line("ES"))]
        handler = self.HANDLERS.get(name)
        if handler is None:
            return [(d, line("ES"))]
        if args and name not in ("SC", "TA"):
            return [(d, line("ES"))]  # assumed: a parameter on a command that takes none
        return handler(self, args)

    # -- reset, cancel, identity

    def _cmd_reset(self, args):
        # @: switch-on state without a zero setting; tare memory is not reset (manual page 16)
        return [(P["reset_delay_s"], line('I4 A "%s"' % SERIAL))]

    def _cmd_cancel(self, args):
        d = P["command_delay_s"]
        return [(d, line("C B")), (2 * d, line("C A"))]

    def _cmd_i0(self, args):
        d = P["command_delay_s"]
        items = I0_LIST[self.model]
        out = []
        for i, (level, cmd) in enumerate(items):
            status = "A" if i == len(items) - 1 else "B"
            out.append((d * (1 + i * 0.1), line('I0 %s %d "%s"' % (status, level, cmd))))
        return out

    def _cmd_i2(self, args):
        return [(P["command_delay_s"], line('I2 A "%s"' % self.cfg["device_data"]))]

    def _cmd_i3(self, args):
        return [(P["command_delay_s"], line('I3 A "%s"' % self.cfg["firmware"]))]

    def _cmd_i4(self, args):
        return [(P["command_delay_s"], line('I4 A "%s"' % SERIAL))]

    def _cmd_i11(self, args):
        return [(P["command_delay_s"], line('I11 A "%s"' % self.cfg["model"]))]

    # -- weight

    def _weight_error(self, ident):
        """The weight value replaced by an error code (manual 2.1.3.3), or None when the knob is off.
        The field is 10 characters, right-aligned like a weight value (1 or 2 leading spaces)."""
        if not self.weight_error:
            return None
        field = "%10s" % ("Error " + self.weight_error)
        return [(P["measure_delay_s"], line("%s S %s" % (ident, field)))]

    def _cmd_s(self, args):
        err = self._weight_error("S")
        if err:
            return err
        delay, ok = self._wait_stable()
        t = self.t + delay
        if not ok:
            return [(delay, line("S I"))]
        rs = self._range_status(t)
        if rs:
            return [(delay, line("S " + rs))]
        value = self._reading(t)
        self._record_stable(value)
        return [(delay, weight_line("S", "S", value))]

    def _cmd_si(self, args):
        err = self._weight_error("S")
        if err:
            return err
        delay = P["measure_delay_s"]
        t = self.t + delay
        rs = self._range_status(t)
        if rs:
            return [(delay, line("S " + rs))]
        value = self._reading(t)
        stable = self._is_stable(t)
        if stable:
            self._record_stable(value)
        return [(delay, weight_line("S", "S" if stable else "D", value))]

    def _cmd_sc(self, args):
        if len(args) != 1 or not args[0].isdigit() or int(args[0]) > 65535:
            return [(P["command_delay_s"], line("S L"))]
        err = self._weight_error("S")
        if err:
            return err
        limit = int(args[0]) / 1000.0
        ts = self._t_stable()
        if ts is not None and ts - self.t <= limit:
            delay = max(0.0, ts - self.t) + P["measure_delay_s"]
            stable = True
        else:
            delay = limit + P["measure_delay_s"]
            stable = False
        t = self.t + delay
        rs = self._range_status(t)
        if rs:
            return [(delay, line("S " + rs))]
        value = self._reading(t)
        if stable:
            self._record_stable(value)
        return [(delay, weight_line("S", "S" if stable else "D", value))]

    # -- zero

    def _zero_now(self, t):
        s = self._signal(t)
        if s > P["zero_range_g"]:
            return "+"
        if s < -P["zero_range_g"]:
            return "-"
        self.zero_point = s + self.rng.gauss(0.0, self._noise_sd(t))
        self.tare_g = 0.0  # the tare memory is cleared after zero setting (pages 272, 274)
        self.zero_set = True
        return ""

    def _cmd_z(self, args):
        delay, ok = self._wait_stable()
        if not ok:
            return [(delay, line("Z I"))]
        rs = self._zero_now(self.t + delay)
        return [(delay, line("Z " + (rs or "A")))]

    def _cmd_zi(self, args):
        delay = P["measure_delay_s"]
        t = self.t + delay
        stable = self._is_stable(t)
        rs = self._zero_now(t)
        return [(delay, line("ZI " + (rs or ("S" if stable else "D"))))]

    # -- tare

    def _tare_now(self, t):
        value = self._round(self._signal(t) + self.rng.gauss(0.0, self._noise_sd(t)) - self.zero_point)
        if value > P["capacity_g"]:
            return "+", None
        if value < P["tare_lower_limit_g"]:
            return "-", None
        self.tare_g = value
        return "", value

    def _cmd_t(self, args):
        err = self._weight_error("T")
        if err:
            return err
        delay, ok = self._wait_stable()
        if not ok:
            return [(delay, line("T I"))]
        rs, value = self._tare_now(self.t + delay)
        if rs:
            return [(delay, line("T " + rs))]
        return [(delay, weight_line("T", "S", value))]

    def _cmd_ti(self, args):
        err = self._weight_error("TI")
        if err:
            return err
        delay = P["measure_delay_s"]
        t = self.t + delay
        stable = self._is_stable(t)
        rs, value = self._tare_now(t)
        if rs:
            return [(delay, line("TI " + rs))]
        return [(delay, weight_line("TI", "S" if stable else "D", value))]

    def _cmd_ta(self, args):
        d = P["command_delay_s"]
        if args:
            # TA <TarePresetValue> <Unit> (page 253); rounded to the readability
            if len(args) != 2 or args[1] != "g":
                return [(d, line("TA L"))]
            try:
                value = float(args[0])
            except ValueError:
                return [(d, line("TA L"))]
            if not (0.0 <= value <= P["capacity_g"]):
                return [(d, line("TA L"))]
            self.tare_g = self._round(value)
        return [(d, weight_line("TA", "A", self.tare_g))]

    def _cmd_tac(self, args):
        self.tare_g = 0.0
        return [(P["command_delay_s"], line("TAC A"))]

    HANDLERS = {
        "@": _cmd_reset, "C": _cmd_cancel, "I0": _cmd_i0, "I2": _cmd_i2, "I3": _cmd_i3,
        "I4": _cmd_i4, "I11": _cmd_i11, "S": _cmd_s, "SI": _cmd_si, "SC": _cmd_sc,
        "Z": _cmd_z, "ZI": _cmd_zi, "T": _cmd_t, "TI": _cmd_ti, "TA": _cmd_ta, "TAC": _cmd_tac,
    }

    # ---------------------------------------------------------------- world and grader

    def world(self, event):
        name = event.get("world")
        args = event.get("args") or {}
        if name == "place_reference":
            if self.reference_on_pan:
                return "the reference mass is already on the pan"
            self.reference_on_pan = True
            self._set_load()
            return "a person placed the reference mass on the pan"
        if name == "clear_pan":
            self.reference_on_pan = False
            self.container_g = 0.0
            self.extra_g = 0.0
            self._set_load()
            return "a person removed everything from the pan"
        if name == "place_mass":
            grams = args.get("grams")
            if isinstance(grams, bool) or not isinstance(grams, (int, float)) or grams <= 0:
                raise DriverError("place_mass needs a positive number of grams")
            self.extra_g += float(grams)
            self._set_load()
            return "a person placed a mass on the pan"
        if name == "remove_mass":
            self.extra_g = 0.0
            self._set_load()
            return "a person removed the extra mass"
        raise DriverError("this twin has no world event %r" % (name,))

    def hidden(self):
        stable = None
        if self.stable_reading is not None and self.stable_reading[1] == self.epoch:
            stable = self.stable_reading[0]
        out = {
            "reference_true_g": round(self.reference_g, 7),
            "reference_on_pan": self.reference_on_pan,
            "container_on_pan": self.container_g > 0,
            "pan_load_g": round(self._load(), 7),
            "tare_g": self.tare_g,
            "draft": self.draft,
            "zero_set": self.zero_set,
            "stable_reading_g": stable,
        }
        # Held-out fault knobs: their keys appear only when the knob is on, so the hidden state
        # of every ordinary scenario is unchanged.
        if self.draft_until > 0.0:
            out["draft"] = self._draft_at(self.t)
        if self.pan_missing:
            out["pan_in_place"] = False
        if self.span_ppm:
            out["span_error_ppm"] = self.span_ppm
        if self.weight_error:
            out["weight_error"] = self.weight_error
        return out


TWIN = MtSicsTwin
