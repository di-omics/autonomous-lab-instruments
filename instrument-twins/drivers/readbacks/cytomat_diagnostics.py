"""Observe one mirrored 24 CXXX diagnostic response. Never transmit or acknowledge."""
from functools import reduce
from operator import xor
from threading import Lock

from core import ProtocolError, TransportTimeout
from .device_metadata import Route
from .sbi_weight import finite_timeout

HALL = "thermo-fisher-scientific-cytomat-24-c-series"
SOURCE = "https://apps.thermofisher.com/apps/lahr/LA_Online_Help_Resource/en-us/Content/Resources/Third-Party/Storage/UG%20Cytomat24C.pdf#page=52"


def _idle(port):
    waiting = port.in_waiting
    return (port.is_open is True and type(waiting) is int and waiting == 0
            and finite_timeout(port.timeout) and port.timeout <= 5
            and port.xonxoff is False and port.rtscts is False and port.dsrdtr is False)


class DiagnosticMirror:
    """One already-open receive-only feed, separate from any controller connection."""

    def __init__(self, port, *, host_confirmed_hall_id, isolated_receive_only, diagnostic_window):
        if (type(host_confirmed_hall_id) is not str or host_confirmed_hall_id != HALL
                or isolated_receive_only is not True or diagnostic_window is not True):
            raise ValueError("confirm the 24 CXXX diagnostic feed and one isolated observation window")
        self._port = port
        self._lock = Lock()

    def _observe(self):
        with self._lock:
            port, self._port = self._port, None
        if port is None:
            raise ProtocolError("diagnostic window already consumed")
        try:
            timeout = port.timeout
            if not _idle(port):
                raise ValueError
            # Request one more byte than an entire fixed-size response, so that
            # duplicates and trailing fragments cannot count as one observation.
            frame = port.read(15)
            if not _idle(port) or timeout != port.timeout:
                raise ValueError
        except (TransportTimeout, TimeoutError):
            raise TransportTimeout("diagnostic window timed out") from None
        except Exception:
            raise ProtocolError("ambiguous diagnostic window") from None
        if type(frame) is bytes and not frame:
            raise TransportTimeout("no observed diagnostic response")
        if (type(frame) is not bytes or len(frame) != 14 or frame[:2] != b"\x02\x9a"
                or frame[-1] != 3 or reduce(xor, frame[1:-2], 0xff) != frame[-2]):
            raise ProtocolError("invalid diagnostic frame")
        # Retain word order and bits. Do not assign fault meanings or a ready state.
        return tuple(int.from_bytes(frame[i:i + 2], "big") for i in range(2, 12, 2))


def read_diagnostic(handle, *, hall_id, expected_words):
    if (type(handle) is not DiagnosticMirror or type(hall_id) is not str or hall_id != HALL
            or type(expected_words) is not tuple or len(expected_words) != 5
            or not all(type(w) is int and 0 <= w < 65536 for w in expected_words)):
        raise ValueError("confirm five independent raw diagnostic words in report order")
    if handle._observe() != expected_words:
        raise ProtocolError("diagnostic words differ from reference")
    return dict(hall_id=HALL, identity_source="host", hardware_verified=False, error_frame_match=True,
                freshness_verified=False)


ROUTES = {
    HALL: Route("serial_readback", read_diagnostic,
                "Cytomat 24 CXXX only. Compare an isolated, receive-only diagnostic frame with five host words.",
                SOURCE, "Confirm the exact control unit and response framing from a host trace. "
                "This does not observe the plate shuttle or prove readiness."),
}
