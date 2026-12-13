"""Compare the version and serial replies from a host-selected Harvard Apparatus unit."""

import re

from core import ProtocolError, TransportTimeout
from .sbi_weight import finite_timeout


PHD = "harvard-apparatus-phd-ultra"
ELITE = "harvard-apparatus-pump-11-elite"
MODELS = {
    PHD: "Harvard PHD ULTRA serial comparison and three-part firmware on an idle, "
         "exclusive address-zero port. Version reads only.",
    ELITE: "Harvard Pump 11 Elite serial comparison and four-part firmware on an idle, "
           "exclusive address-zero port. Version reads only.",
}
_END = b"\n:"
_SHORT = {
    PHD: re.compile(rb"\nPHD Ultra +([0-9]{1,4}(?:\.[0-9]{1,4}){2})\r\n:"),
    ELITE: re.compile(rb"\n *11 Elite +([0-9]{1,4}(?:\.[0-9]{1,4}){3})\r\n:"),
}
_FULL = re.compile(
    rb"\nFirmware: +v([0-9]{1,4}(?:\.[0-9]{1,4}){2,3})\r"
    rb"\nPump address: +0\r\nSerial number: +(C[0-9]{6})\r"
    rb"\nDevice ID: +[0-9]{8}\r\n:"
)


class Session:
    """Consume one synchronized, non-echo, poll-off connection for one identity check."""

    def __init__(self, port, *, host_confirmed_hall_id, idle_address_zero):
        if (type(host_confirmed_hall_id) is not str or host_confirmed_hall_id not in MODELS
                or idle_address_zero is not True):
            raise ValueError("confirm an idle, address-zero Harvard unit")
        if (not finite_timeout(getattr(port, "timeout", None))
                or not finite_timeout(getattr(port, "write_timeout", None))
                or getattr(port, "xonxoff", None) is not False):
            raise ValueError("require finite timeouts and software flow control off")
        self.hall_id = host_confirmed_hall_id
        self._port = port

    def _take(self):
        port, self._port = self._port, None
        if port is None:
            raise ProtocolError("identity session spent")
        return port


def _exchange(port, *, long_form):
    command = b"version\r" if long_form else b"ver\r"
    try:
        if port.in_waiting != 0:
            raise ProtocolError("unread serial input")
        sent = port.write(command)
        if type(sent) is not int or sent != len(command):
            raise ProtocolError("incomplete serial write")
        frame = port.read_until(_END, size=192)
        if type(frame) is not bytes or len(frame) > 192 or port.in_waiting != 0:
            raise ProtocolError("unexpected serial data")
        if not frame:
            raise TransportTimeout("no version response")
        return frame
    except (TransportTimeout, ProtocolError):
        raise
    except TimeoutError:
        raise TransportTimeout("version request timed out") from None
    except Exception:
        raise ProtocolError("version exchange failed") from None


def read_status(session, *, hall_id, expected_serial):
    """Match the short model token and compare both firmware fields and the serial label."""
    if (type(session) is not Session or type(hall_id) is not str
            or hall_id not in MODELS or hall_id != session.hall_id
            or type(expected_serial) is not str or not re.fullmatch(r"C[0-9]{6}", expected_serial)
            or expected_serial == "C000000"):
        raise ValueError("require a matching Harvard session and independent serial")
    port = session._take()
    short = _SHORT[hall_id].fullmatch(_exchange(port, long_form=False))
    if short is None:
        raise ProtocolError("unexpected model, firmware format or prompt")
    full = _FULL.fullmatch(_exchange(port, long_form=True))
    if full is None or full[1] != short[1] or full[2] != expected_serial.encode("ascii"):
        raise ProtocolError("inconsistent identity or malformed version response")
    return {"hall_id": hall_id, "firmware": short[1].decode("ascii"), "serial_match": True,
            "readback": "version_and_serial", "hardware_verified": False}
