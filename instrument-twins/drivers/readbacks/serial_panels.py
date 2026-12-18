"""Bounded identity and status reads on existing isolated, idle pySerial lines."""

import re
from threading import Lock

from core import ProtocolError, TransportTimeout
from ._identifiers import identified
from .device_metadata import Route
from .sbi_weight import finite_timeout

HEI = "heidolph-hei-vap-ultimate-control"
SIGMA = "sigma-laborzentrifugen-4-5krl"
_RATES = {HEI: 115200, SIGMA: 9600}
_HEI_SOURCE = ("https://heidolph.com/Documents/Operation%20manuals/rotary%20evaporator/"
               "Operation-Manual-Rotary%20Evaporator-Hei-VAP-Expert-Ultimate-Control.pdf#page=117")
_SIGMA_SOURCE = "https://www.pragolab.cz/documents/BA_4-5KRL_IVD_0703302_2017-11_1-9_en.pdf#page=86"


def _usable(line, key):
    queued = line.in_waiting
    return (line.is_open is True and type(queued) is int and queued == 0
            and line.baudrate == _RATES[key] and line.bytesize == 8 and line.parity == "N"
            and line.stopbits == 1 and line.xonxoff is False and line.rtscts is False and line.dsrdtr is False
            and finite_timeout(line.timeout) and finite_timeout(line.write_timeout))


class Session:
    """One query, including on failure. No syncing, line configuration or control mode changes."""

    def __init__(self, line, *, host_confirmed_hall_id, idle_and_exclusive, no_active_watchdog):
        if (type(host_confirmed_hall_id) is not str or host_confirmed_hall_id not in _RATES
                or idle_and_exclusive is not True or no_active_watchdog is not True):
            raise ValueError("confirm the exact model, dedicated idle diagnostic session and inactive watchdog")
        self._line = line
        self._model = host_confirmed_hall_id
        self._lock = Lock()

    def _once(self, key, hall_id, host_id):
        if (type(hall_id) is not str or type(host_id) is not str
                or not self._model == key == hall_id == host_id):
            raise ValueError("host model does not match the bound serial session")
        request = b"IDENT\r\n" if key == HEI else b"status\r\n"
        end = b"\r\n" if key == HEI else b">"
        with self._lock:
            line, self._line = self._line, None
        if line is None:
            raise ProtocolError("serial session unavailable")
        try:
            if not _usable(line, key):
                raise ProtocolError("need a bounded idle host line with no pending bytes")
            sent = line.write(request)
            if type(sent) is not int or sent != len(request):
                raise ProtocolError("short diagnostic write")
            answer = line.read_until(end, size=256 if key == HEI else 10)
            if not _usable(line, key):
                raise ProtocolError("line changed or has trailing data")
        except (TimeoutError, TransportTimeout):
            raise TransportTimeout("serial diagnostic timed out") from None
        except ProtocolError:
            raise
        except Exception:
            raise ProtocolError("serial diagnostic unavailable") from None
        if type(answer) is not bytes:
            raise ProtocolError("expected binary reply")
        if not answer:
            raise TransportTimeout("empty diagnostic reply")
        return answer


def _label(value):
    return (type(value) is str and identified(value)
            and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_ ./+-]{0,47}", value)
            and bool(value.strip("0 -./_+")))


def _revision(value):
    return _label(value) and any(c.isdigit() for c in value)


def read_hei(session, *, hall_id, host_confirmed_hall_id, expected_variant, expected_serial,
             expected_software, expected_hardware, manual_edition):
    """Match the four host-provisioned fields without exposing the microcontroller serial."""
    if (type(manual_edition) is not str or manual_edition not in ("86-3", "86-4")
            or type(session) is not Session or not _label(expected_variant) or not _label(expected_serial)
            or not _revision(expected_software) or not _revision(expected_hardware)):
        raise ValueError("require a verified variant, controller label and both approved revisions")
    answer = session._once(HEI, hall_id, host_confirmed_hall_id)
    # The two manuals differ. Pin one syntax before I/O, never retry under another.
    sw, hw = ("SW", "HW") if manual_edition == "86-4" else ("sw", "hw")
    expected = (f"Hei-VAP, {sw}({expected_software}), "
                f"{hw}({expected_variant};{expected_hardware};{expected_serial})\r\n")
    if answer != expected.encode("ascii"):
        raise ProtocolError("unrecognized Hei-VAP identity or revision")
    return dict(hall_id=HEI, identity_source="host_and_controller", serial_match=True,
                software_version=expected_software, hardware_version=expected_hardware,
                hardware_verified=False)


def read_sigma(session, *, hall_id, host_confirmed_hall_id):
    """Only the four decimal status tokens with the complete default Spincontrol prompt."""
    if type(session) is not Session:
        raise ValueError("need an isolated Sigma session")
    reply = session._once(SIGMA, hall_id, host_confirmed_hall_id)
    match = re.fullmatch(rb"([0-3])\r\nSIGMA>", reply)
    if not match:
        raise ProtocolError("unexpected Sigma status or prompt")
    return dict(hall_id=SIGMA, identity_source="host", reported_status=match[1].decode("ascii"),
                hardware_verified=False)


ROUTES = {
    HEI: Route("serial_readback", read_hei,
               "Hei-VAP Ultimate Control. Compare IDENT with the host-pinned variant, board serial and revisions.",
               _HEI_SOURCE, "Check the host's exact variant and line, idle control state, field spelling and controller label."),
    SIGMA: Route("serial_readback", read_sigma,
                 "Sigma 4-5KRL. One Spincontrol status code on an idle host-bound line with the default prompt.",
                 _SIGMA_SOURCE, "Confirm model separately, no echo, the exact prompt and the code against the local display."),
}
