"""Mettler Toledo MT-SICS backend (balances and weigh modules). SYNTHETIC. Hardware validation: pending.

This is a backend for the twin of an instrument class that ALREADY HAS an open driver:
PyLabRobot MTSICSDriver (pylabrobot/mettler_toledo/scales/driver.py, MIT licence, commit
757081535b9897dc0de94cd946c90e6ee9ab6d18). It does not fill a driver gap. It exists so that the
twin, the task and the tests in this folder have a Backend with the same call names, written here
in plain Python 3.9 without that project's serial and async layers. The code is our own; only the
method names and arguments are mirrored.

Source of every method name (lines of driver.py at the commit above):
  reset                          line 346   (@)
  cancel_all                     line 360   (C)
  request_serial_number          line 381   (I4)
  request_device_type            line 387   (I2)
  request_capacity               line 399   (I2)
  request_firmware_version       line 412   (I3)
  request_model_designation      line 450   (I11)
  request_supported_commands     line 153   (I0; private _request_supported_commands there)
  zero_immediately               line 552   (ZI)
  zero_stable                    line 556   (Z)
  zero                           line 565   ("stable" or 0 only here; ZC not implemented)
  tare_stable                    line 585   (T)
  tare_immediately               line 589   (TI)
  tare                           line 598   ("stable" or 0 only here; TC not implemented)
  request_tare_weight            line 616   (TA)
  clear_tare                     line 623   (TAC)
  read_stable_weight             line 629   (S)
  read_dynamic_weight            line 645   (SC)
  read_weight_value_immediately  line 658   (SI)
  read_weight                    line 665

Return values differ from the open driver where the readout needs it: read_weight_value_immediately,
read_dynamic_weight, zero_immediately and tare_immediately return the stability flag beside the
value, because the reply carries it (S or D) and the task depends on it.

Command and reply formats: MT-SICS Interface Command Set for Automated Precision Weigh Modules,
Reference Manual 11781363 N (printed pages are cited in evidence/mettler_mtsics.json).
ZC and TC are not implemented: their manual pages (273 and 255) were not read when this slice was
built (a later review read them; they are still not implemented).

Review additions (manual pages read by the reviewer):
  - weight statuses M and N (printed page 8, 2.1.2.1: stable or unstable value below the minimal
    weight) parse as stable and dynamic values instead of raising ProtocolError;
  - a weight error field ("Error <n><b|t>", printed pages 11 and 12, 2.1.3.3) raises
    WeightResponseError whatever the reply ID, not only after "S";
  - "C E <Error>" (printed page 23: error while canceling) raises CancelFailed, a DeviceError.
"""

import shlex
from dataclasses import dataclass

from core import CommandRejected, DeviceError, DriverError, ProtocolError

TERM = b"\r\n"
DEFAULT_TIMEOUT = 60.0  # s; the open driver's send_command default (driver.py line 266)


# ---------------------------------------------------------------- typed errors

class SyntaxErrorReply(DeviceError):
    """ES: the device did not recognize the command or does not allow it (manual 2.1.3.2)."""


class TransmissionError(DeviceError):
    """ET: a faulty command, e.g. parity error or interface break (manual 2.1.3.2)."""


class LogicalError(DeviceError):
    """EL: the device can not execute the received command (manual 2.1.3.2)."""


class NotExecutable(CommandRejected):
    """Status I: understood but not executable now (busy, or no stability before the timeout)."""


class ParameterError(DeviceError):
    """Status L: understood but not executable (incorrect parameter)."""


class Overload(DeviceError):
    """Status + on a weight command: overload range."""


class Underload(DeviceError):
    """Status - on a weight command: underload range (e.g. pan not in place)."""


class ZeroRangeExceeded(DeviceError):
    """Status + or - on Z or ZI: upper or lower limit of the zero setting range exceeded."""


class TareRangeExceeded(DeviceError):
    """Status + or - on T or TI: upper or lower limit of the taring range exceeded."""


class WeightResponseError(DeviceError):
    """S S Error <number><trigger>: the device replaced the weight value with an error (manual 2.1.3.3)."""


class CancelFailed(DeviceError):
    """C E <Error>: error while canceling (manual printed page 23)."""


WEIGHT_ERROR_TEXT = {
    "1": "boot error",
    "2": "brand error",
    "3": "checksum error",
    "9": "option fail",
    "10": "EEPROM error",
    "11": "device mismatch",
    "12": "hot plug out",
    "14": "weight module / electronic mismatch",
    "15": "adjustment needed",
}
TRIGGER_TEXT = {"b": "from electronics (weigh module)", "t": "from terminal"}


