"""VACUUBRAND CVC 3000 vacuum controller: RS-232 ASCII driver backend.

Status: SYNTHETIC. Hardware validation: pending. This driver was read against the
documents below and exercised only against the twin in twins/vacuubrand_cvc3000.py.
A passing test shows the code matches the documents, not that a unit obeys it.

Sources (facts only; this code is written from scratch):
  [M] VACUUBRAND CVC 3000 user manual, third-party copy, pages 61 to 69 (interface chapter):
      https://www.manualsdir.com/manuals/715264/vacuubrand-cvc-3000.html?page=62
      p.61 interface settings, p.62 rules and CVC 2000 read commands, p.63 to 64 CVC 2000
      write commands, p.65 to 67 CVC 3000 read commands, p.67 to 68 CVC 3000 write
      commands, p.69 footnotes (REMOTE, ECHO, CVC).
  [D] PyLabware (MIT) vacuubrand_cvc_3000.py at commit fbf287c7866ad3ac1e1a3bc44845035b8ae4a7b9:
      https://github.com/croningp/pylabware/blob/fbf287c7866ad3ac1e1a3bc44845035b8ae4a7b9/PyLabware/devices/vacuubrand_cvc_3000.py
      Used to cross-check command names and for the method names below. No code was copied.

Wire rules [M p.62]: commands in capital letters, a blank between command and parameter,
the line may end in CR, LF or CR LF (this driver sends CR LF), replies always end in CR LF,
replies carry leading zeros, at most 10 commands per second. Read commands and REMOTE, CVC
and STORE may always be sent; every other write command needs remote on. With ECHO 1 a
write command returns a value, and only when it was performed correctly [M p.68, p.69].
After power on the controller speaks the CVC 2000 command set until it gets "CVC 3"
[M p.69]. IN_ERR position 9 says whether the last interface command was incorrect [M p.66].

Method names follow [D]: initialize_device, set_echo, set_remote, get_status,
get_configuration, check_errors, start_pressure_regulation, stop_pressure_regulation,
set_mode, get_pump_speed, set_pump_speed, get_pressure, set_pressure,
get_pressure_setpoint, vent_on, vent_off, vent_auto. Added here: get_errors (the parsed
error field without raising), get_version (IN_VER, [M p.67]; [D] has the command but no
method of that name), set_pressure_with_vent (OUT_SP_V), set_command_set (CVC 2 or 3).

Not implemented, on purpose: STORE (writes settings to permanent memory [M p.68]),
program commands OUT_SP_P*, OUT_CFG, OUT_SENSOR, OUT_SP_3 to OUT_SP_6.
Serial settings are chosen in the controller menu: 2400 to 19200 baud, 8-N-1, 7-O-1 or
7-E-1, handshake off, Xon-Xoff or RTS-CTS [M p.61]; [D] uses 19200 8N1 RTS/CTS.
"""

import re

from core import CommandRejected, DeviceError, DriverError, ProtocolError, TransportTimeout

TERM = b"\r\n"
UNITS = {0: "mbar", 1: "Torr", 2: "hPa"}
TORR_PER_MBAR = 0.750061683  # derived: 1 Torr = 101325/760 Pa, 1 mbar = 100 Pa

MODES = {0: "vacuu_lan", 1: "pump_down", 2: "vac_control", 3: "auto", 4: "program", 5: "measuring_device"}
MODE_PARAMS = (0, 1, 2, 3, 30, 31, 32, 4)  # OUT_MODE parameters [M p.67]
CONTROL_STATES = {
    0: "control off",
    1: "pumping down, above the set vacuum",
    2: "set vacuum reached",
    3: "below the set vacuum",
}
# IN_ERR, CVC 3000 set, positions 1 to 9 as read on [M p.66]. [D] lists positions 7 and 8 the
# other way round (external error, then catch pot); see the notes file, Unknown.
ERROR_FIELDS_3000 = (
    "pump", "inline_valve", "coolant_valve", "vent_valve", "overpressure",
    "pressure_transducer", "catchpot_full", "external", "last_command_incorrect",
)
# IN_ERR, CVC 2000 set, 4 positions [M p.63].
ERROR_FIELDS_2000 = ("pump_electronics", "overpressure", "pressure_transducer", "last_command_incorrect")
CONFIG_FIELDS = (
    "mode", "language", "unit", "autostart", "acoustic_signal", "vario_pump", "vms",
    "inline_valve", "coolant_valve", "vent_valve", "fault_indicator", "level_sensor",
    "remote_module", "sensor_number", "sensor_count", "remote",
)
STATUS_FIELDS = ("pump_on", "inline_valve_open", "coolant_valve_open", "vent_valve_open", "mode", "control_state")


