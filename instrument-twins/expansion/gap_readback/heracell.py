"""Thermo Scientific Heracell VIOS 160i/250i. Inverted-XOR protocol, 2015 manual."""

import math
import re
from functools import reduce
from operator import xor

from core.errors import DeviceError, ProtocolError, TransportTimeout

# The sole request reads parameter 2010. It has an empty payload and CR framing.
REQUEST = b"?:2010:00::c3\r"
VALUE = rb"([+-][0-9]{3}\.[0-9]{2})"
TEMPERATURES = re.compile(rb"!:2010:17:" + b";".join([VALUE] * 3) + rb":")
ERROR = re.compile(rb"!:2010:02:(\?[0-3]):")


def parse_temperatures(frame):
    """Validate the address, declared length, formatting and checksum."""
    if not isinstance(frame, bytes) or not re.fullmatch(rb"[^\r\n]+:[0-9a-f]{2}\r", frame):
        raise ProtocolError("Malformed Heracell temperature reply")
    body = frame[:-3]  # Includes the final colon covered by the checksum.
    if int(frame[-3:-1], 16) != reduce(xor, body, 0xff):
        raise ProtocolError("Invalid Heracell reply checksum")
    error = ERROR.fullmatch(body)
    if error:
        raise DeviceError(error[1].decode("ascii"), "Heracell rejected the temperature query")
    values = TEMPERATURES.fullmatch(body)
    if not values:
        raise ProtocolError("Unexpected Heracell address, payload length or temperature values")
    return dict(zip(("setpoint_c", "actual_c", "device_reference_c"), map(float, values.groups())))


class Backend:
    """Use an already opened, dedicated pySerial-compatible virtual COM port."""

    def __init__(self, port):
        for timeout in (port.timeout, port.write_timeout):
            if not isinstance(timeout, (int, float)) or not math.isfinite(timeout) or timeout <= 0:
                raise ValueError("Configure finite positive read and write timeouts")
        self.port = port
        self.synchronized = True

    def temperatures(self):
        """Read one temperature telegram. A failed exchange requires resynchronization."""
        if not self.synchronized:
            raise ProtocolError("Resynchronize the connection after the previous failed query")
        self.synchronized = False
        if self.port.in_waiting:
            raise ProtocolError("Unexpected pending bytes on the Heracell connection")
        if self.port.write(REQUEST) != len(REQUEST):
            raise ProtocolError("Incomplete Heracell query transmission")
        # Longest valid response has 37 bytes including CR.
        reply = self.port.read_until(expected=b"\r", size=37)
        if not reply.endswith(b"\r"):
            raise TransportTimeout("No complete Heracell temperature reply")
        values = parse_temperatures(reply)
        self.synchronized = True
        return values
