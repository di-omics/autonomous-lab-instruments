"""Optional Quantos Q2 front-panel diagnostic using an exact host reference."""

import re
from threading import Lock

from core import ProtocolError, TransportTimeout
from .device_metadata import Route
from .sbi_weight import finite_timeout

KEY = "mettler-toledo-quantos"
_SOURCE = ("https://github.com/cooper-group-uol-robotics/mettler_toledo_quantos_q2/blob/"
           "a64e76944c88f6605233d568a1509146fe5bbeed/mettler_toledo_quantos_q2_driver/src/"
           "mettler_toledo_quantos_q2_driver/quantos_serial_driver.py#L70-L79")
_QUERY = b"QRD 2 3 7\r\n"


def _idle(line):
    queued = line.in_waiting
    return (line.is_open is True and line.baudrate == 9600 and line.bytesize == 8
            and line.parity == "N" and line.stopbits == 1 and line.xonxoff is True
            and line.rtscts is False and line.dsrdtr is False and type(queued) is int and queued == 0
            and finite_timeout(line.timeout) and finite_timeout(line.write_timeout))


class Panel:
    """One already synchronized host port, exclusive to a confirmed Q2."""

    def __init__(self, line, *, host_model, exclusive_idle_port):
        if type(host_model) is not str or host_model != "Quantos Q2" or exclusive_idle_port is not True:
            raise ValueError("confirm the Quantos Q2 panel and a dedicated, idle line")
        self._line, self._lock = line, Lock()

    def _one(self):
        with self._lock:
            line, self._line = self._line, None
        if line is None:
            raise ProtocolError("Q2 session unavailable")
        try:
            if not _idle(line):
                raise ProtocolError("need a bounded, synchronized Q2 port")
            size = line.write(_QUERY)
            if type(size) is not int or size != len(_QUERY):
                raise ProtocolError("incomplete Q2 diagnostic query")
            received = line.read_until(b"\r\n", size=64)
            if not _idle(line):
                raise ProtocolError("ambiguous Q2 reply")
        except (TimeoutError, TransportTimeout):
            raise TransportTimeout("Q2 diagnostic timed out") from None
        except ProtocolError:
            raise
        except Exception:
            raise ProtocolError("Q2 diagnostic unavailable") from None
        if type(received) is bytes and not received:
            raise TransportTimeout("Q2 diagnostic missing")
        return received


def read_panel(panel, *, hall_id, host_confirmed_hall_id, approved_response, expected_token):
    """Require an independently confirmed good frame. No decoding of door position."""
    # Upstream keeps the fourth integer and returns 99 on parse failure. Only
    # compare a strict subset with a full, previously captured reference line.
    if (type(panel) is not Panel or type(hall_id) is not str or hall_id != KEY
            or type(host_confirmed_hall_id) is not str or host_confirmed_hall_id != KEY
            or type(expected_token) is not int or not 0 <= expected_token < 99
            or type(approved_response) is not bytes
            or not re.fullmatch(rb"QRD 2 3 7 (?:A )?(?:0|[1-9][0-9]?)\r\n", approved_response)
            or int(approved_response.split()[-1]) != expected_token):
        raise ValueError("a Q2 inventory record and independent exact panel reference are required")
    received = panel._one()
    if type(received) is not bytes or received != approved_response:
        raise ProtocolError("unrecognized Q2 panel report")
    return dict(hall_id=KEY, identity_source="host", hardware_verified=False,
                panel_reference_match=True, component="Q2_front_panel")


ROUTES = {
    KEY: Route("serial_readback", read_panel,
               "Quantos Q2 only. Match one front-door report to a host-approved frame. No position inference.",
               _SOURCE, "Require the exact Q2 controller, port and an independently captured successful reply. "
               "The QB1 reference does not establish Q2 compatibility."),
}
