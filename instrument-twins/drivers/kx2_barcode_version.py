"""Read firmware from the independently connected PAA KX2 barcode reader."""

import math

from core import ProtocolError


VERSION_QUERY = b"\x1bZ1\r\n"


def parse_version(frame):
    """Decode a nonempty, printable ASCII version from a CR-terminated reply."""
    if not frame.endswith(b"\r"):
        raise ProtocolError("missing CR terminator in KX2 firmware reply")
    payload = frame[:-1].lstrip(b"\x1b\n").rstrip()
    if not payload or any(byte < 32 or byte > 126 for byte in payload):
        raise ProtocolError("empty or invalid KX2 firmware reply")
    return payload.decode("ascii")


class Backend:
    """One outstanding request on a dedicated, synchronized serial transport."""

    def __init__(self, transport, timeout=5.0):
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("timeout must be finite and positive")
        self.transport = transport
        self.timeout = timeout
        self.synchronized = True

    def request_software_version(self):
        if not self.synchronized:
            raise ProtocolError("open a fresh synchronized transport after a failed KX2 firmware read")
        self.synchronized = False
        self.transport.reset_input()
        self.transport.write(VERSION_QUERY)
        version = parse_version(self.transport.read_until(b"\r", self.timeout))
        self.synchronized = True
        return version