class InvalidArgument(DriverError):
    """A call argument the driver refuses before anything is sent."""


class CommandIncorrect(CommandRejected):
    """The controller flagged the last interface command as incorrect (IN_ERR position 9)."""


class ControllerFault(DeviceError):
    """IN_ERR reports a fault other than an incorrect command."""


# ------------------------------------------------------------------ build

def _cmd(name, param=None):
    text = name if param is None else "%s %s" % (name, param)
    return text.encode("ascii") + TERM


def _int_arg(value, low, high, what):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise InvalidArgument("%s must be a number, got %r" % (what, value))
    if value != value or value in (float("inf"), float("-inf")):
        raise InvalidArgument("%s must be finite" % what)
    v = int(round(value))
    if not (low <= v <= high):
        raise InvalidArgument("%s must be %d to %d, got %r" % (what, low, high, value))
    return v


def _flag(value, what):
    if value in (0, 1, True, False) and not isinstance(value, float):
        return 1 if value else 0
    raise InvalidArgument("%s must be 0 or 1 (or a bool), got %r" % (what, value))


def build_read_pressure():
    return _cmd("IN_PV_1")


def build_read_speed():
    return _cmd("IN_PV_2")


def build_read_setpoint():
    return _cmd("IN_SP_1")


def build_read_speed_setpoint():
    return _cmd("IN_SP_2")


def build_read_status():
    return _cmd("IN_STAT")


def build_read_errors():
    return _cmd("IN_ERR")


def build_read_config():
    return _cmd("IN_CFG")


def build_read_version():
    return _cmd("IN_VER")


def build_set_pressure(value):
    """OUT_SP_1 XXXX, in the controller's preselected unit [M p.63, p.68]."""
    return _cmd("OUT_SP_1", "%04d" % _int_arg(value, 0, 9999, "set vacuum"))


def build_set_pressure_with_vent(value):
    """OUT_SP_V XXXX: set vacuum with venting, vac control only [M p.63, p.64 footnote]."""
    return _cmd("OUT_SP_V", "%04d" % _int_arg(value, 0, 9999, "set vacuum"))


def build_set_speed(percent):
    """OUT_SP_2 XXX: maximum speed in % or HI [M p.68]."""
    if isinstance(percent, str) and percent.upper() == "HI":
        return _cmd("OUT_SP_2", "HI")
    return _cmd("OUT_SP_2", "%03d" % _int_arg(percent, 1, 100, "speed"))


def build_set_mode(mode):
    if isinstance(mode, bool) or mode not in MODE_PARAMS:
        raise InvalidArgument("mode must be one of %s, got %r" % (MODE_PARAMS, mode))
    return _cmd("OUT_MODE", "%d" % mode)


def build_start(param=None):
    """START [M p.68] shows no parameter. [D] line 160 sends "START 1"; pass param=1 for that form."""
    if param is None:
        return _cmd("START")
    return _cmd("START", "%d" % _int_arg(param, 1, 1, "start parameter"))


def build_stop(mode=1):
    """STOP 0 stop and clear fault, STOP 1 stop, STOP 2 stop and adopt the set vacuum [M p.68]."""
    return _cmd("STOP", "%d" % _int_arg(mode, 0, 2, "stop parameter"))


def build_remote(on):
    return _cmd("REMOTE", "%d" % _flag(on, "remote"))


def build_echo(on):
    return _cmd("ECHO", "%d" % _flag(on, "echo"))


def build_command_set(n):
    """CVC 2 or CVC 3 [M p.68]. [D] line 135 sends "CVC 3000"; this driver keeps to the manual."""
    if n not in (2, 3) or isinstance(n, bool):
        raise InvalidArgument("command set must be 2 or 3, got %r" % (n,))
    return _cmd("CVC", "%d" % n)