# ---------------------------------------------------------------- data

@dataclass
class Reply:
    """1 reply line: <ID> [<Status> [<data> ...]] CR LF."""

    command: str
    status: str
    data: list


@dataclass
class WeightReading:
    grams: float
    stable: bool


# ---------------------------------------------------------------- build

def build_command(name, *params):
    """<CMD>[ <param> ...] CR LF, ASCII."""
    text = " ".join([name] + [str(p) for p in params])
    try:
        return text.encode("ascii") + TERM
    except UnicodeEncodeError:
        raise DriverError("MT-SICS commands are ASCII: %r" % text)


def build_reset():
    return build_command("@")


def build_cancel_all():
    return build_command("C")


def build_request_serial_number():
    return build_command("I4")


def build_request_device_data():
    return build_command("I2")


def build_request_firmware_version():
    return build_command("I3")


def build_request_model_designation():
    return build_command("I11")


def build_request_supported_commands():
    return build_command("I0")


def build_zero_stable():
    return build_command("Z")


def build_zero_immediately():
    return build_command("ZI")


def build_tare_stable():
    return build_command("T")


def build_tare_immediately():
    return build_command("TI")


def build_request_tare_weight():
    return build_command("TA")


def build_clear_tare():
    return build_command("TAC")


def build_read_stable_weight():
    return build_command("S")


def build_read_weight_value_immediately():
    return build_command("SI")


def build_read_dynamic_weight(timeout_s):
    """SC <Time>, Time in ms, 0 to 65535 (manual page 224). The open driver sends int(s * 1000)."""
    ms = _milliseconds(timeout_s)
    return build_command("SC", ms)


def _milliseconds(timeout_s):
    if isinstance(timeout_s, bool) or not isinstance(timeout_s, (int, float)):
        raise DriverError("timeout must be a number of seconds, got %r" % (timeout_s,))
    if timeout_s != timeout_s or timeout_s < 0:
        raise DriverError("timeout must be 0 or more seconds, got %r" % (timeout_s,))
    ms = int(timeout_s * 1000)
    if ms > 65535:
        raise DriverError("SC accepts 0 to 65535 ms; %d ms is out of range" % ms)
    return ms


# ---------------------------------------------------------------- parse

def parse_line(line):
    """Split 1 reply line into Reply(command, status, data). Quoted strings stay whole."""
    if isinstance(line, (bytes, bytearray)):
        try:
            text = bytes(line).decode("ascii")
        except UnicodeDecodeError:
            raise ProtocolError("reply is not ASCII: %r" % (bytes(line),))
    else:
        text = str(line)
    text = text.strip("\r\n")
    try:
        fields = shlex.split(text, posix=True)
    except ValueError:
        raise ProtocolError("reply does not split into fields: %r" % text)
    if not fields:
        raise ProtocolError("empty reply")
    if len(fields) == 1:
        return Reply(fields[0], "", [])
    return Reply(fields[0], fields[1], fields[2:])


def check_errors(reply, sent=""):
    """Raise the typed error a reply carries, or return the reply. sent is the command name."""
    if reply.command == "ES" and not reply.status:
        raise SyntaxErrorReply("ES", "syntax error: command %r not recognized or not allowed" % sent)
    if reply.command == "ET" and not reply.status:
        raise TransmissionError("ET", "transmission error on command %r" % sent)
    if reply.command == "EL" and not reply.status:
        raise LogicalError("EL", "logical error: command %r can not be executed" % sent)
    status = reply.status
    if status == "I":
        raise NotExecutable("I", "%s: understood but not executable at present "
                                 "(busy, or no stability before the timeout)" % (sent or reply.command))
    if status == "L":
        raise ParameterError("L", "%s: understood but not executable (incorrect parameter)" % (sent or reply.command))
    if status in ("+", "-"):
        upper = status == "+"
        if sent in ("Z", "ZI"):
            raise ZeroRangeExceeded(status, "%s: %s limit of the zero setting range exceeded"
                                    % (sent, "upper" if upper else "lower"))
        if sent in ("T", "TI"):
            raise TareRangeExceeded(status, "%s: %s limit of the taring range exceeded"
                                    % (sent, "upper" if upper else "lower"))
        if upper:
            raise Overload("+", "%s: balance in overload range" % (sent or reply.command))
        raise Underload("-", "%s: balance in underload range" % (sent or reply.command))
    if reply.command == "C" and status == "E":
        raise CancelFailed("E", "C: error while canceling (code %s)" % (" ".join(reply.data) or "?"))
    # The manual (2.1.3.3) says the error field always starts with S S; the ID is not checked here
    # so that an error in a reply to T or TI is still typed rather than a ProtocolError.
    if status == "S" and len(reply.data) >= 2 and reply.data[0] == "Error":
        code = reply.data[1]
        number, trigger = code[:-1], code[-1:]
        text = "%s %s" % (WEIGHT_ERROR_TEXT.get(number, "unknown weight error"), TRIGGER_TEXT.get(trigger, ""))
        raise WeightResponseError(code, text.strip())
    return reply


