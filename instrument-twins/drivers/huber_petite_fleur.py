"""Read the Huber Petite Fleur Pilot ONE's internal fluid temperature."""

import math
import re

from core import DeviceError, ProtocolError


QUERY = b"{M01****\r\n"
_REPLY = re.compile(rb"\{S01([0-9A-F]{4})\r\n")


def parse_temperature(frame):
    """Decode the standard PB vTI reply in degrees Celsius."""
    match = _REPLY.fullmatch(frame)
    if not match:
        raise ProtocolError("invalid Pilot ONE vTI response")
    value = bytes.fromhex(match[1].decode("ascii"))
    if value in (b"\x7f\xff", b"\xc5\x04"):
        raise DeviceError("temperature_unavailable", "Pilot ONE did not provide a vTI measurement")
    # Petite Fleur operates below 300 °C. This slice uses the signed format
    # and excludes the unsigned extension used by higher-temperature models.
    hundredths = int.from_bytes(value, "big", signed=True)
    if hundredths < -15111:
        raise ProtocolError("vTI response is outside the documented signed temperature range")
    return hundredths / 100


class Backend:
    """Read one variable at a time on a dedicated, single-owner connection."""

    def __init__(self, transport, timeout=1.0):
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("timeout must be finite and positive")
        self.transport = transport
        self.timeout = timeout
        self.synchronized = True

    def temperature(self):
        if not self.synchronized:
            raise ProtocolError("open a fresh connection after an incomplete or malformed vTI reply")
        self.synchronized = False
        self.transport.write(QUERY)
        frame = self.transport.read(len(QUERY), self.timeout)
        try:
            value = parse_temperature(frame)
        except DeviceError:
            self.synchronized = True
            raise
        self.synchronized = True
        return value
