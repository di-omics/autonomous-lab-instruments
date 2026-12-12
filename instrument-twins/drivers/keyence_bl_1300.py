"""Read the KEYENCE BL-1300 history counters over its ASCII command channel."""

import math
import re

from core import ProtocolError


FRAMING = {
    "cr": (b"", b"\r", b"\r"),
    "crlf": (b"", b"\r\n", b"\r"),
    "stx_etx": (b"\x02", b"\x03", b"\x03"),
}
COUNTERS = ("verification_ok", "verification_ng", "read_errors", "trigger_inputs")
MAX_COUNT = 65_535
_HISTORY = re.compile(rb"OK/NG/ERR/TIMING *= *([0-9]{1,5})/([0-9]{1,5})/([0-9]{1,5})/([0-9]{1,5})")


class Backend:
    """Use a dedicated, preconfigured BL-1300 command connection."""

    def __init__(self, transport, timeout=1.0, *, framing="cr"):
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("timeout must be finite and positive")
        if framing not in FRAMING:
            raise ValueError("unknown BL-1300 framing")
        self.transport = transport
        self.timeout = timeout
        self._prefix, self._request_end, self._reply_end = FRAMING[framing]
        self._synchronized = True

    def history(self):
        """Return the four counters since the reader last powered on or reset."""
        if not self._synchronized:
            raise ProtocolError("resynchronize the BL-1300 connection after a failed exchange")
        # The reply has no transaction ID. A late reply could otherwise be
        # mistaken for the result of a subsequent NUM request.
        self._synchronized = False
        self.transport.reset_input()
        self.transport.write(self._prefix + b"NUM" + self._request_end)
        frame = self.transport.read_until(self._reply_end, self.timeout)
        if (not isinstance(frame, bytes) or not frame.startswith(self._prefix)
                or not frame.endswith(self._reply_end)):
            raise ProtocolError("invalid BL-1300 reply framing")
        match = _HISTORY.fullmatch(frame[len(self._prefix):-len(self._reply_end)])
        if match is None:
            raise ProtocolError("invalid BL-1300 history reply")
        values = tuple(map(int, match.groups()))
        if any(value > MAX_COUNT for value in values):
            raise ProtocolError("BL-1300 history counter exceeds 65535")
        self._synchronized = True
        return dict(zip(COUNTERS, values))