def build_vent(state):
    """OUT_VENT 0 close, 1 open, 2 vent to atmosphere (at most 1050 mbar) [M p.68]."""
    return _cmd("OUT_VENT", "%d" % _int_arg(state, 0, 2, "vent state"))


# ------------------------------------------------------------------ parse

def _text(line):
    if not isinstance(line, (bytes, bytearray)):
        raise ProtocolError("reply is not bytes: %r" % (line,))
    try:
        text = bytes(line).decode("ascii")
    except UnicodeDecodeError:
        raise ProtocolError("reply is not ASCII: %r" % (bytes(line),))
    text = text.rstrip("\r\n")
    if not text.strip():
        raise ProtocolError("empty reply")
    return text.strip()


_PRESSURE = re.compile(r"^(\d{1,4}(?:\.\d+)?)(?:\s+(mbar|Torr|hPa))?$")
_SETPOINT = re.compile(r"^(\d{1,4})(?:\s+(mbar|Torr|hPa))?$")
_SPEED = re.compile(r"^(?:(\d{1,3})\s*%|(HI)\s*%?)$")
_VERSION = re.compile(r"^(CVC\s*\d+)\s+V\s?(\d+\.\d+)$")


def parse_pressure(line):
    """IN_PV_1. CVC 3000 set: "XXXX.X mbar/Torr/hPa" [M p.65]. CVC 2000 set: "XXXX mbar/Torr/hPa"
    as printed in the Response column of [M p.62] (read through a text extraction). A bare number
    with no unit is also accepted (the twin's CVC 2000 form); no source shows that form.
    Returns (value, unit); unit is None when the reply carries none."""
    text = _text(line)
    m = _PRESSURE.match(text)
    if not m:
        raise ProtocolError("not a pressure reply: %r" % text)
    return float(m.group(1)), m.group(2)


def parse_setpoint(line):
    """IN_SP_1: "XXXX mbar/Torr/hPa" [M p.66]. Returns (int value, unit or None)."""
    text = _text(line)
    m = _SETPOINT.match(text)
    if not m:
        raise ProtocolError("not a set vacuum reply: %r" % text)
    return int(m.group(1)), m.group(2)


def parse_speed(line):
    """IN_PV_2 / IN_SP_2: "XXX%" with 1 to 100 % or HI [M p.65, p.66]. Returns an int or "HI"."""
    text = _text(line)
    m = _SPEED.match(text)
    if not m:
        raise ProtocolError("not a speed reply: %r" % text)
    return "HI" if m.group(2) else int(m.group(1))


def parse_status(line):
    """IN_STAT, CVC 3000 set: 6 digits [M p.66]. Returns a dict."""
    text = _text(line)
    if len(text) != 6 or not text.isdigit():
        raise ProtocolError("not a 6-digit status reply: %r" % text)
    d = [int(c) for c in text]
    if d[0] > 1 or d[1] > 1 or d[2] > 1 or d[3] > 1 or d[4] > 5 or d[5] > 3:
        raise ProtocolError("status digit out of range: %r" % text)
    return {
        "pump_on": bool(d[0]),
        "inline_valve_open": bool(d[1]),
        "coolant_valve_open": bool(d[2]),
        "vent_valve_open": bool(d[3]),
        "mode": MODES[d[4]],
        "control_state": d[5],
        "control_text": CONTROL_STATES[d[5]],
        "raw": text,
    }


def parse_errors(line):
    """IN_ERR: 9 positions in the CVC 3000 set [M p.66], 4 in the CVC 2000 set [M p.63].
    Returns {field: bool}."""
    text = _text(line)
    if not text or set(text) - set("01"):
        raise ProtocolError("not an error bit field: %r" % text)
    if len(text) == 9:
        fields = ERROR_FIELDS_3000
    elif len(text) == 4:
        fields = ERROR_FIELDS_2000
    else:
        raise ProtocolError("error field has %d positions, expected 9 or 4: %r" % (len(text), text))
    return {name: c == "1" for name, c in zip(fields, text)}


