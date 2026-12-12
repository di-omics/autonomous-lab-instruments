"""BMG LABTECH CLARIOstar and CLARIOstar Plus plate readers: a thin method-level backend.

SYNTHETIC. Hardware validation: pending.

An open driver for these readers already exists in PyLabRobot (MIT licence), read as text at
commit 757081535b9897dc0de94cd946c90e6ee9ab6d18, folder pylabrobot/bmg_labtech/clariostar/driver/.
This file does not re-implement its binary protocol. The Backend passes each call, with the same
name path and the same arguments, to a link object with .call(name, **args): the twin
(twins/bmg_clariostar.py) through core.MethodLoopback here; on a reader, an adapter around the open
driver (not written; see notes/bmg_clariostar.md).

Every method name below is the open driver's attribute path with "." replaced by "_":

  Backend method                  open driver call                       where (file, line)
  setup()                         CLARIOstarDriver.setup()               driver/master.py 922
  stop(accept_plate_left_in_device=False)
                                  CLARIOstarDriver.stop(...)             driver/master.py 1015
  request_status()                CLARIOstarDriver.request_status()      driver/master.py 512
  request_is_ready()              CLARIOstarDriver.request_is_ready()    driver/master.py 516
  drawer_open()                   driver.drawer.open()                   driver/features/drawer.py 103
  drawer_close()                  driver.drawer.close()                  driver/features/drawer.py 128
  drawer_sense_drawer_open()      driver.drawer.sense_drawer_open()      driver/features/drawer.py 49
  drawer_sense_plate_present()    driver.drawer.sense_plate_present()    driver/features/drawer.py 56
  absorbance_measure(wavelengths, wells=None, report="optical_density", timeout=None)
                                  driver.absorbance.measure(...)         driver/features/absorbance.py 358
  absorbance_measure_spectrum(start_wavelength, end_wavelength, step_size, wells=None,
                              report="optical_density", timeout=None)
                                  driver.absorbance.measure_spectrum(...) driver/features/absorbance.py 544

Arguments of the open driver that are not passed here: measurement_settings, shake_settings,
simulated_data and results_directory (the twin does not model them). Wells are given as
identifiers ("A1") instead of Well objects.

Result timestamps: the open driver stamps start_timestamp with the host clock just before it
sends the run, and end_timestamp when the data arrives (absorbance.py 413-414 and 621-626;
measurement.py 797 and 818). They are never taken from the reader.

The functions under "Wire facts" are used only by the evidence tests: they tie each call to the
logical payload and the recorded frames the open driver's tests hold. The Backend never sends
bytes.
"""

from core import CommandRejected, DeviceError, DriverError, ProtocolError

SOURCE_COMMIT = "757081535b9897dc0de94cd946c90e6ee9ab6d18"

# Backend method -> (open driver attribute path, file, line). See the table above.
MAPPING = {
    "setup": ("setup", "driver/master.py", 922),
    "stop": ("stop", "driver/master.py", 1015),
    "request_status": ("request_status", "driver/master.py", 512),
    "request_is_ready": ("request_is_ready", "driver/master.py", 516),
    "drawer_open": ("drawer.open", "driver/features/drawer.py", 103),
    "drawer_close": ("drawer.close", "driver/features/drawer.py", 128),
    "drawer_sense_drawer_open": ("drawer.sense_drawer_open", "driver/features/drawer.py", 49),
    "drawer_sense_plate_present": ("drawer.sense_plate_present", "driver/features/drawer.py", 56),
    "absorbance_measure": ("absorbance.measure", "driver/features/absorbance.py", 358),
    "absorbance_measure_spectrum": ("absorbance.measure_spectrum", "driver/features/absorbance.py", 544),
}

# Argument limits the open driver checks before it sends anything
# (driver/features/absorbance.py lines 99-101, 286-315 and 457-495).
WAVELENGTH_RANGE = (220, 1000)
MAXIMUM_WAVELENGTHS = 8
REPORTS = ("optical_density", "raw")
ROWS = "ABCDEFGH"
STATUS_FIELDS = ("busy", "plate_detected", "drawer_open", "motors_enabled",
                 "temperature_bottom", "temperature_top")


