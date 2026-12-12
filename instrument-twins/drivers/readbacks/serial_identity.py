"""One read on a caller-supplied, synchronized line. No setup, triggering or retries."""
import math
import re

from core import ProtocolError, TransportTimeout
from ._identifiers import identified


# QInstruments integration manual 010.8, pp. 2, 6, 9 and 20.
# The article number distinguishes e.g. Q1 from Q1 3 mm.
Q_MODELS = {
    "qinstruments-bioshake-3000": ("2016-0016", (1, 6)),
    "qinstruments-bioshake-3000-elm": ("2016-0017", (1, 6)),
    "qinstruments-bioshake-3000-t-elm": ("2016-0517", (1, 6)),
    "qinstruments-bioshake-5000-elm": ("2016-0022", (1, 6)),
    "qinstruments-bioshake-d30-t-elm": ("2016-0518", (1, 6)),
    "qinstruments-bioshake-q1": ("2016-0600", (1, 0)),
    "qinstruments-bioshake-q2": ("2016-0620", (1, 0)),
    "qinstruments-coldplate": ("2016-0110", (2, 4)),
    "qinstruments-heatplate": ("2016-0100", (1, 6)),
}
KEYENCE = "keyence-bl-600ha"
LINE_SCANNER = "generic-rs-232-or-usb-virtual-com-barcode-scanners"


class Session:
    """One exchange only. After any attempt the host must supply a fresh session."""

    def __init__(self, transport, *, host_confirmed_hall_id, timeout=1.0):
        if host_confirmed_hall_id not in (*Q_MODELS, KEYENCE, LINE_SCANNER):
            raise ValueError("unsupported instrument")
        if type(timeout) not in (int, float) or not 0.1 <= timeout <= 30 or not math.isfinite(timeout):
            raise ValueError("invalid response timeout")
        self.hall_id = host_confirmed_hall_id
        self.timeout = timeout
        self._line = transport

    def _receive(self, hall_id, ending):
        if self.hall_id != hall_id:
            raise ValueError("the host confirmed a different model")
        if self._line is None:
            raise ProtocolError("session spent, check line synchronization")
        line, self._line = self._line, None
        request = b"getSerial\r" if hall_id in Q_MODELS else b"RMOTOR\r" if hall_id == KEYENCE else None
        try:
            if request:
                line.write(request)
            frame = line.read_until(ending, self.timeout)
        except (TimeoutError, TransportTimeout):
            raise TransportTimeout("no complete readback in time") from None
        except OSError:
            raise ProtocolError("serial readback failed") from None
        if not isinstance(frame, bytes) or not frame.endswith(ending):
            raise ProtocolError("missing reply terminator")
        data = frame[:-len(ending)]
        if not re.fullmatch(rb"[ -~]{1,128}", data):
            raise ProtocolError("invalid or ambiguous reply")
        return data


def read_serial(session, *, hall_id, article_number, firmware, expected_serial):
    """Match one device label against a serial reply, preserving leading zeroes."""
    if hall_id not in Q_MODELS or Q_MODELS[hall_id][0] != article_number:
        raise ValueError("confirm the exact QInstruments article number")
    if (not isinstance(firmware, str) or not re.fullmatch(r"[0-9]{1,3}\.[0-9]{1,3}(?:\.[0-9]{1,4})?", firmware)
            or tuple(map(int, firmware.split(".")[:2])) < Q_MODELS[hall_id][1]):
        raise ValueError("need a supported host-confirmed firmware revision")
    if (not identified(expected_serial) or not re.fullmatch(r"[0-9]{1,32}", expected_serial)
            or not expected_serial.strip("0")):
        raise ValueError("need an independent decimal serial from the unit label")
    data = session._receive(hall_id, b"\r\n")
    if data != expected_serial.encode("ascii"):
        raise ProtocolError("device error or serial mismatch")
    return dict(hall_id=hall_id, serial_match=True, identity_source="host_and_serial", hardware_verified=False)


def read_motor_state(session, *, hall_id):
    """Read the BL-600HA status token without starting a scan."""
    if hall_id != KEYENCE:
        raise ValueError("wrong Keyence model")
    token = session._receive(hall_id, b"\r")
    if token not in (b"MOTORON", b"MOTOROFF"):
        raise ProtocolError("unrecognized scanner status")
    return dict(hall_id=hall_id, motor_on=token == b"MOTORON", identity_source="host", hardware_verified=False)


def match_label(session, *, hall_id, expected_label, terminator):
    """Receive one externally supplied line. No write is issued."""
    if hall_id != LINE_SCANNER or type(terminator) is not bytes or terminator not in (b"\r", b"\n", b"\r\n"):
        raise ValueError("confirm scanner and configured line ending")
    if not identified(expected_label) or not expected_label.isprintable():
        raise ValueError("supply a known test label")
    if session._receive(hall_id, terminator) != expected_label.encode("ascii"):
        raise ProtocolError("reference label mismatch")
    return dict(hall_id=hall_id, label_match=True, identity_source="host", hardware_verified=False)
