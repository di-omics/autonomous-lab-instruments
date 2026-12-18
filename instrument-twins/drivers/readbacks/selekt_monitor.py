"""One fresh Biotage Selekt activity message on a host-supplied monitor connection."""

import json
from math import isfinite
from threading import Lock
from time import monotonic
from uuid import UUID

from core import ProtocolError, TransportTimeout
from .device_metadata import Route
from .tempo_identity import _invalid, _unique

MODEL = "biotage-selekt"
_SOURCE = ("https://www.biotage.com/hubfs/bynder/Document/"
           "PPS710.V.2-network-features-biotage-selekt-product-note.pdf#page=2")
_ACTIVITIES = frozenset({"IDLE", "PURIFICATION", "PRIME", "AIR_FLUSH", "PURGE", "FLUSH", "MAINTENANCE"})
_WINDOW = 5.0  # Local staleness policy, not a vendor performance specification.


def _activity(raw):
    if type(raw) is not str or not 0 < len(raw) <= 256 or not raw.isascii():
        raise ValueError
    message = json.loads(raw, object_pairs_hook=_unique, parse_constant=_invalid)
    if (type(message) is not dict or set(message) != {"type", "data"}
            or message["type"] != "INSTRUMENT_ACTIVITY"
            or type(message["data"]) is not str or message["data"] not in _ACTIVITIES):
        raise ValueError
    return message["data"]


class Monitor:
    """Consume the first frame from one newly opened, exclusive monitor session."""

    def __init__(self, client, *, host_confirmed_hall_id, expected_session, opened_at,
                 verified_tls, fresh_exclusive):
        if (type(host_confirmed_hall_id) is not str or host_confirmed_hall_id != MODEL
                or type(expected_session) is not UUID or not expected_session.int
                or type(opened_at) is not float or not isfinite(opened_at) or opened_at < 0
                or verified_tls is not True or fresh_exclusive is not True):
            raise ValueError("confirm the Selekt, monitor session, clock and verified transport")
        self._client = client
        self._lock = Lock()
        self._expected = expected_session
        self._opened = opened_at

    def _check(self, client):
        if (type(client.id) is not UUID or client.id != self._expected
                or client.request.path != "/websocket1" or client.response.status_code != 101
                or client.state.name != "OPEN"):
            raise ProtocolError("monitor session changed")
        age = monotonic() - self._opened
        if not 0 <= age < _WINDOW:
            raise TransportTimeout("activity window expired")
        return _WINDOW - age

    def _receive(self):
        with self._lock:
            client, self._client = self._client, None
        if client is None:
            raise ProtocolError("fresh monitor required")
        try:
            message = client.recv(timeout=self._check(client))
            self._check(client)
            return _activity(message)
        except (TimeoutError, TransportTimeout):
            raise TransportTimeout("no timely Selekt activity") from None
        except Exception:
            raise ProtocolError("expected one current Selekt activity frame") from None


def read_activity(handle, *, hall_id):
    if type(handle) is not Monitor or type(hall_id) is not str or hall_id != MODEL:
        raise ValueError("expected a dedicated Selekt monitor")
    return dict(hall_id=MODEL, activity=handle._receive(), identity_source="host",
                hardware_verified=False)


ROUTES = {
    MODEL: Route("sdk_readback", read_activity,
                 "Biotage Selekt Monitor API activity on a new host-confirmed WebSocket. "
                 "No identity, readiness or result check.",
                 _SOURCE, "Confirm the licensed monitor, matching unit, protected endpoint and first "
                 "activity message against an independent display. Unknown messages stay unresolved."),
}
