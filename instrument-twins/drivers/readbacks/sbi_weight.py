"""One SBI print request to a Sartorius laboratory balance.

It sends no tare, zero or adjustment command. A balance can be set to tare itself after
printing, so the host must confirm that option is off.
"""

from datetime import datetime, timezone
import re
from typing import NamedTuple

from core import CommandRejected, DeviceError, ProtocolError, TransportTimeout


class Balance(NamedTuple):
    label: str
    capacity_g: float
    scope: str


MODELS = {
    "sartorius-cubis-ii-mca225s": Balance(
        "MCA225S", 220.0,
        "One SBI print request (ESC P) over RS-232 or the USB virtual COM port. Host confirms the unit."),
    "sartorius-cubis-ii-mca6202s": Balance(
        "MCA6202S", 6200.0,
        "One SBI print request (ESC P) documented for sibling MCA models. Confirm the exact model first."),
    "sartorius-secura-224-1s": Balance(
        "SECURA224-1S", 220.0,
        "One SBI print request (ESC P) through the PC-SBI virtual COM port. Host confirms the unit."),
}
PRINT = b"\x1bP\r\n"
_UNITS = {"g": 1.0, "mg": 0.001, "kg": 1000.0}
_STATUS = re.compile(r" *(High|Low|--|Cal\. ?(?:Ext|Int)\.?|(?:APP|DIS|PRT)\. ?ERR|Err +[0-9]{1,3}) *", re.I)


def finite_timeout(value):
    return type(value) in (int, float) and 0 < value <= 30


class Session:
    """One exclusive, idle port already in SBI mode. The host opens and configures it."""

    def __init__(self, port, *, host_confirmed_hall_id, with_header, stable_output, automatic_output_off,
                 tare_after_print_off):
        if type(host_confirmed_hall_id) is not str or host_confirmed_hall_id not in MODELS:
            raise ValueError("unsupported balance")
        if type(with_header) is not bool:
            raise ValueError("state whether the balance prints the ID code header")
        if stable_output is not True or automatic_output_off is not True:
            raise ValueError("set SBI output to stable values and automatic output to off")
        if tare_after_print_off is not True:
            raise ValueError("confirm that the balance does not tare itself after printing")
        if not finite_timeout(getattr(port, "timeout", None)) or not finite_timeout(getattr(port, "write_timeout", None)):
            raise ValueError("open the port with finite read and write timeouts")
        self.hall_id = host_confirmed_hall_id
        self.with_header = with_header
        self._port = port

    def exchange(self):
        # A reply carries no request identifier. After any failure a late frame could
        # be mistaken for the next answer, so each session allows a single attempt.
        port, self._port = self._port, None
        if port is None:
            raise ProtocolError("spent balance session")
        try:
            if port.in_waiting != 0:
                raise ProtocolError("unread bytes on the balance port")
            port.write(PRINT)
            frame = port.read_until(b"\n")
        except ProtocolError:
            raise
        except TimeoutError as exc:
            raise TransportTimeout("balance request timed out") from exc
        except Exception as exc:
            raise ProtocolError("balance exchange failed") from exc
        if frame == b"":
            raise TransportTimeout("no balance reply")
        return frame


def grams(frame, *, with_header, capacity_g):
    """Parse a 16-character SBI record, or 22 characters with its six-character ID code."""
    if type(frame) is not bytes or len(frame) != (22 if with_header else 16) or not frame.endswith(b"\r\n"):
        raise ProtocolError("unexpected SBI record length or terminator")
    try:
        text = frame[:-2].decode("ascii")
    except UnicodeDecodeError as exc:
        raise ProtocolError("non-ASCII SBI record") from exc
    code = ""
    if with_header:
        code, text = text[:6].strip(), text[6:]
    status = _STATUS.fullmatch(text)
    if status:
        raise DeviceError(status[1], "the balance reported a status instead of a weight")
    if with_header and code != "N":
        raise ProtocolError("expected a net weight record")
    sign, digits, gap, unit = text[0], text[1:10].strip(), text[10], text[11:14].strip()
    if sign not in "+- " or gap != " " or not re.fullmatch(r"[0-9]+(?:[.,][0-9]+)?", digits):
        raise ProtocolError("invalid SBI weight fields")
    if unit == "":
        raise CommandRejected("no_unit", "no unit field, so the weight has not settled")
    if unit not in _UNITS:
        raise ProtocolError("expected a weight in g, mg or kg")
    value = float(digits.replace(",", ".")) * _UNITS[unit]
    if value > 1.05 * capacity_g:
        raise ProtocolError("weight exceeds the confirmed model's capacity")
    return -value if sign == "-" else value


def read_weight(session, *, hall_id):
    """Read one settled weight. Without the ID code the record does not say net or gross."""
    if type(session) is not Session or type(hall_id) is not str or session.hall_id != hall_id:
        raise ValueError("require a session for this host-confirmed balance")
    value = grams(session.exchange(), with_header=session.with_header, capacity_g=MODELS[hall_id].capacity_g)
    return {"hall_id": hall_id, "readback": "ESC P", "net_grams" if session.with_header else "displayed_grams": value, "identity_source": "host",
            "hardware_verified": False, "host_read_utc": datetime.now(timezone.utc).isoformat()}
