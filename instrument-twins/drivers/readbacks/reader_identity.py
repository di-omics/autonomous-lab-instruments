"""Passive reader inventory checks on exact, previously selected SDK handles."""
import asyncio
from datetime import datetime, timezone
from typing import NamedTuple

from core import ProtocolError, TransportTimeout
from ._identifiers import identified


class Query(NamedTuple):
    cls: str
    method: str
    field: str
    scope: str


MODELS = {
    "agilent-benchcel-4r": Query(
        "agilent.benchcel.benchcel.BenchCel4R", "request_status", "status_payload_bytes",
        "PyLabRobot general status length only. No position or readiness inference."),
    "molecular-devices-imagexpress-pico": Query(
        "molecular_devices.imageXpress.pico.pico.Pico", "request_available_filter_cubes",
        "compatible_filter_count", "PyLabRobot count of compatible filter IDs. Installed set unknown."),
    "tecan-infinite-200-pro": Query(
        "legacy.plate_reading.tecan.infinite_backend.ExperimentalTecanInfinite200ProBackend",
        "request_is_busy", "busy", "Experimental PyLabRobot busy flag only. Host confirms unit."),
}


def _parse(field, reply):
    if field == "busy" and type(reply) is bool:
        return reply
    if field == "status_payload_bytes":
        data = getattr(reply, "raw_payload", None)
        if type(data) is bytes and len(data) == 66:
            return len(data)
    if field == "compatible_filter_count" and type(reply) is list and reply:
        ids = set()
        for row in reply:
            if type(row) is not dict or ("Id" in row) == ("id" in row):
                raise ProtocolError("ambiguous filter ID")
            token = row.get("Id", row.get("id"))
            if not identified(token) or token.casefold() in ids:
                raise ProtocolError("invalid or repeated filter ID")
            ids.add(token.casefold())
        return len(ids)
    raise ProtocolError("unrecognized inventory reply")


async def read_identity(handle, *, hall_id, host_confirmed_hall_id):
    if (type(hall_id) is not str or type(host_confirmed_hall_id) is not str
            or hall_id != host_confirmed_hall_id or hall_id not in MODELS):
        raise ValueError("require a host-confirmed Hall ID")
    query = MODELS[hall_id]
    cls = type(handle)
    if f"{cls.__module__}.{cls.__qualname__}" != "pylabrobot." + query.cls:
        raise ValueError("unexpected SDK class")
    try:
        reply = await getattr(handle, query.method)()
    except (TimeoutError, asyncio.TimeoutError):
        raise TransportTimeout("inventory query timed out") from None
    except Exception:
        raise ProtocolError("inventory query failed") from None
    return {"hall_id": hall_id, "identity_source": "host", "readback": query.method,
            query.field: _parse(query.field, reply),
            "host_read_utc": datetime.now(timezone.utc).isoformat()}
