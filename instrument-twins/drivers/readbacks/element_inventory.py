"""Resolve only identity metadata in a saved Element InstrumentService response."""

import json
import re
from urllib.parse import quote

from core import ProtocolError, TransportTimeout
from ._identifiers import identified


MODELS = {"element-biosciences-aviti": "AVITI", "element-biosciences-aviti24": "AVITI24"}
LIMIT = 32768


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ProtocolError("ambiguous inventory field")
    return obj


def _invalid(_):
    raise ProtocolError("invalid inventory constant")


def _confirm(hall_id, host_confirmed_hall_id, expected_serial):
    if (type(hall_id) is not str or hall_id not in MODELS
            or type(host_confirmed_hall_id) is not str or host_confirmed_hall_id != hall_id):
        raise ValueError("host must confirm the exact model")
    if (type(expected_serial) is not str or not identified(expected_serial)
            or not re.fullmatch("[A-Za-z0-9][A-Za-z0-9_-]{2,63}", expected_serial)):
        raise ValueError("an independent serial is required")


def read_identity(data, *, hall_id, host_confirmed_hall_id, expected_serial):
    """Compare one inventory record, without returning the serial or any free text."""
    _confirm(hall_id, host_confirmed_hall_id, expected_serial)
    if type(data) is not bytes or not 0 < len(data) <= LIMIT:
        raise ProtocolError("expected one bounded instrument response")
    try:
        doc = json.loads(data.decode("utf-8"), object_pairs_hook=_unique, parse_constant=_invalid)
    except (ValueError, RecursionError):
        raise ProtocolError("invalid instrument inventory JSON") from None
    if type(doc) is not dict or set(doc) != {"instrument"} or type(doc["instrument"]) is not dict:
        raise ProtocolError("expected GetInstrument response")
    item = doc["instrument"]
    for field in item:
        if (re.sub("[^a-z0-9]", "", field.lower()) in {"serialnumber", "model"}
                and field not in {"model", "serialNumber"}):
            raise ProtocolError("ambiguous instrument identity field")
    if item.get("model") != MODELS[hall_id] or item.get("serialNumber") != expected_serial:
        raise ProtocolError("instrument record differs from the independently confirmed identity")
    return {"hall_id": hall_id, "identity_source": "inventory_record", "model": MODELS[hall_id],
            "serial_match": True, "hardware_verified": False}


def from_inventory(get_bytes, *, hall_id, host_confirmed_hall_id, expected_serial):
    """The host supplies an authorized GET-only transport returning bytes for a relative path."""
    _confirm(hall_id, host_confirmed_hall_id, expected_serial)
    try:
        body = get_bytes("/v1/instruments/" + quote(expected_serial, safe=""))
    except TimeoutError:
        raise TransportTimeout("inventory request timed out") from None
    except Exception:
        raise ProtocolError("inventory request failed") from None
    return read_identity(body, hall_id=hall_id, host_confirmed_hall_id=host_confirmed_hall_id,
                         expected_serial=expected_serial)
