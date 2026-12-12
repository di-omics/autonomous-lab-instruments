"""Cognex DataMan DMCC backend (DataMan Control Commands, plain text over TCP or serial).

SYNTHETIC. Hardware validation: pending. Written from the maker's command reference and read
against a twin only; nothing here has been run on a reader.

Sources (every format below comes from these pages; see evidence/cognex_dmcc.json):
  [MAIN]   DMCC Reference, "DataMan Control Commands Overview", revision 6.2.5.179, 2021-09-08
           https://docs.cognex.com/dmst_625/web/EN/DMCC/Content/Topics/dmcc-main.html
  [SYNTAX] DataMan Communications and Programming Guide, "Command Syntax", revision 6.2.5.3
           https://docs.cognex.com/dmst_625/web/EN/Comms_Prog_Manual/Content/Topics/PDF/DMCAP/CommandSyntax.htm
  Command pages under https://docs.cognex.com/dmst_625/web/EN/DMCC/Content/Topics/ :
    DEVICE.TYPE idp10157596208.htm, DEVICE.NAME idp10157617392.htm,
    DEVICE.FIRMWARE-VER idp10157606640.htm, TRIGGER (software trigger) idp10153321456.htm,
    TRIGGER (GET state) idp10153326640.htm, COM.DMCC-RESPONSE idp10156534528.htm.

Frame: header "||" [checksum[:command-id]] ">" + body + footer CR LF. Body = action, parameter,
arguments separated by single spaces. Booleans ON/OFF, integers in decimal, strings in double
quotes with backslash escapes for quote, backslash, pipe, tab, CR and LF.
Extended reply: "||" [checksum[:command-id]] "[" status "]" data CR LF. Silent mode (the
default): "Invalid commands are ignored without feedback" and "Command responses are sent in
space delimited ASCII text without a header or footer"; a SET gets "no response" (examples table).
The reply lines for status 100 to 105 and the command-id echo are assembled from the response
header rule "||checksum:command-id[status]" and the status list; no page shows them as lines.
Command lines other than GET / SET SYMBOL.DATAMATRIX and TRIGGER ON are assembled from the syntax
rules plus each command page's name and action; the command pages show no syntax line.

Method names: no open driver was read for this slice, so the method names are made here from
the DMCC command names (get_device_type <- GET DEVICE.TYPE, trigger_on <- TRIGGER ON, and so on).

What is NOT implemented, on purpose:
  - checksum mode 1. The reference says only "last byte before footer is XOR of bytes" with no
    worked example, so the byte range and the encoding of that byte are not settled.
  - silent-mode reading. The reference says silent responses have no header and no footer, so
    a reply cannot be framed by a terminator; every read here expects the extended form. Switch
    with set_response_mode(1) first; a GET in silent mode ends in TransportTimeout.
  - the content of a no-read response. The reference does not give it; pass noread_string to
    the Backend if the reader's no-read text is known.
"""

import base64
import re
from dataclasses import dataclass
from typing import Optional

from core import CommandRejected, DeviceError, ProtocolError, TransportTimeout

FOOTER = b"\r\n"
HEADER_START = b"||"

# ---------------------------------------------------------------- status codes ([MAIN], [SYNTAX])

STATUS_OK = 0
STATUS_READ_STRING = 1

STATUS_TEXT = {
    0: "no error",
    1: "reader initiated read-string",
    100: "unidentified error",
    101: "command invalid",
    102: "parameter invalid or missing feature",
    103: "checksum incorrect",
    104: "parameter rejected or altered due to reader state",
    105: "reader not accessible (wireless reader offline for the base station)",
}


class DmccUnidentifiedError(DeviceError):
    """Status 100."""


class DmccCommandInvalid(DeviceError):
    """Status 101."""


class DmccParameterInvalid(DeviceError):
    """Status 102."""


class DmccChecksumIncorrect(DeviceError):
    """Status 103."""


class DmccParameterRejected(CommandRejected):
    """Status 104: rejected or altered because of the reader state (a "not now")."""


class DmccReaderUnavailable(CommandRejected):
    """Status 105: the assigned (wireless) reader cannot be reached."""


class DmccSilentReply(ProtocolError):
    """A reply without a DMCC header: the reader is in silent mode, or this is not DMCC."""


ERROR_CLASSES = {
    100: DmccUnidentifiedError,
    101: DmccCommandInvalid,
    102: DmccParameterInvalid,
    103: DmccChecksumIncorrect,
    104: DmccParameterRejected,
    105: DmccReaderUnavailable,
}


def error_for_status(status):
    """The typed error for a reply status of 100 or more (or any status not in the reference)."""
    cls = ERROR_CLASSES.get(status, DeviceError)
    text = STATUS_TEXT.get(status, "status %d is not in the DMCC reference" % status)
    return cls(status, text)


# ---------------------------------------------------------------- building commands

_ESCAPES = (("\\", "\\\\"), ('"', '\\"'), ("|", "\\|"), ("\t", "\\t"), ("\r", "\\r"), ("\n", "\\n"))


