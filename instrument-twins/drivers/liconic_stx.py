"""LiCONiC STX automated incubator and plate store: a backend over the controller's ASCII line.

Status: SYNTHETIC. Hardware validation: pending. This code was written from a read of an open
driver; it has not been run on an instrument. A mock reply alone does not show that it works.

Source of every method name and wire string (read as text, MIT licence, not imported):
  PyLabRobot, pylabrobot/legacy/storage/liconic/liconic_backend.py, class
  ExperimentalLiconicBackend, commit 757081535b9897dc0de94cd946c90e6ee9ab6d18
  https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/legacy/storage/liconic/liconic_backend.py
  setup                         lines 96-139   CR -> CC, ST 1801 -> OK, poll RD 1915
  initialize                    lines 176-179  ST 1900, ST 1801, wait ready
  open_door / close_door        lines 181-187  ST 1901 / ST 1902, wait ready
  fetch_plate_to_loading_tray   lines 189-209  WR DM0 m, WR DM23 steps, WR DM25 positions, WR DM5 n,
                                               [barcode], ST 1905, wait ready, ST 1903
  take_in_plate                 lines 211-228  the same registers, ST 1904, wait ready, [barcode], ST 1903
  read_barcode_inline           lines 270-284  ST 1910, wait ready, scanner, RS 1910 -> OK, wait ready
  scan_barcode                  lines 563-580  registers, ST 1910, wait ready, scanner (no RS 1910)
  _send_command                 lines 286-304  command + CR; a reply starting with E is an error
  _wait_ready                   lines 319-339  poll RD 1915; on timeout RD 1814, then RD DM200
  check_shovel_sensor           lines 524-537  ST 1911, then RD 1812 -> 1 or 0
  check_transfer_sensor         lines 539-549  RD 1813 -> 1 or 0
Error codes: constants.py lines 66-178 (E0-E5 controller errors, 5-digit handling codes).
Motor steps per site height: liconic_backend.py lines 28-41.

Differences from the open driver, on purpose:
  - A cassette and level are plain integers here (the open driver derives them from a rack object).
  - A reply is read up to CR LF (the open driver reads up to 128 bytes; its setup docstring, lines
    100-102, says replies end in CR LF).
  - The serial break of setup (line 109) is not sent: the Transport contract has no break.
  - An unknown "E" reply raises a DeviceError with that code (the open driver raises RuntimeError).
  - The barcode itself comes from a separate scanner object, as in the open driver; the scanner's
    own wire format is not in the source and is not modelled. BarcodeNoRead (an empty read) is
    this backend's own error: the open driver at the pinned commit has no no-read handling.
  - setup reads 1 reply to CR; the open driver reads lines for up to 1 s until one is CC.
Same as the open driver: the ready and error-flag polls treat any reply other than "1" (and not
an E code) as "no"; only the sensor reads (RD 1812, RD 1813) insist on 1 or 0. A missing barcode
scanner is reported before any command is sent.
"""

import time

from core import DeviceError, DriverError, ProtocolError, TransportTimeout

CMD_TERM = b"\r"
REPLY_TERM = b"\r\n"

READ_TIMEOUT = 1.0        # s, serial timeout=1 (liconic_backend.py line 88)
POLL_INTERVAL = 0.1       # s, sleep between ready polls (line 316 and line 330)
READY_TIMEOUT = 60.0      # s, _wait_ready default (line 319)
SETUP_READY_TIMEOUT = 15.0  # s, start_timeout (line 53)
SETUP_POLL_INTERVAL = 0.2   # s, poll_interval (line 54)

# Relay and register names, from the open driver.
R_INIT = 1900          # ST 1900, line 177
R_ACTIVATE = 1801      # ST 1801, lines 124 and 178
R_DOOR_OPEN = 1901     # line 182
R_DOOR_CLOSE = 1902    # line 186
R_TERMINATE = 1903     # line 209
R_IMPORT = 1904        # plate from transfer station, line 222
R_EXPORT = 1905        # plate to transfer station, line 207
R_BARCODE_POS = 1910   # shovel to barcode reading position, line 274
R_SHOVEL_SENSOR_ON = 1911  # line 529
F_READY = 1915         # ready flag, line 327
F_ERROR = 1814         # error flag, line 331
F_SHOVEL = 1812        # shovel plate sensor, line 531
F_TRANSFER = 1813      # transfer station plate sensor, line 543
DM_CASSETTE = 0        # WR DM0 m, line 199
DM_LEVEL = 5           # WR DM5 n, line 202
DM_STEPS = 23          # WR DM23 steps, line 200
DM_POSITIONS = 25      # WR DM25 positions, line 201
DM_ERROR = 200         # RD DM200, line 333

