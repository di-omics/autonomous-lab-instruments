"""One named Empower acquisition-system status comparison. The host binds the model."""

import re

from core import ProtocolError
from ._host_json import read_object
from ._identifiers import identified
from .device_metadata import Route

_SOURCE = ("https://github.com/novonordisk-research/OptiHPLCHandler/blob/"
           "8fe201fba2e71dea42d42ea88089bc8f95e5505b/src/OptiHPLCHandler/empower_handler.py#L533-L539")
_ENDPOINT = "acquisition/chromatographic-system-status"
_KEYS = {"1.0": "results", "2.0": "data", "3.0": "data"}
MODELS = (
    "waters-acquity-arc-bio-system", "waters-acquity-arc-system",
    "waters-acquity-premier-system", "waters-acquity-uplc-system",
    "waters-alliance-is-bio-hplc-system", "waters-alliance-is-hplc-system",
    "waters-arc-hplc-system", "waters-arc-premier-system",
    "agilent-1260-infinity-ii-lc", "agilent-7100-ce",
    "shimadzu-lc-2070", "shimadzu-lc-2070c", "shimadzu-lc-2070c-3d", "shimadzu-nexis-gc-2030",
    "thermo-fisher-scientific-vanquish-horizon-uhplc",
)


def _token(value):
    return (type(value) is str and identified(value)
            and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ._()-]{0,63}", value))


def _key(value):
    return re.sub("[^a-z0-9]", "", value.casefold())


def _verify_echo(record, pins):
    for k, val in record.items():
        tag = _key(k)
        if tag in pins and val != pins[tag]:
            raise ProtocolError("conflicting system metadata")
        if tag in {"error", "errors", "fault"} or (tag == "success" and val is not True):
            raise ProtocolError("status response includes a fault")


def _status(doc, version, node, system, field):
    key = _KEYS[version]
    rows = doc.get(key)
    if (type(rows) is not list or not 1 <= len(rows) <= 256
            or any(_key(k) in {"results", "data"} for k in doc if k != key)):
        raise ProtocolError("unexpected Empower status envelope")
    pins = {"nodename": node, "systemname": system, "apiversion": version}
    _verify_echo(doc, pins)
    seen = set()
    result = None
    for row in rows:
        if type(row) is not dict or not identified(row.get("name")) or "value" not in row:
            raise ProtocolError("invalid status row")
        _verify_echo(row, pins)
        name, value = row["name"], row["value"]
        tag = _key(name)
        if not tag or tag in seen or tag in {"error", "errors", "fault"} or (tag in pins and value != pins[tag]):
            raise ProtocolError("ambiguous or conflicting status record")
        seen.add(tag)
        if name == field:
            result = value
    return result


def read_status(handle, *, hall_id, host_confirmed_hall_id, root, api_version, node, system,
                field, expected_status):
    """Compare one host-selected named field with an independently supplied expectation."""
    if (type(hall_id) is not str or hall_id not in MODELS or type(host_confirmed_hall_id) is not str
            or host_confirmed_hall_id != hall_id or type(api_version) is not str or api_version not in _KEYS
            or not all(_token(v) for v in (node, system, field, expected_status))
            or _key(field) in {"nodename", "systemname", "apiversion", "name", "id", "error", "errors"}):
        raise ValueError("confirm model, system, API version and independent status expectation")
    doc = read_object(handle, root, _ENDPOINT, {"nodeName": node, "systemName": system},
                      pins={"api-version": api_version})
    if _status(doc, api_version, node, system, field) != expected_status:
        raise ProtocolError("missing or changed acquisition-system status")
    return dict(hall_id=hall_id, identity_source="host", api_version=api_version,
                status_match=True, hardware_verified=False)


ROUTES = {
    key: Route("sdk_readback", read_status,
               "Empower system status comparison via the host's HTTPS session. Model and node are host-confirmed.",
               _SOURCE, "Compare an authorized status response with the mapped system, driver pack and console.")
    for key in MODELS
}
