"""Read the Metrohm 899 Coulometer's current status, per manual 8.899.8001EN §9.8."""

import re

from core import ProtocolError


# The manual gives 012-111 as an example. Preserve other numeric message IDs
# verbatim for the operator rather than interpreting an undocumented meaning.
_STATUS = re.compile(rb"(Ready|Busy|Hold|Cond);([0-9]+(?:-[0-9]+)*)\r\n")


def parse_status(frame):
    match = _STATUS.fullmatch(frame)
    if match is None:
        raise ProtocolError("invalid Metrohm 899 status frame")
    return {"state": match[1].decode("ascii"), "message": match[2].decode("ascii")}


class Backend:
    """Use a single-owner, synchronous byte transport with CR LF framing."""

    def __init__(self, transport, timeout=1.0):
        self.transport = transport
        self.timeout = timeout

    def get_status(self):
        self.transport.reset_input()
        self.transport.write(b"$D\r\n")
        return parse_status(self.transport.read_until(b"\r\n", self.timeout))