# Motor steps per site height in mm (liconic_backend.py lines 28-41).
SITE_HEIGHT_TO_STEPS = {5: 377, 11: 582, 12: 617, 17: 788, 22: 959, 23: 994, 24: 1028,
                        27: 1131, 44: 1713, 53: 2021, 66: 2467, 104: 3563}

# Controller errors, constants.py lines 66-72; meanings in our words from errors.py lines 30-55.
CONTROLLER_ERRORS = {
    "E0": "relay error: undefined timer, counter or data memory",
    "E1": "command error: invalid command, or communication not opened by CR",
    "E2": "program error: controller firmware lost",
    "E3": "hardware error: controller faulty",
    "E4": "write protected: unauthorized access",
    "E5": "base unit error: unauthorized access",
}

# Handling error codes, constants.py lines 75-113. Base codes 00001-00017; a leading 1xx is an
# import step, 2xx an export step; 3xx-7xx repeat the base codes for remove, barcode read, place,
# set and get (lines 115-178).
HANDLING_BASE = {
    1: "general handling error", 7: "gate open error", 8: "gate close error",
    9: "general lift positioning error", 10: "user access error", 11: "stacker slot error",
    12: "remote access level error", 13: "plate transfer detection error",
    14: "lift initialization error", 15: "plate on shovel detected", 16: "no plate on shovel detected",
    17: "no recovery",
}
HANDLING_STEPS = {
    100: "import: stacker positioning", 101: "import: handler turn out to transfer",
    102: "import: shovel outer transfer", 103: "import: lift at transfer",
    104: "import: shovel inner transfer", 105: "import: handler turn in",
    106: "import: lift travel to stacker", 107: "import: shovel to stacker front",
    108: "import: lift place in stacker", 109: "import: shovel inner stacker",
    110: "import: lift travel back", 111: "import: lift init",
    200: "export: lift travel to stacker", 201: "export: shovel to stacker front",
    202: "export: lift take from stacker", 203: "export: shovel inner stacker",
    204: "export: lift to transfer", 205: "export: handler turn out to transfer",
    206: "export: shovel outer transfer", 207: "export: lift place at transfer",
    208: "export: shovel inner transfer", 209: "export: handler turn in",
    210: "export: lift travel back", 211: "export: lift init",
}
HANDLING_GROUPS = {3: "plate remove", 4: "barcode read", 5: "plate place", 6: "plate set", 7: "plate get"}


class ControllerError(DeviceError):
    """The controller answered E0-E5 (or another E code)."""


class HandlingError(DeviceError):
    """The error flag (RD 1814) is set; the code comes from RD DM200."""


class HandlerTimeout(DriverError):
    """The ready flag did not come back within the timeout and no error flag was set."""


class InvalidArgument(DriverError):
    """An argument is outside what this backend can send."""


class BarcodeNoRead(DriverError):
    """The barcode scanner returned nothing."""


def handling_error_text(code):
    """Meaning of a 5-digit handling error code, in our words."""
    try:
        n = int(code)
    except (TypeError, ValueError):
        return "handling error %r does not parse" % (code,)
    if n in HANDLING_BASE:
        return HANDLING_BASE[n]
    if n in HANDLING_STEPS:
        return HANDLING_STEPS[n]
    group, base = divmod(n, 100)
    if group in HANDLING_GROUPS and base in HANDLING_BASE:
        return "%s: %s" % (HANDLING_GROUPS[group], HANDLING_BASE[base])
    return "unknown handling error"


# ---------------------------------------------------------------- pure builders

def _ascii(text):
    return text.encode("ascii") + CMD_TERM


def build_handshake():
    """CR then CR terminator: opens communication (line 114)."""
    return _ascii("CR")


def build_set(relay):
    """ST <relay>: set a relay (lines 177-209)."""
    return _ascii("ST %d" % int(relay))


def build_reset(relay):
    """RS <relay>: reset a relay (line 280)."""
    return _ascii("RS %d" % int(relay))


def build_read_flag(relay):
    """RD <relay>: read a flag (lines 132, 327, 331, 531, 543)."""
    return _ascii("RD %d" % int(relay))


def build_read_dm(register):
    """RD DM<register>: read a data memory word (line 333)."""
    return _ascii("RD DM%d" % int(register))


def build_write_dm(register, value):
    """WR DM<register> <value>: write a data memory word (lines 199-202)."""
    return _ascii("WR DM%d %d" % (int(register), int(value)))