def parse_config(line):
    """IN_CFG, CVC 3000 set: 16 hexadecimal characters [M p.65]. Returns a dict."""
    text = _text(line)
    if len(text) != 16 or set(text.upper()) - set("0123456789ABCDEF"):
        raise ProtocolError("not a 16-character configuration reply: %r" % text)
    v = [int(c, 16) for c in text]
    if v[0] not in MODES or v[2] not in UNITS:
        raise ProtocolError("configuration code out of range: %r" % text)
    out = dict(zip(CONFIG_FIELDS, v))
    out["mode"] = MODES[v[0]]
    out["unit"] = UNITS[v[2]]
    for name in CONFIG_FIELDS[3:13] + ("remote",):
        out[name] = bool(out[name])
    out["raw"] = text
    return out


def parse_version(line):
    """IN_VER: "CVC 3000 VX.XX" [M p.67]. Returns {"name", "version"}."""
    text = _text(line)
    m = _VERSION.match(text)
    if not m:
        raise ProtocolError("not a version reply: %r" % text)
    return {"name": re.sub(r"\s+", " ", m.group(1)), "version": m.group(2)}


def parse_echo(line, sent):
    """The return value of a write command with ECHO 1 [M p.68, p.69]. No source read shows its
    exact text: the manual says only that a value is returned; [D] lines 228 to 249 say the
    parameter is echoed and compare the reply, parsed as an int, with the value sent (line 476
    does this for OUT_SP_V). This parser compares as a number and raises ProtocolError on a
    mismatch. There is no evidence example for it."""
    text = _text(line)
    try:
        if float(text) == float(sent):
            return text
    except ValueError:
        if text.upper() == str(sent).upper():
            return text
    raise ProtocolError("echo %r does not match the parameter sent %r" % (text, sent))


def to_mbar(value, unit):
    if value is None or unit is None:
        return None
    if unit == "Torr":
        return value / TORR_PER_MBAR
    return float(value)  # mbar and hPa are the same size


def from_mbar(value_mbar, unit):
    if unit == "Torr":
        return value_mbar * TORR_PER_MBAR
    return float(value_mbar)


# ------------------------------------------------------------------ backend