class ArgumentError(DriverError):
    """An argument the open driver refuses with ValueError before anything is sent (and the type of
    stop's flag, which only this Backend checks)."""


class NotModelled(DriverError):
    """A call or argument the twin does not model."""


class ReaderStateError(DriverError):
    """A state the open driver refuses with RuntimeError (no plate, drawer open, plate left in)."""


class ReadTimeout(DriverError):
    """The run takes longer than its timeout (TimeoutError in the open driver)."""


# ---- command generation at method level ----

def well_ids_96():
    return ["%s%d" % (r, c) for r in ROWS for c in range(1, 13)]


def _check_wells(wells):
    if wells is None:
        return None
    if not isinstance(wells, (list, tuple)) or not wells:
        raise ArgumentError("wells must be a non-empty list of well identifiers or None")
    known = set(well_ids_96())
    if any(not isinstance(w, str) for w in wells):
        raise ArgumentError("each well identifier must be a string")
    bad = [w for w in wells if w not in known]
    if bad:
        raise ArgumentError("unknown wells for a 96-well plate: %s" % ", ".join(map(str, bad[:5])))
    return list(wells)


def _whole_nm(value):
    return isinstance(value, int) and not isinstance(value, bool)


def build_measure(wavelengths, wells=None, report="optical_density", timeout=None):
    """The checked arguments of absorbance.measure, or ArgumentError listing every violation,
    as the open driver's _check_arguments does (absorbance.py 286-315)."""
    errors = []
    if not isinstance(wavelengths, (list, tuple)):
        errors.append("wavelengths must be a list")
        wavelengths = []
    if not 1 <= len(wavelengths) <= MAXIMUM_WAVELENGTHS:
        errors.append("1 to %d wavelengths, got %d" % (MAXIMUM_WAVELENGTHS, len(wavelengths)))
    lo, hi = WAVELENGTH_RANGE
    for w in wavelengths:
        if not _whole_nm(w) or not lo <= w <= hi:
            errors.append("wavelengths must be whole %d to %d nm, got %r" % (lo, hi, w))
    if report not in REPORTS:
        errors.append("report must be one of %s, got %r" % (list(REPORTS), report))
    if timeout is not None and (not isinstance(timeout, (int, float)) or not timeout > 0):
        errors.append("timeout must be positive, got %r" % (timeout,))
    if errors:
        raise ArgumentError("; ".join(errors), "ValueError")
    return {"wavelengths": list(wavelengths), "wells": _check_wells(wells), "report": report,
            "timeout": timeout}


def build_measure_spectrum(start_wavelength, end_wavelength, step_size, wells=None,
                           report="optical_density", timeout=None):
    """The checked arguments of absorbance.measure_spectrum (absorbance.py 457-495)."""
    errors = []
    lo, hi = WAVELENGTH_RANGE
    ends_valid = True
    for name, value in (("start_wavelength", start_wavelength), ("end_wavelength", end_wavelength)):
        if not _whole_nm(value) or not lo <= value <= hi:
            errors.append("%s must be a whole %d to %d nm, got %r" % (name, lo, hi, value))
            ends_valid = False
    if not _whole_nm(step_size) or step_size < 1:
        errors.append("step_size must be a whole nm of at least 1, got %r" % (step_size,))
    elif ends_valid and end_wavelength <= start_wavelength:
        errors.append("end_wavelength must be above start_wavelength, got %r" % (end_wavelength,))
    elif ends_valid and (end_wavelength - start_wavelength) % step_size:
        errors.append("step_size must divide %d to %d nm, got %d" % (start_wavelength, end_wavelength, step_size))
    if report not in REPORTS:
        errors.append("report must be one of %s, got %r" % (list(REPORTS), report))
    if timeout is not None and (not isinstance(timeout, (int, float)) or not timeout > 0):
        errors.append("timeout must be positive, got %r" % (timeout,))
    if errors:
        raise ArgumentError("; ".join(errors), "ValueError")
    return {"start_wavelength": start_wavelength, "end_wavelength": end_wavelength,
            "step_size": step_size, "wells": _check_wells(wells), "report": report, "timeout": timeout}


# ---- reply parsing at method level ----

