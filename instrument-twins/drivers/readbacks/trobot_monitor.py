"""Read-only tap on a dedicated copy of the TRobot's INFO reply line. No writes."""

from threading import Lock
import re

from core import ProtocolError, TransportTimeout
from .device_metadata import Route
from .sbi_weight import finite_timeout

MODEL = "analytik-jena-biometra-trobot"
_SOURCE = "https://www.labrepco.com/wp-content/uploads/2018/09/User_Manaul_for_TRobot_Thermal_Cycler_1342472994.pdf#page=51"
_SOFTWARE = r"(?!00\.00tr)[0-9]{2}\.[0-9]{2}tr"
_PROTOCOL = r"(?!00\.00\.00\.00)[0-9]{2}(?:\.[0-9]{2}){3}"
_FRAME = re.compile(rb"A 'Biometra'\rB 'TRobot(?:    )?'\rC '([0-9]{2}\.[0-9]{2}tr)'\r"
                    rb"D '([0-9]{7})'\rE '([0-9]{2}(?:\.[0-9]{2}){3})'\r")


def _idle(port):
    queued = port.in_waiting
    return (port.is_open is True and type(queued) is int and queued == 0
            and finite_timeout(port.timeout) and port.timeout <= 5
            and port.xonxoff is False and port.rtscts is False and port.dsrdtr is False)


class Mirror:
    """Consume one short-form report from an existing, isolated receive-only feed."""

    def __init__(self, port, *, host_confirmed_hall_id, receive_only, info_window_confirmed):
        if (type(host_confirmed_hall_id) is not str or host_confirmed_hall_id != MODEL
                or receive_only is not True or info_window_confirmed is not True):
            raise ValueError("confirm the legacy TRobot, mirrored reply line and fresh INFO window")
        self._port = port
        self._lock = Lock()

    def _observe(self):
        with self._lock:
            port, self._port = self._port, None
        if port is None:
            raise ProtocolError("TRobot observation already consumed")
        try:
            if not _idle(port):
                raise ValueError
            # Longer than both documented report shapes. A whole bounded observation
            # window catches a trailing partial report without a second read.
            raw = port.read(96)
            if not _idle(port):
                raise ValueError
        except (TransportTimeout, TimeoutError):
            raise TransportTimeout("TRobot observation timeout") from None
        except Exception:
            raise ProtocolError("TRobot observation unavailable or ambiguous") from None
        if type(raw) is bytes and not raw:
            raise TransportTimeout("missing TRobot observation")
        match = _FRAME.fullmatch(raw) if type(raw) is bytes else None
        if match is None:
            raise ProtocolError("expected one complete TRobot INFO reply group")
        return tuple(v.decode("ascii") for v in match.groups())


def read_identity(handle, *, hall_id, expected_software, expected_software_serial, expected_protocol):
    if (type(handle) is not Mirror or type(hall_id) is not str or hall_id != MODEL
            or type(expected_software) is not str or not re.fullmatch(_SOFTWARE, expected_software)
            or type(expected_software_serial) is not str
            or not re.fullmatch(r"(?!0000000)[0-9]{7}", expected_software_serial)
            or type(expected_protocol) is not str or not re.fullmatch(_PROTOCOL, expected_protocol)):
        raise ValueError("confirm the exact TRobot software, software serial and protocol")
    actual = handle._observe()
    if actual != (expected_software, expected_software_serial, expected_protocol):
        raise ProtocolError("TRobot metadata disagree with the independent references")
    return dict(hall_id=hall_id, identity_source="mirrored_info", hardware_verified=False,
                software_serial_match=True, software_version=actual[0], api_version=actual[2])


ROUTES = {
    MODEL: Route("serial_readback", read_identity,
                 "TRobot 2009 INFO replies on a receive-only mirror. Compare type, software serial and versions.",
                 _SOURCE, "Verify the original unit, independent INFO context, wire padding and revisions. "
                 "A software serial cannot establish a chassis serial."),
}
