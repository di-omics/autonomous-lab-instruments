"""IKA RCT digital magnetic stirrer with heating: RS 232 / USB (virtual COM) backend.

Status: SYNTHETIC. Hardware validation: pending. This code was read against the sources below
and checked only against the twin and the written examples in evidence/ika_rct_digital.json.

Sources (facts and call names only; no code was copied):
  M  = IKA operating instructions, IKA Plate (RCT digital) / RCT 5 digital, chapter "Interfaces
       and outputs" (Spanish edition, HTML copy):
       https://www.manualslib.es/manual/293853/Ika-Rct-Digital-650-W.html?page=15 (printed page 29:
       9600 bit/s, 7 data bits, even parity, 1 stop bit; capital letters; at least 1 space between
       command and value; every command ends with blank CR blank LF; decimal point is ".")
       ?page=16 (printed pages 30 to 31: the NAMUR command table)
  P  = PyLabware (MIT), PyLabware/devices/ika_rct_digital.py at commit
       fbf287c7866ad3ac1e1a3bc44845035b8ae4a7b9
  N  = numat/ika (GPL-3.0, read for facts only), ika/util.py at commit
       0b06a1b4322367ee0a6130b9f36fbb97e280aacf. Its hotplate class is written for the IKA
       RET control-visc, not the RCT digital (its README lists the models), so N is a fact about a
       related IKA hotplate on the same NAMUR command set, not about this model.

Wire format used here:
  command  = NAME [" " value] " \\r \\n"        (M p.29; P L88 command_terminator " \\r \\n")
  reply    = text "\\r\\n"                       (P L89 reply_terminator "\\r\\n")
  readings = "<number> <channel digit>"         (P L26-38 drop the last 2 characters before float();
                                                P does not show what they are. N L62, for the
                                                RET control-visc, checks the reply ends with the
                                                command's last character; M p.29: at least 1 space
                                                between parameters. The shape is an inference from
                                                these 3; no source shows a sample reply.)
  Set, start, stop and reset commands get no reply read (P sends them with no "reply" entry and
  does not read). No source says the unit sends nothing back to them; see notes "Unknown".

Method names follow P (class RCTDigitalHotplate): get_temperature(sensor), get_temperature_setpoint,
set_temperature, get_speed, get_speed_setpoint, set_speed, start_temperature_regulation,
stop_temperature_regulation, start_stirring, stop_stirring. P defines IN_NAME (L24), IN_SP_3 (L36)
and RESET (L60) as commands without a public method; here they are get_name,
get_safety_temperature and reset.
"""

import math

from core import DriverError, ProtocolError

TERM_OUT = b" \r \n"   # M p.29 (0x20 0x0D 0x20 0x0A); P L88
TERM_IN = b"\n"        # replies end with CR LF (P L89); read to LF and strip
DEVICE_NAME = "RCT digital"   # P L19 DEFAULT_NAME, compared with the IN_NAME reply at P L113

# Read commands and the channel digit their reply ends with (M p.30; P L24-38).
READS = {
    "IN_NAME": None,   # device name, no channel digit
    "IN_PV_1": "1",    # external temperature sensor
    "IN_PV_2": "2",    # hotplate temperature
    "IN_PV_4": "4",    # stirring speed
    "IN_SP_1": "1",    # temperature set point
    "IN_SP_3": "3",    # safety circuit temperature
    "IN_SP_4": "4",    # speed set point
}
WRITES = ("START_1", "STOP_1", "START_4", "STOP_4", "RESET")   # M p.30-31; P L44-50, L60

# Set point limits the open driver checks before sending (P L40 and L42). The manual's range for
# OUT_SP_1 could not be read cleanly in the HTML copy; see notes "Unknown".
TEMP_MIN, TEMP_MAX = 20, 310
SPEED_MIN, SPEED_MAX = 0, 1500
SENSORS = {0: "IN_PV_2", 1: "IN_PV_1"}   # P L20 TEMP_SENSORS {0: INTERNAL, 1: EXTERNAL}, L170-173


class SetpointOutOfRange(DriverError):
    """A set point outside the range the driver will send. Nothing was sent."""


# ---------------------------------------------------------------- pure builders

def _build(name, value=None):
    if value is None:
        return name.encode("ascii") + TERM_OUT
    return ("%s %s" % (name, value)).encode("ascii") + TERM_OUT


def build_read(name):
    if name not in READS:
        raise DriverError("not a read command of this driver: %r" % (name,))
    return _build(name)


def build_write(name):
    if name not in WRITES:
        raise DriverError("not a write command of this driver: %r" % (name,))
    return _build(name)


