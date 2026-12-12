"""Read the Temperature Module GEN2 temperature from its Opentrons USB protocol."""

import math
import re

from core import ProtocolError


QUERY = b"M105 \r\n\r\n"
ACK = b"ok\r\nok\r\n"
_NUMBER = rb"-?\d{1,3}(?:\.\d{1,3})?"
_READING = re.compile(rb"T:(none|" + _NUMBER + rb") C:(" + _NUMBER + rb")\r\n")


class Backend:
    """Read one fresh temperature and target from a dedicated transport."""

    def __init__(self, transport, timeout=1.0):
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("timeout must be finite and positive")
        self.transport = transport
        self.timeout = timeout
        self.synchronized = True

    def temperature(self):
        if not self.synchronized:
            raise ProtocolError("a failed read requires a fresh synchronized TempDeck connection")
        # The reply has no request ID. A reply arriving after timeout is ambiguous.
        self.synchronized = False
        self.transport.reset_input()
        self.transport.write(QUERY)
        frame = self.transport.read_until(ACK, self.timeout)
        if not isinstance(frame, bytes) or not frame.endswith(ACK):
            raise ProtocolError("incomplete TempDeck acknowledgement")
        match = _READING.fullmatch(frame[:-len(ACK)])
        if match is None:
            raise ProtocolError("invalid TempDeck temperature reply")
        current = float(match[2])
        target = None if match[1] == b"none" else float(match[1])
        if current < -273.15 or (target is not None and target < -273.15):
            raise ProtocolError("physically invalid TempDeck temperature")
        self.synchronized = True
        return {"current_c": current, "target_c": target}
