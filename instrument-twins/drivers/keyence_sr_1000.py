"""Read the KEYENCE SR-1000 firmware version over its ASCII command channel."""

import math
import re

from core import DeviceError, ProtocolError


FRAMING = {
    "cr": (b"", b"\r", b"\r"),
    "crlf": (b"", b"\r\n", b"\r"),
    "stx_etx": (b"\x02", b"\x03", b"\x03"),
}
_VERSION = re.compile(rb"OK,KEYENCE,SR-1000,([\x20-\x2b\x2d-\x7e]{1,64})")
_ERROR = re.compile(rb"ER,KEYENCE,([0-9]{2})")


class Backend:
    """Use a dedicated, synchronized transport in the selected single-reader framing."""

    def __init__(self, transport, timeout=1.0, *, framing="cr"):
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("timeout must be finite and positive")
        if framing not in FRAMING:
            raise ValueError("unknown SR-1000 framing")
        self.transport = transport
        self.timeout = timeout
        self._prefix, self._request_end, self._reply_end = FRAMING[framing]
        self._synchronized = True

    def firmware_version(self):
        """Return the exact version string reported by the reader."""
        if not self._synchronized:
            raise ProtocolError("open a fresh connection after a failed SR-1000 exchange")
        # Identical queries have no sequence number. A delayed response cannot
        # safely be attributed to another query on the same connection.
        self._synchronized = False
        self.transport.reset_input()
        self.transport.write(self._prefix + b"KEYENCE" + self._request_end)
        frame = self.transport.read_until(self._reply_end, self.timeout)
        if (not isinstance(frame, bytes) or not frame.startswith(self._prefix)
                or not frame.endswith(self._reply_end)):
            raise ProtocolError("invalid SR-1000 reply framing")
        payload = frame[len(self._prefix):-len(self._reply_end)]
        error = _ERROR.fullmatch(payload)
        if error is not None:
            self._synchronized = True
            raise DeviceError(error[1].decode("ascii"), "SR-1000 rejected the version query")
        version = _VERSION.fullmatch(payload)
        if version is None or not version[1].strip():
            raise ProtocolError("invalid SR-1000 version reply")
        self._synchronized = True
        return version[1].decode("ascii")