def _expect(reply, ids):
    if reply.command not in ids:
        raise ProtocolError("expected a reply to %s, got %r" % ("/".join(ids), reply))
    return reply


def _float(text, what):
    try:
        return float(text)
    except (TypeError, ValueError):
        raise ProtocolError("%s does not parse as a number: %r" % (what, text))


def parse_weight(line, ids=("S",)):
    """S S|D|M|N <WeightValue> <Unit> -> WeightReading. Unit must be g (the open driver also checks).
    M and N (manual printed page 8) are stable and unstable values below the minimal weight; they
    parse as stable (M) and dynamic (N). The below-minimal-weight flag itself is not returned."""
    reply = check_errors(parse_line(line), ids[0])
    _expect(reply, ids)
    if reply.status not in ("S", "D", "M", "N") or len(reply.data) < 2:
        raise ProtocolError("not a weight reply: %r" % (reply,))
    if reply.data[1] != "g":
        raise ProtocolError("expected unit g, got %r" % reply.data[1])
    return WeightReading(_float(reply.data[0], "weight"), reply.status in ("S", "M"))


def parse_tare_weight(line):
    """TA A <TareWeightValue> <Unit> -> grams (manual page 253)."""
    reply = check_errors(parse_line(line), "TA")
    _expect(reply, ("TA",))
    if reply.status != "A" or len(reply.data) < 2:
        raise ProtocolError("expected TA A <value> <unit>, got %r" % (reply,))
    if reply.data[1] != "g":
        raise ProtocolError("expected unit g, got %r" % reply.data[1])
    return _float(reply.data[0], "tare")


def parse_status_only(line, ids, ok=("A",)):
    """A reply with no value, e.g. Z A or TAC A. Returns the status."""
    reply = check_errors(parse_line(line), ids[0])
    _expect(reply, ids)
    if reply.status not in ok:
        raise ProtocolError("unexpected status in %r" % (reply,))
    return reply.status


def parse_string_reply(line, ids):
    """<ID> A "<text>" -> text (I3, I4, I11, and the I4 reply to @)."""
    reply = check_errors(parse_line(line), ids[0])
    _expect(reply, ids)
    if reply.status != "A" or not reply.data:
        raise ProtocolError("expected <ID> A \"<text>\", got %r" % (reply,))
    return reply.data[0]


def parse_device_data(line):
    """I2 A "<Type> <Capacity> <Unit>" -> (type, capacity_g). The type may contain spaces."""
    text = parse_string_reply(line, ("I2",))
    parts = text.split()
    if len(parts) < 3:
        raise ProtocolError("I2 text has fewer than 3 fields: %r" % text)
    if parts[-1] != "g":
        raise ProtocolError("I2 capacity unit is not g: %r" % text)
    return " ".join(parts[:-2]), _float(parts[-2], "capacity")


def parse_supported_commands(lines):
    """I0 B <Level> "<Command>" ... I0 A <Level> "<Command>" -> [(level, command), ...]."""
    out = []
    for line in lines:
        reply = check_errors(parse_line(line), "I0")
        _expect(reply, ("I0",))
        if reply.status not in ("A", "B") or len(reply.data) < 2:
            raise ProtocolError("not an I0 line: %r" % (reply,))
        out.append((int(_float(reply.data[0], "level")), reply.data[1]))
    return out


# ---------------------------------------------------------------- backend