def build_slot_registers(cassette, level, steps, positions):
    """The 4 writes that select a slot, in the open driver's order (lines 199-202)."""
    return [build_write_dm(DM_CASSETTE, cassette), build_write_dm(DM_STEPS, steps),
            build_write_dm(DM_POSITIONS, positions), build_write_dm(DM_LEVEL, level)]


# ---------------------------------------------------------------- pure parsers

def parse_reply(line):
    """Strip the reply; raise ControllerError for a reply starting with E (lines 294-303)."""
    if not line:
        raise TransportTimeout("empty reply")
    try:
        text = bytes(line).decode("ascii").strip()
    except UnicodeDecodeError:
        raise ProtocolError("reply is not ASCII: %r" % (bytes(line),))
    if not text:
        raise ProtocolError("blank reply")
    if text.startswith("E"):
        meaning = CONTROLLER_ERRORS.get(text, "unknown controller error")
        raise ControllerError(text, "controller replied %s: %s" % (text, meaning))
    return text


def parse_ok(line):
    """A set, reset or write: the open driver shows OK (lines 126 and 281)."""
    text = parse_reply(line)
    if text != "OK":
        raise ProtocolError("expected OK, got %r" % text)
    return True


def parse_flag(line):
    """A flag read: "1" -> True, "0" -> False, anything else is a ProtocolError (lines 532-537)."""
    text = parse_reply(line)
    if text == "1":
        return True
    if text == "0":
        return False
    raise ProtocolError("expected 1 or 0, got %r" % text)


def parse_dm(line):
    """A data memory read: decimal digits, returned as the string the controller sent."""
    text = parse_reply(line)
    if not text.isdigit():
        raise ProtocolError("expected digits, got %r" % text)
    return text


def parse_handshake(line):
    text = parse_reply(line)
    if text != "CC":
        raise ProtocolError("expected CC, got %r" % text)
    return True


def handling_error(code_text):
    """The exception for an error register value read from DM200 (lines 333-338)."""
    return HandlingError(code_text, "handling error %s: %s" % (code_text, handling_error_text(code_text)))


# ---------------------------------------------------------------- backend

def _int_arg(name, value, lo, hi):
    if isinstance(value, bool) or not isinstance(value, int):
        raise InvalidArgument("%s must be an integer, got %r" % (name, value))
    if not lo <= value <= hi:
        raise InvalidArgument("%s must be %d to %d, got %d" % (name, lo, hi, value))
    return value


