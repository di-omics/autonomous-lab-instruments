"""One read of the attached BUCHI R-300 identity via a host-owned HTTP client."""

import json
from urllib.parse import urlsplit

from core import ProtocolError, TransportTimeout
from ._identifiers import identified


HALL_ID = "buchi-rotavapor-r-300"
MODELS = {
    HALL_ID: "BUCHI OpenInterface v1 attached R-300 serial match. Requires an I-300 Pro with "
             "VacuBox and a host-confirmed read-only session. No readiness or control claim.",
}


def _unique(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("duplicate field")
        obj[key] = value
    return obj


def _invalid_number(_):
    raise ValueError("non-finite number")


def _info(response):
    try:
        status = response.status_code
        body = response.content
        if type(status) is not int or status != 200 or type(body) is not bytes or not 0 < len(body) <= 65536:
            raise ValueError("invalid response")
        doc = json.loads(body.decode("utf-8"), object_pairs_hook=_unique, parse_constant=_invalid_number)
    except Exception:
        raise ProtocolError("expected one bounded R-300 JSON response with HTTP 200") from None
    if (type(doc) is not dict or "error" in doc or doc.get("systemClass") != "Rotavapor"
            or doc.get("systemLine") != "R-300" or type(doc.get("systemName")) is not str
            or type(doc.get("controller")) is not dict or type(doc.get("rotavapor")) is not dict):
        raise ProtocolError("expected R-300 information with an attached rotavapor")
    return doc["rotavapor"]


def read_status(handle, *, hall_id, host_confirmed_hall_id, expected_serial):
    """Query only the R-300 info resource. Compare the rotary unit, never the controller."""
    if (type(hall_id) is not str or hall_id != HALL_ID
            or type(host_confirmed_hall_id) is not str or host_confirmed_hall_id != hall_id
            or type(expected_serial) is not str or not identified(expected_serial)
            or not expected_serial.strip("0")):
        raise ValueError("require a confirmed R-300 and independent rotavapor serial")
    base = urlsplit(str(getattr(handle, "base_url", "")))
    if (base.scheme != "https" or not base.hostname or base.username is not None
            or base.path not in ("", "/") or base.query or base.fragment):
        raise ValueError("require a host-owned client at the HTTPS root")
    try:
        response = handle.get("/api/v1/info", follow_redirects=False, timeout=5.0)
    except TimeoutError:
        raise TransportTimeout("R-300 identity query timed out") from None
    except Exception as exc:
        if any(c.__module__ == "httpx" and c.__name__ == "TimeoutException" for c in type(exc).__mro__):
            raise TransportTimeout("R-300 identity query timed out") from None
        raise ProtocolError("R-300 identity query failed") from None
    unit = _info(response)
    if (unit.get("serial") != expected_serial or not identified(unit.get("model"))
            or not identified(unit.get("firmware"))):
        raise ProtocolError("rotavapor identity missing or mismatched")
    return {"hall_id": hall_id, "readback": "rotavapor_serial_match", "serial_match": True,
            "hardware_verified": False}
