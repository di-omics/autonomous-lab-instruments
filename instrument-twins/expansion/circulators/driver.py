"""Read one CORIO CD process value on a dedicated single-owner byte transport."""

import math
import re

from core import ProtocolError, TransportTimeout


class Backend:
    """Read-only adapter. The caller owns the connection and instrument selection."""

    def __init__(self, transport, timeout=1.0):
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("timeout must be finite and positive")
        self.transport = transport
        self.timeout = timeout
        self.synchronized = True

    def temperature(self):
        """Read the actual bath temperature using JULABO's IN_PV_00 query."""
        if not self.synchronized:
            raise ProtocolError("a failed exchange requires a fresh synchronized transport")
        # A late numeric reply cannot be assigned to a later request.
        self.synchronized = False
        self.transport.reset_input()
        self.transport.write(b"IN_PV_00\r")
        frame = self.transport.read_until(b"\r\n", self.timeout)
        if not re.fullmatch(rb" *[+-]?[0-9]{1,3}(?:\.[0-9]+)? *\r\n", frame):
            raise ProtocolError("invalid CORIO CD temperature reply")
        self.synchronized = True
        return float(frame)


class VirtualComTransport:
    """Adapt an already open pySerial virtual COM port with finite write timeout."""

    def __init__(self, port):
        if port.write_timeout is None or not math.isfinite(port.write_timeout) or port.write_timeout <= 0:
            raise ValueError("configure a finite positive serial write timeout")
        self.port = port

    def reset_input(self):
        if self.port.in_waiting:
            raise ProtocolError("unsolicited serial data; check unit and resynchronize")

    def write(self, data):
        if self.port.write(data) != len(data):
            raise ProtocolError("incomplete serial query")

    def read_until(self, terminator, timeout):
        initial_timeout = self.port.timeout
        try:
            self.port.timeout = timeout
            frame = self.port.read_until(expected=terminator, size=32)
        finally:
            self.port.timeout = initial_timeout
        if not frame.endswith(terminator):
            raise TransportTimeout("incomplete CORIO CD readback")
        return frame
