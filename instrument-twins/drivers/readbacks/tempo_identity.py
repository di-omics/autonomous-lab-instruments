"""One PTC Tempo 384 identity check through a host-owned HTTPS client."""

import json
import re
from urllib.parse import urlsplit

from core import ProtocolError, TransportTimeout
from ._identifiers import identified
from .device_metadata import Route

HALL_ID = "bio-rad-ptc-tempo"
MODEL = "PTCTempo384"
_SOURCE = ("https://github.com/bio-rad-lsg-open-source/PTC_Tempo_Client/blob/"
           "e85c52b4d157a577e03bc69072066c8362a0d3ee/README.md#L221-L241")


def _unique(pairs):
    # A second spelling of an identity field must not override the first one.
    if len({re.sub("[^a-z0-9]", "", key.casefold()) for key, _ in pairs}) != len(pairs):
        raise ValueError("ambiguous field")
    return dict(pairs)


def _invalid(value):
    raise ValueError("non-finite JSON value")


def _device(response):
    try:
        status, body = response.status_code, response.content
        if type(status) is not int or status != 200 or type(body) is not bytes or not 0 < len(body) <= 65536:
            raise ValueError("invalid response")
        doc = json.loads(body.decode("utf-8"), object_pairs_hook=_unique, parse_constant=_invalid)
    except Exception:
        raise ProtocolError("expected one bounded PTC Tempo JSON response with HTTP 200") from None
    if (type(doc) is not dict or "error" in doc or "errors" in doc
            or type(doc.get("device")) is not dict or type(doc["device"].get("details")) is not dict):
        raise ProtocolError("missing or ambiguous PTC Tempo device details")
    return doc["device"]


def read_identity(handle, *, hall_id, host_confirmed_hall_id, expected_model, expected_serial):
    """Compare the declared 384 variant and independent label with one GET /tempo."""
    if (type(hall_id) is not str or hall_id != HALL_ID
            or type(host_confirmed_hall_id) is not str or host_confirmed_hall_id != HALL_ID
            or type(expected_model) is not str or expected_model != MODEL
            or type(expected_serial) is not str or not identified(expected_serial)
            or not re.fullmatch(r"[A-Za-z0-9]{3,64}", expected_serial) or not expected_serial.strip("0")):
        raise ValueError("confirm the PTC Tempo 384 variant and an independent serial")
    root = str(getattr(handle, "base_url", ""))
    base = urlsplit(root)
    if (base.scheme != "https" or not base.hostname or base.username is not None
            or base.path not in ("", "/") or base.query or base.fragment):
        raise ValueError("require a host-owned client at the HTTPS root")
    try:
        response = handle.get("/tempo", follow_redirects=False, timeout=5.0)
    except (TimeoutError, TransportTimeout):
        raise TransportTimeout("PTC Tempo identity request timed out") from None
    except Exception as exc:
        if any(c.__module__ == "httpx" and c.__name__ == "TimeoutException" for c in type(exc).__mro__):
            raise TransportTimeout("PTC Tempo identity request timed out") from None
        raise ProtocolError("PTC Tempo identity request failed") from None

    device = _device(response)
    if (str(getattr(handle, "base_url", "")) != root or device.get("type") != "PTCTempo"
            or device.get("model") != MODEL or device.get("serialNumber") != expected_serial):
        raise ProtocolError("unexpected PTC Tempo identity")
    version, api = device.get("ver"), device["details"].get("automationAPI")
    # The vendor's example includes one trailing space in device.ver.
    if (type(version) is not str or not re.fullmatch(r"[0-9]{1,8}(?:\.[0-9]{1,8}){2} ?", version)
            or type(api) is not str or not re.fullmatch(r"1(?:\.[0-9]{1,8}){2}", api)):
        raise ProtocolError("unexpected PTC Tempo device or API version")
    return dict(hall_id=hall_id, model=MODEL, serial_match=True, device_version=version.rstrip(" "),
                automation_api=api, hardware_verified=False)


ROUTES = {
    HALL_ID: Route("sdk_readback", read_identity,
                   "PTC Tempo 384 only. Compare model and serial, then report device and Automation API versions.",
                   _SOURCE,
                   "Compare the 384 label and version display with an authorized identity response."),
}
