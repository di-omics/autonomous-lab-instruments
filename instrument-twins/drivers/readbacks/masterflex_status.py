"""One status frame on a host-confirmed, receive-only copy of the pump reply line."""

import re
from threading import Lock

from core import ProtocolError, TransportTimeout
from .device_metadata import Route
from .sbi_weight import finite_timeout

PUMP = "cole-parmer-masterflex-l-s-07551-20"
_SOURCE = ("https://digitalassets.avantorsciences.com/adaptivemedia/rendition?clid=SAPDAM&id=96f77d95c596c834cd13089152d5000fd537c71c"
           "&prid=original&vid=a3b7e383adbe817de98c9fd76fd7213d1c0e88f8#page=47")
_FRAME = re.compile(rb"\x02P([0-9]{2})I([01])([01])([01])([1-7])([0-5])\r")
_STATES = ("awaiting_instruction", "awaiting_start", "running", "local_stop",
           "feedback_missing", "overload", "excess_feedback")


class Monitor:
    """A dedicated mirror must not consume bytes from the controller's own port."""

    def __init__(self, port, *, host_confirmed_hall_id, receive_only_mirror, address):
        if (type(host_confirmed_hall_id) is not str or host_confirmed_hall_id != PUMP
                or receive_only_mirror is not True or type(address) is not int or not 1 <= address <= 89):
            raise ValueError("confirm a 07551-20, its satellite address and a receive-only mirror")
        self._address = address
        self._port = port
        self._lock = Lock()

    def _once(self):
        with self._lock:
            port, self._port = self._port, None
        if port is None:
            raise ProtocolError("monitor already used")
        try:
            queued = port.in_waiting
            if (port.is_open is not True or not finite_timeout(port.timeout)
                    or port.xonxoff is not False or port.rtscts is not False or port.dsrdtr is not False
                    or type(queued) is not int or queued != 0):
                raise ProtocolError("need a clean, bounded passive mirror")
            frame = port.read(11)
            queued = port.in_waiting
            if port.is_open is not True or type(queued) is not int or queued != 0:
                raise ProtocolError("ambiguous status stream")
        except ProtocolError:
            raise
        except (TimeoutError, TransportTimeout):
            raise TransportTimeout("status observation timed out") from None
        except Exception:
            raise ProtocolError("status observation failed") from None
        if frame == b"":
            raise TransportTimeout("no status observation")
        match = _FRAME.fullmatch(frame) if type(frame) is bytes else None
        if not match or int(match[1]) != self._address or match[6] != b"0":
            raise ProtocolError("wrong, malformed or communication-fault status")
        return dict(remote=match[2] == b"1", auxiliary_output=match[3] == b"1",
                    auxiliary_closed=match[4] == b"1", reported_state=_STATES[int(match[5]) - 1])


def read_status(handle, *, hall_id):
    if type(hall_id) is not str or hall_id != PUMP or type(handle) is not Monitor:
        raise ValueError("expected the dedicated 07551-20 mirror")
    return dict(hall_id=PUMP, identity_source="host", hardware_verified=False,
                potentially_latched=True, **handle._once())


ROUTES = {
    PUMP: Route("serial_readback", read_status,
                "07551-20 only. Receive one addressed status on a passive mirror. Flags may be latched.",
                _SOURCE,
                "Compare the mirrored status to an independent controller record from this exact unit."),
}