class Backend:
    """Talks to 1 CVC 3000 over a Transport. Every call returns plain data or raises a DriverError."""

    def __init__(self, transport, timeout=1.0):
        self.transport = transport
        self.timeout = timeout
        self.echo = False      # the driver's belief; set by set_echo
        self.unit = None       # learned from IN_CFG
        self.command_set = None

    # -- line level

    def _ask(self, command):
        self.transport.reset_input()
        self.transport.write(command)
        return self.transport.read_until(TERM, self.timeout)

    def _check_last_command(self):
        errors = parse_errors(self._ask(build_read_errors()))
        if errors.get("last_command_incorrect"):
            raise CommandIncorrect("IN_ERR", "the controller flagged the last command as incorrect")
        return errors

    def _write(self, command, param):
        """Send a write command. With echo on, read and check the return value; a missing return
        value means the command was not performed [M p.69], so IN_ERR is read to say why.
        With echo off, IN_ERR position 9 is read to confirm the command was accepted."""
        self.transport.reset_input()
        self.transport.write(command)
        if self.echo:
            try:
                line = self.transport.read_until(TERM, self.timeout)
            except TransportTimeout:
                self._check_last_command()
                raise TransportTimeout("no return value to %r and IN_ERR shows no incorrect command"
                                       % command.decode("ascii").strip())
            if param is None:
                return _text(line)
            return parse_echo(line, param)
        self._check_last_command()
        return None

    # -- reads (always allowed)

    def get_pressure(self):
        """IN_PV_1. Returns {"value", "unit", "mbar"}; unit comes from the reply or from IN_CFG."""
        value, unit = parse_pressure(self._ask(build_read_pressure()))
        unit = unit or self.unit
        mbar = to_mbar(value, unit)
        return {"value": value, "unit": unit, "mbar": None if mbar is None else round(mbar, 1)}

    def get_pressure_setpoint(self):
        value, unit = parse_setpoint(self._ask(build_read_setpoint()))
        unit = unit or self.unit
        mbar = to_mbar(value, unit)
        return {"value": value, "unit": unit, "mbar": None if mbar is None else round(mbar, 1)}

    def get_pump_speed(self):
        """IN_PV_2: current speed in % (CVC 3000 set)."""
        return parse_speed(self._ask(build_read_speed()))

    def get_pump_speed_setpoint(self):
        return parse_speed(self._ask(build_read_speed_setpoint()))

    def get_status(self):
        return parse_status(self._ask(build_read_status()))

    def get_errors(self):
        return parse_errors(self._ask(build_read_errors()))

    def check_errors(self):
        """Raise ControllerFault if IN_ERR shows any fault, CommandIncorrect if only position 9."""
        errors = self.get_errors()
        faults = [k for k, v in errors.items() if v and k != "last_command_incorrect"]
        if faults:
            raise ControllerFault("IN_ERR", "controller reports: %s" % ", ".join(faults))
        if errors.get("last_command_incorrect"):
            raise CommandIncorrect("IN_ERR", "the controller flagged the last command as incorrect")
        return errors

    def get_configuration(self):
        cfg = parse_config(self._ask(build_read_config()))
        self.unit = cfg["unit"]
        return cfg

    def get_version(self):
        return parse_version(self._ask(build_read_version()))

    # -- writes

    def set_remote(self, on):
        """REMOTE 0/1 may always be sent [M p.62]. Switching can create a dangerous state if a
        local process is running [M p.69 footnote]."""
        flag = _flag(on, "remote")
        return self._write(build_remote(flag), flag)

    def set_echo(self, on):
        flag = _flag(on, "echo")
        cmd = build_echo(flag)
        if flag:
            self.echo = True
            return self._write(cmd, flag)
        self.echo = False
        return self._write(cmd, None)

    def set_command_set(self, n):
        result = self._write(build_command_set(n), n)
        self.command_set = n
        return result

    def set_mode(self, mode):
        return self._write(build_set_mode(mode), mode)

    def _setpoint_value(self, pressure, unit):
        if unit is None:
            return pressure, self.unit
        if unit not in ("mbar", "Torr", "hPa"):
            raise InvalidArgument("unit must be mbar, Torr or hPa, got %r" % (unit,))
        if self.unit is None:
            self.get_configuration()
        if isinstance(pressure, bool) or not isinstance(pressure, (int, float)):
            raise InvalidArgument("pressure must be a number, got %r" % (pressure,))
        return from_mbar(to_mbar(float(pressure), unit), self.unit), self.unit

    def set_pressure(self, pressure, unit=None):
        """OUT_SP_1. pressure is in the controller's unit, or in `unit` (converted here)."""
        value, ctl_unit = self._setpoint_value(pressure, unit)
        cmd = build_set_pressure(value)
        sent = int(cmd.split()[1])
        self._write(cmd, sent)
        return {"value": sent, "unit": ctl_unit}

    def set_pressure_with_vent(self, pressure, unit=None):
        value, ctl_unit = self._setpoint_value(pressure, unit)
        cmd = build_set_pressure_with_vent(value)
        sent = int(cmd.split()[1])
        self._write(cmd, sent)
        return {"value": sent, "unit": ctl_unit}

    def set_pump_speed(self, speed):
        cmd = build_set_speed(speed)
        self._write(cmd, cmd.split()[1].decode("ascii"))
        return speed

    def start_pressure_regulation(self):
        return self._write(build_start(), None)

    def stop_pressure_regulation(self, mode=1):
        return self._write(build_stop(mode), mode)

    def vent_on(self):
        return self._write(build_vent(1), 1)

    def vent_off(self):
        return self._write(build_vent(0), 0)

    def vent_auto(self):
        """OUT_VENT 2: vent until atmospheric pressure, at most 1050 mbar [M p.68]."""
        return self._write(build_vent(2), 2)

    def initialize_device(self):
        """REMOTE 1 (always allowed), ECHO 1, CVC 3, read IN_CFG, then vac control mode (OUT_MODE 2).
        [D] initialize_device does the same steps with ECHO first; the manual allows REMOTE at
        any time but ECHO only in remote [M p.62], so REMOTE goes first here. Returns IN_CFG."""
        self.echo = False
        self.transport.reset_input()
        self.transport.write(build_remote(1))
        try:  # the echo state after power on is not documented: a return value may come or not
            self.transport.read_until(TERM, 0.3)
        except TransportTimeout:
            pass
        self.set_echo(1)
        self.set_command_set(3)
        cfg = self.get_configuration()
        if not cfg["remote"]:
            raise CommandRejected("REMOTE", "IN_CFG shows remote off after REMOTE 1")
        status = self.get_status()
        if not status["pump_on"]:
            self.set_mode(2)
            cfg = self.get_configuration()
        return cfg