def escape_string(text):
    """Backslash-escape quote, backslash, pipe, tab, CR and LF ([MAIN] Arguments)."""
    for raw, esc in _ESCAPES:
        text = text.replace(raw, esc)
    return text


def unescape_string(text):
    """Inverse of escape_string."""
    table = {"\\": "\\", '"': '"', "|": "|", "t": "\t", "r": "\r", "n": "\n"}
    out = []
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "\\" and i + 1 < len(text) and text[i + 1] in table:
            out.append(table[text[i + 1]])
            i += 2
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def format_arg(value):
    """bool -> ON/OFF, int -> decimal, str -> quoted and escaped ([MAIN] Arguments)."""
    if isinstance(value, bool):
        return "ON" if value else "OFF"
    if isinstance(value, int):
        return "%d" % value
    if isinstance(value, str):
        return '"%s"' % escape_string(value)
    raise TypeError("a DMCC argument is a bool, int or str, not %r" % (value,))


def build_header(checksum=0, command_id=None):
    """"||>" by default, "||0:123>" with a command id, "||1>" with checksum on ([MAIN] Header)."""
    if checksum not in (0, 1):
        raise ValueError("checksum is 0 or 1")
    if command_id is None:
        return b"||>" if checksum == 0 else b"||%d>" % checksum
    if not isinstance(command_id, int) or command_id < 0:
        raise ValueError("command id is a non-negative integer")
    return b"||%d:%d>" % (checksum, command_id)


def build_command(action, parameter=None, args=(), command_id=None, checksum=0):
    """1 DMCC command: header + body + CR LF. Only checksum 0 is built (see module docstring)."""
    if checksum != 0:
        raise NotImplementedError(
            "checksum mode 1 is not built: the reference does not settle the byte range or encoding")
    parts = [action]
    if parameter is not None:
        parts.append(parameter)
    parts.extend(format_arg(a) for a in args)
    body = " ".join(parts)
    if any(ord(c) < 32 or ord(c) > 126 for c in body):
        raise ValueError("a DMCC command body is printable ASCII")
    return build_header(checksum, command_id) + body.encode("ascii") + FOOTER


def build_get(parameter, command_id=None):
    return build_command("GET", parameter, (), command_id)


def build_set(parameter, value, command_id=None):
    return build_command("SET", parameter, (value,), command_id)


def build_trigger(on, command_id=None):
    """TRIGGER ON / TRIGGER OFF (argument "state", type bool, on the TRIGGER page)."""
    return build_command("TRIGGER", None, (bool(on),), command_id)


# ---------------------------------------------------------------- parsing replies

_REPLY = re.compile(rb"^\|\|(?:(\d+)(?::(\d+))?)?\[(\d+)\](.*)$", re.DOTALL)


@dataclass
class Reply:
    status: int
    data: str
    command_id: Optional[int] = None
    checksum: int = 0


def parse_reply(line):
    """Parse 1 extended reply line. Raises the typed error for status 100 and up."""
    raw = bytes(line)
    if raw.endswith(FOOTER):
        raw = raw[:-2]
    if not raw.startswith(HEADER_START):
        raise DmccSilentReply("reply has no DMCC header (silent mode?): %r" % raw[:60])
    m = _REPLY.match(raw)
    if not m:
        raise ProtocolError("reply header does not parse: %r" % raw[:60])
    checksum = int(m.group(1)) if m.group(1) is not None else 0
    command_id = int(m.group(2)) if m.group(2) is not None else None
    status = int(m.group(3))
    if checksum != 0:
        raise ProtocolError("reply with checksum mode %d: not verified by this driver" % checksum)
    if status not in (STATUS_OK, STATUS_READ_STRING):
        raise error_for_status(status)
    return Reply(status, m.group(4).decode("latin-1"), command_id, checksum)


def parse_ack(line):
    """A SET or action reply: "||[0]" with no data."""
    reply = parse_reply(line)
    if reply.status != STATUS_OK or reply.data != "":
        raise ProtocolError("expected an empty acknowledgement, got %r" % (line,))
    return reply


def parse_value(line):
    """A GET reply: "||[0]<data>". Returns the data text."""
    reply = parse_reply(line)
    if reply.status != STATUS_OK:
        raise ProtocolError("expected status 0, got %d" % reply.status)
    return reply.data


def parse_bool(text):
    t = text.strip().upper()
    if t == "ON":
        return True
    if t == "OFF":
        return False
    raise ProtocolError("expected ON or OFF, got %r" % text)


def parse_int(text):
    try:
        return int(text.strip())
    except ValueError:
        raise ProtocolError("expected an integer, got %r" % text)


def parse_string(text):
    """A string value, quoted or not (the reference does not show a string reply)."""
    t = text.strip()
    if len(t) >= 2 and t[0] == '"' and t[-1] == '"':
        return unescape_string(t[1:-1])
    return t