def parse_status(value):
    """A status (a dict, or an object with the CLARIOstarStatus fields, master.py 63-75) as a dict."""
    out = {}
    for name in STATUS_FIELDS:
        if isinstance(value, dict):
            if name not in value:
                raise ProtocolError("status reply has no field %r" % name)
            v = value[name]
        else:
            if not hasattr(value, name):
                raise ProtocolError("status reply has no field %r" % name)
            v = getattr(value, name)
        if name.startswith("temperature"):
            if v is not None and not isinstance(v, (int, float)):
                raise ProtocolError("status %s is not a number: %r" % (name, v))
        elif not isinstance(v, bool):
            raise ProtocolError("status %s is not a bool: %r" % (name, v))
        out[name] = v
    return out


def parse_bool(value, what):
    if not isinstance(value, bool):
        raise ProtocolError("%s reply is not a bool: %r" % (what, value))
    return value


def parse_absorbance_results(value, wavelengths):
    """A list of 1 result per wavelength, each {wavelength, data, temperature, start_timestamp,
    end_timestamp}, in the order asked (absorbance.py 384-386)."""
    if not isinstance(value, list) or len(value) != len(wavelengths):
        raise ProtocolError("expected 1 result per wavelength, got %r" % (type(value).__name__,))
    for result, w in zip(value, wavelengths):
        if not isinstance(result, dict) or result.get("wavelength") != w:
            raise ProtocolError("result is not the %d nm result" % w)
        for key in ("data", "start_timestamp", "end_timestamp"):
            if key not in result:
                raise ProtocolError("result has no %s" % key)
        if not isinstance(result["data"], dict):
            raise ProtocolError("result data is not keyed by well")
    return value


# ---- Wire facts, for the evidence checks only ----
# Payload = family byte, command byte (absent for some families), parameters (master.py 112-159).
# FTDI frame = STX 0x02 | size (2 BE, whole frame) | header 0x0C | payload | 24-bit sum (3 BE) | CR
# (pylabrobot/bmg_labtech/protocol/framing.py 1-8; driver/framing.py 11-12).

PAYLOADS = {
    "request_status": bytes([0x80]),                         # master.py 125, 512-514
    "initialize": bytes([0x01, 0x00, 0x00, 0x10, 0x03]),     # master.py 529-533
    "drawer_open": bytes([0x03, 0x01, 0, 0, 0, 0]),          # drawer.py 60-66
    "drawer_close": bytes([0x03, 0x00, 0, 0, 0, 0]),         # drawer.py 68-74
    "stop_run": bytes([0x0B, 0x00]),                         # master.py 975
}

# Quit codes the open driver describes (driver/errors.py 33-50, all 17 of them).
QUIT_CODES = {
    1: "the reader received a frame with a wrong checksum",
    2: "the reader received a frame with a wrong end byte",
    3: "the reader received a frame with a wrong length",
    29: "the scan's last well lies left of its first",
    30: "the scan's last well lies behind its first",
    55: "the focal height is invalid",
    65: "the kinetic cycle time is too short",
    102: "no new measurement data is available yet",
    110: "the target temperature is out of range",
    201: "the reader is not initialized",
    202: "the reader is busy",
    213: "no measurement results are available",
    214: "no test run is active",
    242: "the wellplate sensor failed or could not be read",
    243: "no wellplate is inserted, or the focal height is too low for the one detected",
    250: "the motor controller reported a collision",
}

# Quit codes typed CommandRejected ("not now"): busy (202), and not initialized (201), which setup
# clears. This split is this slice's typing choice; the open driver raises CommandRefusedError for
# every quit code.
NOT_NOW_CODES = (201, 202)


def build_payload(name):
    if name not in PAYLOADS:
        raise NotModelled("no payload documented here for %r" % name)
    return PAYLOADS[name]


def ftdi_frame(payload):
    size = len(payload) + 8
    head = bytes([0x02]) + size.to_bytes(2, "big") + bytes([0x0C]) + bytes(payload)
    return head + (sum(head) & 0xFFFFFF).to_bytes(3, "big") + b"\x0d"


