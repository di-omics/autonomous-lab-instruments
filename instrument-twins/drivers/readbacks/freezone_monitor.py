"""Observe a single base-unit frame on a dedicated copy of a legacy output."""

import re
from threading import Lock
from time import monotonic

from core import ProtocolError, TransportTimeout
from ._serial_mirrors import _check
from .device_metadata import Route

MODEL = "labconco-freezone-benchtop-freeze-dryer"
SOURCE = "https://www.nist.gov/system/files/documents/ncnr/FreezeDryer_Labconco.pdf#page=35"
_TYPES = frozenset({"7752020", "7752021", "7752030", "7752031", "7752040", "7752041"})
_SHAPE = (2400, 8, "N", 1)
# This narrow subset excludes attached tray dryers and nonstandard accessory fields.
_BASE = re.compile(rb"B<T= *(-?[0-9]{1,2}) +V= *([0-9]{1,3}) +SF *= *999 +C= *999 +PG= *9 *>")


class BaseMonitor:
    def __init__(self, port, *, host_confirmed_hall_id, product_code, isolated_mirror, expected_port,
                 expected_suffix):
        if (type(host_confirmed_hall_id) is not str or host_confirmed_hall_id != MODEL
                or type(product_code) is not str or product_code not in _TYPES
                or isolated_mirror is not True or type(expected_port) is not str
                or not 0 < len(expected_port) <= 192 or not expected_port.isprintable()
                or expected_port != expected_port.strip()
                or type(expected_suffix) is not bytes or expected_suffix not in (b"", b"\r", b"\n", b"\r\n")):
            raise ValueError("require a listed legacy 6 L base and independently confirmed framing")
        self._port = port
        self._label = expected_port
        self._suffix = expected_suffix
        self._lock = Lock()

    def _observe(self):
        with self._lock:
            stream, self._port = self._port, None
        if stream is None:
            raise ProtocolError("observation already used")
        try:
            _check(stream, self._label, _SHAPE)
            start = monotonic()
            raw = stream.read(97)
            _check(stream, self._label, _SHAPE)
            if not 0 <= monotonic() - start <= 2.0 or (type(raw) is bytes and not raw):
                raise TransportTimeout()
            if type(raw) is not bytes or len(raw) > 96 or not raw.endswith(self._suffix):
                raise ValueError
            match = _BASE.fullmatch(raw.removesuffix(self._suffix))
            if not match or match[1] in (b"-0", b"-00") or match[2] == b"999":
                raise ValueError
            return int(match[1]), int(match[2])
        except (TimeoutError, TransportTimeout):
            raise TransportTimeout("no timely isolated base frame") from None
        except Exception:
            raise ProtocolError("malformed or ambiguous FreeZone base observation") from None


def compare_base(monitor, *, hall_id, reference_collector_c, reference_vacuum_microbar):
    """Return only whether both reported integers matched an independent observation."""
    if (type(monitor) is not BaseMonitor or type(hall_id) is not str or hall_id != MODEL
            or type(reference_collector_c) is not int or not -99 <= reference_collector_c <= 99
            or type(reference_vacuum_microbar) is not int or not 0 <= reference_vacuum_microbar < 999):
        raise ValueError("need a bound legacy base and two independent display integers")
    if monitor._observe() != (reference_collector_c, reference_vacuum_microbar):
        raise ProtocolError("collector or vacuum observation differs")
    return dict(hall_id=MODEL, hardware_verified=False, identity_source="host",
                base_display_match=True, freshness_verified=False)


ROUTES = {
    MODEL: Route("serial_readback", compare_base,
                 "Legacy FreeZone 6 L Benchtop only. One passive comparison of two reported display fields.",
                 SOURCE, "Confirm a listed legacy product, isolated receiver, line suffix and independent "
                 "display values for the same observation. No Lyo-Works coverage."),
}
