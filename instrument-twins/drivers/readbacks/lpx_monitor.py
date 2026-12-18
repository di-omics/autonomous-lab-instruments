"""Passive LPX 220 ready-bit observation on a dedicated pair of serial mirrors."""

from threading import Lock
from time import monotonic

from core import ProtocolError, TransportTimeout
from .device_metadata import Route
from .sbi_weight import finite_timeout

MODEL = "liconic-licotel-lpx"
_SOURCE = "https://www.liconic.com/support/manuals.php"
_REQUEST = b"RD 1915\r"
_STATES = {b"0\r\n": False, b"1\r\n": True}


def _check(stream, expected, empty=True):
    count = stream.in_waiting
    if (type(stream.port) is not str or stream.port != expected or stream.is_open is not True
            or not finite_timeout(stream.timeout) or stream.timeout > 2
            or stream.xonxoff is not False or stream.rtscts is not False or stream.dsrdtr is not False
            or type(count) is not int or count < 0 or (empty and count != 0)):
        raise ValueError


class Tap:
    """One already-isolated observation window. No reads from the controller's own line."""

    def __init__(self, request_mirror, reply_mirror, *, host_confirmed_hall_id, variant, expected_ports,
                 framing_verified, isolated_pair):
        if (type(host_confirmed_hall_id) is not str or host_confirmed_hall_id != MODEL
                or type(variant) is not str or variant != "LPX 220"
                or isolated_pair is not True or framing_verified is not True
                or type(expected_ports) is not tuple or len(expected_ports) != 2
                or any(type(p) is not str or not p or p.strip() != p or not p.isprintable()
                       or len(p) > 192 for p in expected_ports)
                or expected_ports[0].casefold() == expected_ports[1].casefold()
                or request_mirror is reply_mirror):
            raise ValueError("require two distinct read-only mirrors and the LPX 220 framing profile")
        self._streams = request_mirror, reply_mirror
        self._expected = expected_ports
        self._lock = Lock()

    def _observe(self):
        with self._lock:
            pair, self._streams = self._streams, None
        if pair is None:
            raise ProtocolError("LPX observation already consumed")
        request, reply = pair
        try:
            for stream, name in zip(pair, self._expected):
                _check(stream, name)
            start = monotonic()
            raw = request.read(len(_REQUEST))
            if type(raw) is bytes and not raw:
                raise TransportTimeout()
            if type(raw) is not bytes or raw != _REQUEST:
                raise ValueError
            _check(request, self._expected[0])
            _check(reply, self._expected[1], empty=False)
            # Reserve one byte more than the supported reply to detect a trailing frame.
            frame = reply.read(4)
            for stream, name in zip(pair, self._expected):
                _check(stream, name)
            if not 0 <= monotonic() - start <= 4.0 or (type(frame) is bytes and not frame):
                raise TransportTimeout()
            if type(frame) is not bytes or frame not in _STATES:
                raise ValueError
            return _STATES[frame]
        except (TimeoutError, TransportTimeout):
            raise TransportTimeout("no timely LPX reply") from None
        except Exception:
            raise ProtocolError("unrecognized or ambiguous LPX exchange") from None


def read_flag(handle, *, hall_id):
    if type(hall_id) is not str or hall_id != MODEL or type(handle) is not Tap:
        raise ValueError("expected the LPX 220 mirror")
    return dict(hall_id=hall_id, controller_bit=handle._observe(), variant="LPX 220",
                identity_source="host", hardware_verified=False)


ROUTES = {
    MODEL: Route("serial_readback", read_flag,
                 "LPX 220 only. Observe the reported controller bit on two isolated receive-only mirrors. "
                 "The carousel may be rotating with the bit set.",
                 _SOURCE, "Independently check the LPX 220 interface edition, wire framing, mirror pairing "
                 "and controller display. No movement, secure-placement or readiness inference."),
}
