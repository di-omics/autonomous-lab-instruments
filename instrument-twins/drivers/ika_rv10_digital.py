"""Read actual rotation speed on an IKA RV 10 digital V-C."""

import math
import re

from core import ProtocolError


MODEL = "RV 10 digital V-C"
SPEED_QUERY = b"IN_PV_4 \r \n"
_SPEED_REPLY = re.compile(rb" *([0-9]{1,3}(?:\.[0-9]{1,3})?)(?: +4)? *\r ?\n")


class Backend:
    """Read from a dedicated RS 232 connection to an operator-confirmed model."""

    def __init__(self, transport, *, model, timeout=1.0):
        if model != MODEL:
            raise ValueError(f"this driver requires an operator-confirmed IKA {MODEL}")
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("timeout must be finite and positive")
        self.transport = transport
        self.timeout = timeout
        self.synchronized = True

    def speed(self):
        """Read the actual rotation speed in RPM."""
        if not self.synchronized:
            raise ProtocolError("restore a synchronized RV 10 digital connection before reading again")
        # A late, untagged reply could otherwise be mistaken for the next result.
        self.synchronized = False
        self.transport.reset_input()
        self.transport.write(SPEED_QUERY)
        frame = self.transport.read_until(b"\n", self.timeout)
        match = _SPEED_REPLY.fullmatch(frame) if isinstance(frame, bytes) and len(frame) <= 80 else None
        if match is None:
            raise ProtocolError("invalid RV 10 digital speed reply")
        rpm = float(match[1])
        if rpm > 280:
            raise ProtocolError("RV 10 digital speed exceeds the documented 280 RPM range")
        self.synchronized = True
        return {"rpm": rpm}