class Backend:
    """MT-SICS over any core Transport (a serial adapter on hardware, the twin in loopback)."""

    def __init__(self, transport, timeout=DEFAULT_TIMEOUT):
        self.transport = transport
        self.timeout = float(timeout)

    # -- command layer

    def _lines(self, command):
        """Send 1 command, read every reply line until a status other than B."""
        self.transport.reset_input()
        self.transport.write(command)
        lines = []
        while True:
            line = self.transport.read_until(TERM, self.timeout)
            lines.append(line)
            try:
                reply = parse_line(line)
            except ProtocolError:
                return lines
            if reply.status != "B":
                return lines

    def _ask(self, command):
        return self._lines(command)[-1]

    # -- reset and cancel

    def reset(self):
        """@: back to the switch-on state without a zero setting; tare memory is kept. Returns the serial."""
        return parse_string_reply(self._ask(build_reset()), ("I4",))

    def cancel_all(self):
        """C: cancel running commands; the reply is C B then C A. Refused with ES on a WXS205SDU bridge."""
        lines = self._lines(build_cancel_all())
        for line in lines:
            check_errors(parse_line(line), "C")
        parse_status_only(lines[-1], ("C",))
        return None

    # -- identity

    def request_serial_number(self):
        return parse_string_reply(self._ask(build_request_serial_number()), ("I4",))

    def request_device_type(self):
        return parse_device_data(self._ask(build_request_device_data()))[0]

    def request_capacity(self):
        return parse_device_data(self._ask(build_request_device_data()))[1]

    def request_firmware_version(self):
        return parse_string_reply(self._ask(build_request_firmware_version()), ("I3",))

    def request_model_designation(self):
        return parse_string_reply(self._ask(build_request_model_designation()), ("I11",))

    def request_supported_commands(self):
        """I0: the command list the device reports, as ["@", "I0", ...]."""
        return [cmd for _level, cmd in parse_supported_commands(self._lines(build_request_supported_commands()))]

    # -- zero

    def zero_stable(self):
        """Z: zero at the next stable value; clears the tare memory. Z I if no stability before the timeout."""
        parse_status_only(self._ask(build_zero_stable()), ("Z",))
        return None

    def zero_immediately(self):
        """ZI: zero now; returns {"stable": bool} from ZI S or ZI D."""
        status = parse_status_only(self._ask(build_zero_immediately()), ("ZI",), ok=("S", "D"))
        return {"stable": status == "S"}

    def zero(self, timeout="stable"):
        if timeout == "stable":
            return self.zero_stable()
        if timeout == 0 and not isinstance(timeout, bool):
            return self.zero_immediately()
        raise DriverError("zero(timeout) takes \"stable\" or 0 here; ZC (timed zero) is not implemented")

    # -- tare

    def tare_stable(self):
        """T: store the next stable value as tare; returns the tare in g."""
        reading = parse_weight(self._ask(build_tare_stable()), ("T",))
        return reading.grams

    def tare_immediately(self):
        """TI: store the current value as tare; returns WeightReading (stable or dynamic tare)."""
        return parse_weight(self._ask(build_tare_immediately()), ("TI",))

    def tare(self, timeout="stable"):
        if timeout == "stable":
            return self.tare_stable()
        if timeout == 0 and not isinstance(timeout, bool):
            return self.tare_immediately()
        raise DriverError("tare(timeout) takes \"stable\" or 0 here; TC (timed tare) is not implemented")

    def request_tare_weight(self):
        """TA: the tare value in memory, in g."""
        return parse_tare_weight(self._ask(build_request_tare_weight()))

    def clear_tare(self):
        """TAC: tare memory to 0."""
        parse_status_only(self._ask(build_clear_tare()), ("TAC",))
        return None

    # -- weight

    def read_stable_weight(self):
        """S: the next stable net weight in g. S I if no stability before the device timeout."""
        reading = parse_weight(self._ask(build_read_stable_weight()), ("S",))
        if not reading.stable:
            raise ProtocolError("S returned a dynamic value; S only sends stable values")
        return reading.grams

    def read_weight_value_immediately(self):
        """SI: the current net weight with its stability flag (S S or S D)."""
        return parse_weight(self._ask(build_read_weight_value_immediately()), ("S",))

    def read_dynamic_weight(self, timeout):
        """SC <ms>: a stable value within the timeout, else the dynamic value. Refused on a WXS205SDU."""
        return parse_weight(self._ask(build_read_dynamic_weight(timeout)), ("S",))

    def read_weight(self, timeout="stable"):
        if timeout == "stable":
            return self.read_stable_weight()
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)):
            raise DriverError("timeout must be \"stable\" or a number of seconds")
        if timeout < 0:
            raise DriverError("timeout must be 0 or more")
        if timeout == 0:
            return self.read_weight_value_immediately()
        return self.read_dynamic_weight(timeout)
