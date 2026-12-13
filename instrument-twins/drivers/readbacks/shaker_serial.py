"""Measured speed and temperature from two incubated shakers. No setpoint command exists here."""

from datetime import datetime, timezone
import re

from core import ProtocolError, TransportTimeout
from .sbi_weight import finite_timeout


INNOVA = "eppendorf-new-brunswick-innova-42"
MAXQ = "thermo-fisher-scientific-maxq-8000"
MODELS = {
    INNOVA: "Innova 42 / 42R report of measured values (RV) with character echo. Needs the port in Monitor or Slave mode.",
    MAXQ: "MaxQ 8000 time, speed and temperature line requested with XON. The maker documents no other query.",
}
_NUMBER = re.compile(rb" *(-?[0-9]{1,4}(?:\.[0-9]+)?) *")
_MAXQ_LINE = re.compile(rb"\x00([ 0-9]{3}\.[0-9]{2})([H ]?)  ([ 0-9]{3})RPM  ([ 0-9]{2}\.[0-9])C \n\r\x04")


class Session:
    """One exclusive, idle RS-232 port. The host sets the mode and speed on the shaker first."""

    def __init__(self, port, *, host_confirmed_hall_id):
        if type(host_confirmed_hall_id) is not str or host_confirmed_hall_id not in MODELS:
            raise ValueError("unsupported shaker")
        if not finite_timeout(getattr(port, "timeout", None)) or not finite_timeout(getattr(port, "write_timeout", None)):
            raise ValueError("open the port with finite read and write timeouts")
        if getattr(port, "xonxoff", None) is not False:
            raise ValueError("disable software flow control on the host port")
        self.hall_id = host_confirmed_hall_id
        self._port = port

    def _innova(self, port):
        # The shaker returns each character it accepts before it sends the report.
        for code in b"RV\r":
            sent = bytes([code])
            port.write(sent)
            echo = port.read(1)
            if echo == b"":
                raise TransportTimeout("no echo from the shaker")
            if echo != sent:
                raise ProtocolError("unexpected echo from the shaker")
        return port.read_until(b"\n")

    @staticmethod
    def _maxq(port):
        port.write(b"\x11")
        return port.read_until(b"\x04")

    def exchange(self):
        port, self._port = self._port, None
        if port is None:
            raise ProtocolError("spent shaker session")
        try:
            if port.in_waiting != 0:
                raise ProtocolError("unread bytes on the shaker port")
            frame = self._innova(port) if self.hall_id == INNOVA else self._maxq(port)
        except (ProtocolError, TransportTimeout):
            raise
        except TimeoutError as exc:
            raise TransportTimeout("shaker request timed out") from exc
        except Exception as exc:
            raise ProtocolError("shaker exchange failed") from exc
        if frame == b"":
            raise TransportTimeout("no shaker report")
        return frame


def _innova_values(frame):
    if type(frame) is not bytes or len(frame) > 256 or not frame.endswith(b"\r\n"):
        raise ProtocolError("incomplete Innova report")
    fields = frame[:-2].split(b"\t")
    if not 3 <= len(fields) <= 7:
        raise ProtocolError("unexpected number of Innova values")
    numbers = [_NUMBER.fullmatch(field) for field in fields[:3]]
    if not all(numbers):
        raise ProtocolError("invalid Innova value")
    return {"speed_rpm": float(numbers[0][1]), "temperature_c": float(numbers[1][1])}


def _maxq_values(frame):
    match = _MAXQ_LINE.fullmatch(frame) if type(frame) is bytes else None
    if match is None:
        raise ProtocolError("invalid MaxQ data line")
    try:
        timer, speed, temperature = (float(match[i].decode("ascii").strip()) for i in (1, 3, 4))
    except ValueError as exc:
        raise ProtocolError("blank MaxQ value") from exc
    return {"speed_rpm": speed, "temperature_c": temperature,
            # The manual does not say whether the last two digits are minutes or hundredths.
            "timer_field": f"{timer:.2f}",
            "timer_mode": "count_up" if match[2] == b"H" else "countdown"}


def read_shaker(session, *, hall_id):
    """Return measured values with their units. Neither reply identifies the unit."""
    if type(session) is not Session or type(hall_id) is not str or session.hall_id != hall_id:
        raise ValueError("require a session for this host-confirmed shaker")
    values = (_innova_values if hall_id == INNOVA else _maxq_values)(session.exchange())
    if not 0 <= values["speed_rpm"] <= 600 or not -10 <= values["temperature_c"] <= 100:
        raise ProtocolError("implausible shaker reading")
    return dict(values, hall_id=hall_id, readback="RV" if hall_id == INNOVA else "XON", identity_source="host",
                hardware_verified=False, host_read_utc=datetime.now(timezone.utc).isoformat())
