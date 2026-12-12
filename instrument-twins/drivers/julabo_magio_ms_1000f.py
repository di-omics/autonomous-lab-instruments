"""Read the MAGIO MS-1000F actual temperature and its configured unit."""

import math
import re

from core import ProtocolError


_ACTUAL_TEMPERATURE = b"IN_PV_00"
_TEMPERATURE_UNIT = b"IN_SP_11"
_FRAME_END = b"\r\n"
_UNIT = {b"0": "C", b"1": "F"}
_NUMBER = re.compile(rb"[+-]?[0-9]{1,3}(?:\.[0-9]+)?")


class Backend:
    """Use a dedicated, synchronized RS232 transport for both queries."""

    def __init__(self, transport, timeout=1.0):
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("timeout must be finite and positive")
        self.transport = transport
        self.timeout = timeout
        self.synchronized = True

    def _query(self, command):
        self.transport.reset_input()
        self.transport.write(command + b"\r")
        frame = self.transport.read_until(_FRAME_END, self.timeout)
        if not isinstance(frame, bytes) or not frame.endswith(_FRAME_END) or len(frame) > 32:
            raise ProtocolError("invalid MAGIO MS-1000F reply framing")
        return frame[:-len(_FRAME_END)].strip(b" ")

    def temperature(self):
        """Return the actual temperature in the unit reported by the device."""
        if not self.synchronized:
            raise ProtocolError("a failed read requires a fresh synchronized MAGIO transport")
        # The numeric replies carry no request ID. A late reply could look valid
        # for a different query, so an incomplete exchange invalidates this link.
        self.synchronized = False
        unit = _UNIT.get(self._query(_TEMPERATURE_UNIT))
        if unit is None:
            raise ProtocolError("invalid MAGIO MS-1000F temperature unit")
        temperature = self._query(_ACTUAL_TEMPERATURE)
        if not _NUMBER.fullmatch(temperature):
            raise ProtocolError("invalid MAGIO MS-1000F actual temperature")
        self.synchronized = True
        return {"value": float(temperature), "unit": unit}
