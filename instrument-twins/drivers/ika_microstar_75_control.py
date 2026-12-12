"""Read the actual RPM of an IKA MICROSTAR 7.5 control over virtual COM."""

import math
import re

from core import ProtocolError


SPEED_QUERY = b"IN_PV_4 \r \n"
_SPEED_REPLY = re.compile(rb" *([0-9]{1,4}(?:\.[0-9]+)?)(?: +4)? *\r ?\n")


class Backend:
    """Issue one documented read on a dedicated, synchronized connection."""

    def __init__(self, transport, timeout=1.0):
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("timeout must be finite and positive")
        self.transport = transport
        self.timeout = timeout
        self.synchronized = True

    def speed(self):
        """Return the observed motor speed in RPM."""
        if not self.synchronized:
            raise ProtocolError("a failed read requires a fresh synchronized MICROSTAR connection")
        # The reply has no transaction identifier. A late reply can look current.
        self.synchronized = False
        self.transport.reset_input()
        self.transport.write(SPEED_QUERY)
        frame = self.transport.read_until(b"\n", self.timeout)
        if not isinstance(frame, bytes) or len(frame) > 80:
            raise ProtocolError("invalid MICROSTAR speed reply framing")
        match = _SPEED_REPLY.fullmatch(frame)
        if match is None:
            raise ProtocolError("invalid MICROSTAR speed reply")
        rpm = float(match[1])
        # Include the stated ±1% measurement deviation at the nominal 2,000 RPM limit.
        if rpm > 2020:
            raise ProtocolError("MICROSTAR speed outside the instrument's measurement range")
        self.synchronized = True
        return {"rpm": rpm}