def ftdi_payload(frame):
    """The payload of an FTDI frame; ProtocolError if delimiters, size or checksum are wrong."""
    frame = bytes(frame)
    if len(frame) < 8 or frame[0] != 0x02 or frame[-1] != 0x0D or frame[3] != 0x0C:
        raise ProtocolError("not a CLARIOstar FTDI frame: %s" % frame[:8].hex())
    if int.from_bytes(frame[1:3], "big") != len(frame):
        raise ProtocolError("size field %d, frame %d bytes" % (int.from_bytes(frame[1:3], "big"), len(frame)))
    if (sum(frame[:-4]) & 0xFFFFFF) != int.from_bytes(frame[-4:-1], "big"):
        raise ProtocolError("checksum mismatch")
    return frame[4:-4]


def decode_status_payload(payload):
    """Status flags and temperatures of a STATUS reply payload (master.py 165-170, 409-424)."""
    def flag(index, mask):
        return index < len(payload) and bool(payload[index] & mask)

    temps = []
    for off in (11, 13):
        raw = int.from_bytes(payload[off:off + 2], "big") if len(payload) >= off + 2 else 0
        temps.append(raw / 10 if raw else None)
    return {"busy": flag(1, 0x20), "plate_detected": flag(3, 0x02), "drawer_open": flag(3, 0x01),
            "motors_enabled": flag(3, 0x20), "temperature_bottom": temps[0], "temperature_top": temps[1]}


def decode_quit_codes(payload):
    """Bytes 6-10 of a type 0x01 reply with the refused bit 0x10 in byte 1, else None (errors.py 8-23)."""
    if len(payload) < 11 or payload[0] != 0x01 or not payload[1] & 0x10:
        return None
    return tuple(payload[6:11])


def error_for_quit_codes(codes):
    """The typed error for a refused command, with the open driver's text format
    (errors.py 53-58): CommandRejected for NOT_NOW_CODES, else DeviceError."""
    text = "quit code %d (%s), quit codes %s" % (
        codes[0], QUIT_CODES.get(codes[0], "no description known"), "/".join(str(q) for q in codes))
    if codes[0] in NOT_NOW_CODES:
        return CommandRejected(codes[0], text)
    return DeviceError(codes[0], text)


def check_reply(payload):
    """Raise the typed error if the reply payload says the command was refused."""
    codes = decode_quit_codes(payload)
    if codes is not None:
        raise error_for_quit_codes(codes)
    return payload


# ---- the backend ----

class Backend:
    """Passes each call to link.call(name, **args) and parses the reply. See the module docstring."""

    def __init__(self, link):
        self.link = link

    def setup(self):
        self.link.call("setup")

    def stop(self, accept_plate_left_in_device=False):
        # checked here only: the open driver does not check this argument's type
        if not isinstance(accept_plate_left_in_device, bool):
            raise ArgumentError("accept_plate_left_in_device must be a bool")
        self.link.call("stop", accept_plate_left_in_device=accept_plate_left_in_device)

    def request_status(self):
        return parse_status(self.link.call("request_status"))

    def request_is_ready(self):
        return parse_bool(self.link.call("request_is_ready"), "request_is_ready")

    def drawer_open(self):
        self.link.call("drawer_open")

    def drawer_close(self):
        self.link.call("drawer_close")

    def drawer_sense_drawer_open(self):
        return parse_bool(self.link.call("drawer_sense_drawer_open"), "sense_drawer_open")

    def drawer_sense_plate_present(self):
        return parse_bool(self.link.call("drawer_sense_plate_present"), "sense_plate_present")

    def absorbance_measure(self, wavelengths, wells=None, report="optical_density", timeout=None):
        args = build_measure(wavelengths, wells, report, timeout)
        return parse_absorbance_results(self.link.call("absorbance_measure", **args), args["wavelengths"])

    def absorbance_measure_spectrum(self, start_wavelength, end_wavelength, step_size, wells=None,
                                    report="optical_density", timeout=None):
        args = build_measure_spectrum(start_wavelength, end_wavelength, step_size, wells, report, timeout)
        value = self.link.call("absorbance_measure_spectrum", **args)
        if not isinstance(value, dict) or "data" not in value or "end_timestamp" not in value:
            raise ProtocolError("not a spectrum result")
        return value