class Backend:
    """Same method names as the open driver; cassettes and levels are plain integers (1-based).

    racks: list of (site_height_mm, positions), 1 per cassette. Default: 10 cassettes of the
    17 mm, 22-site rack (an assumed STX220 layout; see params/liconic_stx.json).
    barcode_scanner: an object with scan() -> str or None, as in the open driver.
    """

    def __init__(self, transport, barcode_scanner=None, racks=None):
        self.transport = transport
        self.barcode_scanner = barcode_scanner
        self.racks = list(racks) if racks is not None else [(17, 22)] * 10
        clock = getattr(transport, "clock", None)
        self._now = clock.now if clock is not None else time.monotonic
        self._sleep = getattr(transport, "elapse", None) or time.sleep
        self.log = []  # every command sent, as text

    # ---- line ----

    def _exchange(self, data):
        self.transport.reset_input()
        self.transport.write(data)
        self.log.append(data.decode("ascii").rstrip("\r"))
        return self.transport.read_until(REPLY_TERM, READ_TIMEOUT)

    def _send(self, data):
        """Any reply that is not an error is accepted, as in the open driver (lines 294-304)."""
        return parse_reply(self._exchange(data))

    def _send_ok(self, data):
        """Only where the open driver checks for OK: ST 1801 (line 126) and RS 1910 (line 281)."""
        return parse_ok(self._exchange(data))

    def _read_flag(self, relay):
        return parse_flag(self._exchange(build_read_flag(relay)))

    def _poll_is_one(self, relay):
        """A poll as in the open driver (lines 132-134, 327-332): an E reply raises, "1" is True,
        any other reply is False (not ready, or no error flag) rather than a ProtocolError."""
        return self._send(build_read_flag(relay)) == "1"

    def _wait_ready(self, timeout=READY_TIMEOUT):
        deadline = self._now() + timeout
        while self._now() < deadline:
            if self._poll_is_one(F_READY):
                return
            self._sleep(POLL_INTERVAL)
        if self._poll_is_one(F_ERROR):
            raise handling_error(parse_dm(self._exchange(build_read_dm(DM_ERROR))))
        raise HandlerTimeout("handler not ready within %g s and no error flag" % timeout)

    def _slot(self, cassette, level):
        cassette = _int_arg("cassette", cassette, 1, len(self.racks))
        site_height, positions = self.racks[cassette - 1]
        level = _int_arg("level", level, 1, positions)
        if site_height not in SITE_HEIGHT_TO_STEPS:
            raise InvalidArgument("no motor step size known for site height %r mm" % (site_height,))
        return cassette, level, SITE_HEIGHT_TO_STEPS[site_height], positions

    def _select(self, cassette, level):
        cassette, level, steps, positions = self._slot(cassette, level)
        for data in build_slot_registers(cassette, level, steps, positions):
            self._send(data)
        return cassette, level

    def _require_scanner(self):
        """Checked before anything is sent, as in the open driver (lines 271-272 and 565-566)."""
        if self.barcode_scanner is None:
            raise DriverError("no barcode scanner configured")

    def _scan(self):
        self._require_scanner()
        code = self.barcode_scanner.scan()
        if not code:
            raise BarcodeNoRead("the barcode scanner returned no read")
        return str(code)

    # ---- methods named as in the open driver ----

    def setup(self):
        """CR -> CC, ST 1801 -> OK, then poll RD 1915 for up to 15 s (lines 114-139)."""
        parse_handshake(self._exchange(build_handshake()))
        self._send_ok(build_set(R_ACTIVATE))
        deadline = self._now() + SETUP_READY_TIMEOUT
        while self._now() < deadline:
            if self._poll_is_one(F_READY):
                return True
            self._sleep(SETUP_POLL_INTERVAL)
        raise HandlerTimeout("not ready within %g s of setup" % SETUP_READY_TIMEOUT)

    def initialize(self):
        """ST 1900, ST 1801, wait ready (lines 176-179)."""
        self._send(build_set(R_INIT))
        self._send(build_set(R_ACTIVATE))
        self._wait_ready()

    def open_door(self):
        """ST 1901, wait ready (lines 181-183)."""
        self._send(build_set(R_DOOR_OPEN))
        self._wait_ready()

    def close_door(self):
        """ST 1902, wait ready (lines 185-187)."""
        self._send(build_set(R_DOOR_CLOSE))
        self._wait_ready()

    def read_barcode_inline(self, cassette, plt_position):
        """ST 1910, wait, scan, RS 1910 -> OK, wait (lines 270-284). Uses the slot already written
        to DM0/DM5; cassette and plt_position are only checked, as the open driver only logs them."""
        self._require_scanner()
        self._slot(cassette, plt_position)
        self._send(build_set(R_BARCODE_POS))
        self._wait_ready()
        code = self._scan()
        self._send_ok(build_reset(R_BARCODE_POS))
        self._wait_ready()
        return code

    def fetch_plate_to_loading_tray(self, cassette, level, read_barcode=False):
        """Slot registers, [barcode], ST 1905, wait ready, ST 1903 (lines 189-209).
        Returns the barcode read, or None when read_barcode is False."""
        if not isinstance(read_barcode, bool):
            raise InvalidArgument("read_barcode must be true or false")
        cassette, level = self._select(cassette, level)
        code = self.read_barcode_inline(cassette, level) if read_barcode else None
        self._send(build_set(R_EXPORT))
        self._wait_ready()
        self._send(build_set(R_TERMINATE))
        return code

    def take_in_plate(self, cassette, level, read_barcode=False):
        """Slot registers, ST 1904, wait ready, [barcode], ST 1903 (lines 211-228).
        Returns the barcode read, or None when read_barcode is False."""
        if not isinstance(read_barcode, bool):
            raise InvalidArgument("read_barcode must be true or false")
        cassette, level = self._select(cassette, level)
        self._send(build_set(R_IMPORT))
        self._wait_ready()
        code = self.read_barcode_inline(cassette, level) if read_barcode else None
        self._send(build_set(R_TERMINATE))
        return code

    def scan_barcode(self, cassette, level):
        """Slot registers, ST 1910, wait ready, scan (lines 563-580). Like the open driver, it
        leaves the shovel at the barcode position (no RS 1910)."""
        self._require_scanner()
        cassette, level = self._select(cassette, level)
        self._send(build_set(R_BARCODE_POS))
        self._wait_ready()
        return self._scan()

    def check_shovel_sensor(self):
        """ST 1911, wait 0.1 s, RD 1812 (lines 524-537)."""
        self._send(build_set(R_SHOVEL_SENSOR_ON))
        self._sleep(0.1)
        return self._read_flag(F_SHOVEL)

    def check_transfer_sensor(self):
        """RD 1813 (lines 539-549)."""
        return self._read_flag(F_TRANSFER)
