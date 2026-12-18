"""QIAcuity Suite registry heartbeat. Use only a host-selected, authenticated metadata session."""

import re

from core import ProtocolError
from ._host_json import read_array
from ._identifiers import identified
from .device_metadata import Route

HALL = "qiagen-qiacuity"
API = "3.2.0.0"
SOURCE = "https://www.qiagen.com/gf/resources/download.aspx?id=776ccf69-bf90-44c8-9c95-c7d60d06f3a1&lang=en#page=47"
ENDPOINT = "lab-automation/v1/instruments"


def _identifier(value):
    return (type(value) is str and identified(value)
            and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,95}", value)
            and any(c not in "0.:-_" for c in value))


def read_heartbeat(client, *, hall_id, host_confirmed_hall_id, host_confirmed_root, suite_api,
                   expected_id, expected_name, expected_type, exclusive_metadata_session):
    """Match one host-approved P4 registration. Never read a drawer or return other registrations."""
    if (type(hall_id) is not str or hall_id != HALL or type(host_confirmed_hall_id) is not str
            or host_confirmed_hall_id != HALL or exclusive_metadata_session is not True
            or type(suite_api) is not str or suite_api != API
            or type(expected_type) is not str or expected_type != "P4"
            or not _identifier(expected_id) or type(expected_name) is not str or not identified(expected_name)):
        raise ValueError("confirm the Suite metadata session, API, registered instrument ID, type and name")
    rows = read_array(client, host_confirmed_root, ENDPOINT)
    # The API schema marks these fields optional. Insufficient identity is a hold.
    seen = set()
    selected = None
    for row in rows:
        key = row.get("instrumentId") if type(row) is dict else None
        if not _identifier(key) or key.casefold() in seen:
            raise ProtocolError("ambiguous instrument registry")
        seen.add(key.casefold())
        if key != expected_id:
            continue
        if (row.get("type") != expected_type or row.get("deviceName") != expected_name
                or type(row.get("isOnline")) is not bool):
            raise ProtocolError("unconfirmed instrument or missing report")
        selected = row["isOnline"]
    if selected is None:
        raise ProtocolError("instrument is absent from this registry")
    return dict(hall_id=HALL, hardware_verified=False, identity_source="host",
                reported_online=selected, freshness_verified=False)


ROUTES = {
    HALL: Route("sdk_readback", read_heartbeat,
                "QIAcuity Software Suite API 3.2.0.0. Registry heartbeat for a host-confirmed P4 only.",
                SOURCE, "Check the installed Suite API, ID, type, name and trust of the metadata session. "
                "A registry heartbeat cannot establish instrument readiness."),
}
