"""Confirm Gen5 reader identity via an already authorized UniteLabs service."""

from datetime import datetime, timezone
import json

from core import ProtocolError, TransportTimeout
from ._identifiers import identified


# Exact display names and narrowly scoped spacing variants. Do not infer a
# model from a family, a connector name, or a partially matching label.
MODELS = {
    "agilent-biotek-cytation-7": ("Cytation 7", "Cytation7"),
    "agilent-cytation-c10": ("Cytation C10",),
    "agilent-biotek-epoch": ("Epoch",),
    "agilent-biotek-synergy-htx": ("Synergy HTX",),
    "agilent-biotek-synergy-lx": ("Synergy LX",),
    "agilent-biotek-synergy-neo2": ("Synergy Neo2",),
    "agilent-lionheart-fx": ("Lionheart FX",),
}


def _object(items):
    data = dict(items)
    if len(items) != len(data):
        raise ProtocolError("duplicate Gen5 field")
    return data


def _invalid_number(_):
    raise ProtocolError("non-finite JSON constant")


async def read_identity(service, *, hall_id, host_confirmed_hall_id, expected_serial):
    """Require an independent label match. No session lifecycle or control calls."""
    if (type(hall_id) is not str or hall_id not in MODELS
            or type(host_confirmed_hall_id) is not str or host_confirmed_hall_id != hall_id):
        raise ValueError("host must confirm the exact supported model")
    if type(expected_serial) is not str or not identified(expected_serial):
        raise ValueError("provide an independent unit identifier")
    try:
        connected = await service.get_device_connected()
        if connected is True:
            raw = await service.get_device_info()
    except TimeoutError:
        raise TransportTimeout("Gen5 identity request timed out") from None
    except Exception:
        raise ProtocolError("Gen5 connector request failed") from None
    if connected is not True:
        raise ProtocolError("Gen5 did not confirm a connected reader")
    if type(raw) is not str or not 0 < len(raw) <= 65536:
        raise ProtocolError("expected a bounded Gen5 JSON string")
    try:
        data = json.loads(raw, object_pairs_hook=_object, parse_constant=_invalid_number)
    except (ValueError, RecursionError):
        raise ProtocolError("invalid Gen5 device metadata") from None
    if type(data) is not dict or data.get("eInstrumentName") not in MODELS[hall_id]:
        raise ProtocolError("Gen5 model does not match the selected reader")
    if data.get("eSerialNumber") != expected_serial:
        raise ProtocolError("Gen5 serial does not match the supplied label")
    return {"hall_id": hall_id, "model": data["eInstrumentName"], "serial_match": True,
            "hardware_verified": False, "host_read_utc": datetime.now(timezone.utc).isoformat()}
