"""One on-demand weighing read from an Entris II configured for SBI grams."""

import math
import re

from core import DeviceError, ProtocolError


_PRINT = b"\x1bP\r\n"
_END = b"\r\n"
_WEIGHT = re.compile(rb"([+ -]) +([0-9]+(?:\.[0-9]+)?) g  \r\n")
_STATUS = re.compile(rb"(?:Stat +)?(High|Low|Cal\. Ext\.|(?:APP|DIS|PRT)\.ERR|ERR +[0-9]+)", re.IGNORECASE)


def _grams(frame):
    if not isinstance(frame, bytes) or len(frame) not in (16, 22) or not frame.endswith(_END):
        raise ProtocolError("unexpected Entris II SBI frame length or terminator")
    status = _STATUS.fullmatch(frame[:-len(_END)].strip(b" "))
    if status:
        raise DeviceError(status[1].decode("ascii"), "Entris II did not report a weight")

    if len(frame) == 22:
        if frame[:6] != b"N     ":
            raise ProtocolError("expected an Entris II net-weight record")
        frame = frame[6:]

    match = _WEIGHT.fullmatch(frame)
    if match is None:
        raise ProtocolError("expected an Entris II numeric weight in grams")
    signed_digits = match[1].strip() + match[2]
    return float(signed_digits)


class Backend:
    """Use a dedicated connection in on-demand, after-stability SBI mode."""

    def __init__(self, transport, timeout=2.0):
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("timeout must be finite and positive")
        self.transport = transport
        self.timeout = timeout
        self.synchronized = True

    def weight(self):
        """Read one net weight in grams from the configured balance."""
        if not self.synchronized:
            raise ProtocolError("failed Entris II exchange requires a fresh synchronized connection")
        # The response has no request identifier, so do not issue another query
        # after a failure that could leave a delayed weight frame on the link.
        self.synchronized = False
        self.transport.reset_input()
        self.transport.write(_PRINT)
        grams = _grams(self.transport.read_until(_END, self.timeout))
        self.synchronized = True
        return {"grams": grams}