def parse_read_string(line):
    """The reader-initiated line "||[1]<base64>" after TRIGGER ON. Returns the decoded text."""
    reply = parse_reply(line)
    if reply.status != STATUS_READ_STRING:
        raise ProtocolError("expected a read-string (status 1), got status %d" % reply.status)
    try:
        raw = base64.b64decode(reply.data.encode("ascii"), validate=True)
    except (ValueError, UnicodeEncodeError):
        raise ProtocolError("read-string is not base64: %r" % reply.data[:60])
    return raw.decode("latin-1")


@dataclass
class TriggerResult:
    data: str
    no_read: Optional[bool]  # None when the reader's no-read text is not known to the Backend


# ---------------------------------------------------------------- backend

class Backend:
    """DMCC over any core Transport (SocketTransport to port 23 on an Ethernet reader).

    Every read expects extended replies; call set_response_mode(1) once after connecting.
    """

    def __init__(self, transport, timeout=1.0, read_timeout=5.0, noread_string=None,
                 use_command_ids=False):
        self.transport = transport
        self.timeout = timeout
        self.read_timeout = read_timeout
        self.noread_string = noread_string
        self.use_command_ids = use_command_ids
        self._next_id = 1

    def _id(self):
        if not self.use_command_ids:
            return None
        cid = self._next_id
        self._next_id += 1
        return cid

    def _check_id(self, reply, cid):
        # "The command-id sent to the reader is returned in the response header." ([MAIN])
        if cid is None:
            return
        if reply.command_id is None:
            raise ProtocolError("command id %d was sent but the reply header has none" % cid)
        if reply.command_id != cid:
            raise ProtocolError("reply for command id %d, expected %d" % (reply.command_id, cid))

    def _send(self, command):
        self.transport.reset_input()
        self.transport.write(command)

    def _read_line(self, timeout=None):
        return self.transport.read_until(FOOTER, self.timeout if timeout is None else timeout)

    def _get(self, parameter):
        cid = self._id()
        self._send(build_get(parameter, cid))
        line = self._read_line()
        reply = parse_reply(line)
        self._check_id(reply, cid)
        return parse_value(line)

    def _set(self, parameter, value):
        cid = self._id()
        self._send(build_set(parameter, value, cid))
        line = self._read_line()
        self._check_id(parse_ack(line), cid)

    # COM.DMCC-RESPONSE: 0 silent (default), 1 extended
    def set_response_mode(self, mode):
        """SET COM.DMCC-RESPONSE <mode>. A SET in silent mode gets no reply, so the reply is
        optional here; for mode 1 the new mode is read back with GET."""
        if mode not in (0, 1):
            raise ValueError("mode is 0 (silent) or 1 (extended)")
        self._send(build_set("COM.DMCC-RESPONSE", mode))
        try:
            line = self._read_line()
        except TransportTimeout:
            line = None
        if line is not None and line.startswith(HEADER_START):
            parse_ack(line)
        if mode == 1:
            got = self.get_response_mode()
            if got != 1:
                raise ProtocolError("response mode reads %d after SET 1" % got)
        return mode

    def get_response_mode(self):
        return parse_int(self._get("COM.DMCC-RESPONSE"))

    # DEVICE.*
    def get_device_type(self):
        return parse_string(self._get("DEVICE.TYPE"))

    def get_device_name(self):
        return parse_string(self._get("DEVICE.NAME"))

    def set_device_name(self, name):
        self._set("DEVICE.NAME", str(name))

    def get_firmware_version(self):
        return parse_string(self._get("DEVICE.FIRMWARE-VER"))

    # SYMBOL.DATAMATRIX: the GET and SET example on [MAIN]
    def get_datamatrix_enabled(self):
        return parse_bool(self._get("SYMBOL.DATAMATRIX"))

    def set_datamatrix_enabled(self, on):
        self._set("SYMBOL.DATAMATRIX", bool(on))

    # TRIGGER
    def get_trigger_state(self):
        """GET TRIGGER: int, range 0 or 1; the page defines only "0: Off"."""
        return parse_int(self._get("TRIGGER"))

    def trigger_off(self):
        """TRIGGER OFF. The reference lists OFF as the other bool value but does not say what it does."""
        cid = self._id()
        self._send(build_trigger(False, cid))
        self._check_id(parse_ack(self._read_line()), cid)

    def trigger_on(self):
        """TRIGGER ON, then wait for the read-string: decoded data or the no-read response."""
        cid = self._id()
        self._send(build_trigger(True, cid))
        acked = False
        data = None
        for _ in range(2):
            line = self._read_line(self.timeout if not acked and data is None else self.read_timeout)
            reply = parse_reply(line)
            if reply.status == STATUS_OK:
                self._check_id(reply, cid)
                acked = True
                if data is not None:
                    break
            else:
                data = parse_read_string(line)
                if acked:
                    break
        if data is None:
            raise ProtocolError("no read-string after TRIGGER ON")
        no_read = None if self.noread_string is None else (data == self.noread_string)
        return TriggerResult(data, no_read)
