"""Passive LPX 220 ready-bit observation on a dedicated pair of serial mirrors."""

from time import monotonic

from core import ProtocolError
from .device_metadata import Route
from ._serial_mirrors import MirrorPair

MODEL = "liconic-licotel-lpx"
_SOURCE = "https://www.liconic.com/support/manuals.php"
_REQUEST = b"RD 1915\r"
_STATES = {b"0\r\n": False, b"1\r\n": True}


class Tap:
    """One already-isolated observation window. No reads from the controller's own line."""

    def __init__(self, request_mirror, reply_mirror, *, host_confirmed_hall_id, variant, expected_ports,
                 framing_verified, isolated_pair):
        if (type(host_confirmed_hall_id) is not str or host_confirmed_hall_id != MODEL
                or type(variant) is not str or variant != "LPX 220"
                or framing_verified is not True):
            raise ValueError("require the LPX 220 framing profile")
        self._pair = MirrorPair(request_mirror, reply_mirror, expected_ports=expected_ports,
                                isolated_pair=isolated_pair)

    def _observe(self):
        frame = self._pair.observe(_REQUEST, 3, monotonic)
        if frame not in _STATES:
            raise ProtocolError("unrecognized LPX exchange")
        return _STATES[frame]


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