def _whole(value, what, lo, hi):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise SetpointOutOfRange(text="%s must be a number, got %r" % (what, value))
    try:
        number = float(value)
    except OverflowError:
        raise SetpointOutOfRange(text="%s is too large: %r" % (what, value))
    if not math.isfinite(number):
        raise SetpointOutOfRange(text="%s must be a finite number, got %r" % (what, value))
    if number != round(number):
        raise SetpointOutOfRange(text="%s must be a whole number (the open driver sends integers), got %r"
                                 % (what, value))
    v = int(round(number))
    if v < lo or v > hi:
        raise SetpointOutOfRange(text="%s %d is outside %d to %d" % (what, v, lo, hi))
    return v


def build_set_temperature(celsius):
    """OUT_SP_1 <whole degrees C>. P L40: integer, 20 to 310."""
    return _build("OUT_SP_1", _whole(celsius, "temperature set point", TEMP_MIN, TEMP_MAX))


def build_set_speed(rpm):
    """OUT_SP_4 <whole rpm>. P L42: integer, 0 to 1500."""
    return _build("OUT_SP_4", _whole(rpm, "speed set point", SPEED_MIN, SPEED_MAX))


# ---------------------------------------------------------------- pure parsers

def _text(line):
    try:
        text = line.decode("ascii")
    except (UnicodeDecodeError, AttributeError):
        raise ProtocolError("reply is not ASCII: %r" % (line,))
    text = text.strip()
    if not text:
        raise ProtocolError("empty reply")
    return text


def parse_name(line):
    """IN_NAME reply: the device name as text."""
    return _text(line)


def parse_reading(line, channel):
    """'<number> <channel>' -> float. The channel digit must match the command's (N L62)."""
    text = _text(line)
    parts = text.split()
    if len(parts) != 2:
        raise ProtocolError("expected '<value> %s', got %r" % (channel, text))
    value, tail = parts
    if tail != channel:
        raise ProtocolError("reply channel %r does not match the command channel %r: %r"
                            % (tail, channel, text))
    try:
        number = float(value)
    except ValueError:
        raise ProtocolError("value does not parse: %r" % (text,))
    if not math.isfinite(number):
        raise ProtocolError("value is not a finite number: %r" % (text,))
    return number


# ---------------------------------------------------------------- backend

class Backend:
    """Talks to 1 RCT digital over a Transport (serial, or the twin on loopback)."""

    def __init__(self, transport, timeout=1.0):
        self.transport = transport
        self.timeout = timeout

    def _ask(self, name):
        self.transport.reset_input()
        self.transport.write(build_read(name))
        return self.transport.read_until(TERM_IN, self.timeout)

    def _read_value(self, name):
        return parse_reading(self._ask(name), READS[name])

    def _send(self, data):
        self.transport.reset_input()
        self.transport.write(data)

    # reads
    def get_name(self):
        """IN_NAME (M p.30; P L24)."""
        return parse_name(self._ask("IN_NAME"))

    def get_temperature(self, sensor=0):
        """sensor 0 = hotplate (IN_PV_2), 1 = external probe (IN_PV_1). P L163-175."""
        if isinstance(sensor, bool) or not isinstance(sensor, (int, float)) or sensor not in SENSORS:
            raise DriverError(text="sensor must be 0 (hotplate) or 1 (external probe), got %r" % (sensor,))
        return self._read_value(SENSORS[int(sensor)])

    def get_temperature_setpoint(self):
        """IN_SP_1 (M p.30; P L34)."""
        return self._read_value("IN_SP_1")

    def get_safety_temperature(self):
        """IN_SP_3, the safety circuit temperature (M p.30; P L36)."""
        return self._read_value("IN_SP_3")

    def get_speed(self):
        """IN_PV_4, actual stirring speed in rpm (M p.30; P L30)."""
        return self._read_value("IN_PV_4")

    def get_speed_setpoint(self):
        """IN_SP_4 (M p.30; P L38)."""
        return self._read_value("IN_SP_4")

    # writes (no reply)
    def set_temperature(self, temperature):
        """OUT_SP_1 n (M p.30; P L40, L188-198). No reply; read back with get_temperature_setpoint."""
        self._send(build_set_temperature(temperature))

    def set_speed(self, speed):
        """OUT_SP_4 n (M p.30; P L42, L212-216). No reply; read back with get_speed_setpoint."""
        self._send(build_set_speed(speed))

    def start_temperature_regulation(self):
        """START_1, heater on (M p.31; P L44, L135-140)."""
        self._send(build_write("START_1"))

    def stop_temperature_regulation(self):
        """STOP_1, heater off (M p.31; P L46, L142-147)."""
        self._send(build_write("STOP_1"))

    def start_stirring(self):
        """START_4, motor on (M p.31; P L48, L149-154)."""
        self._send(build_write("START_4"))

    def stop_stirring(self):
        """STOP_4, motor off (M p.31; P L50, L156-161)."""
        self._send(build_write("STOP_4"))

    def reset(self):
        """RESET (M p.31: back to normal operating mode; P L60, sent at P L101)."""
        self._send(build_write("RESET"))
