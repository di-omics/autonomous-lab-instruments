"""Strictly read-only inventory for three separate PyLabRobot review snapshots."""
import asyncio
from datetime import datetime, timezone
import hashlib
import inspect
from pathlib import Path
import re
from typing import NamedTuple

from core import ProtocolError, TransportTimeout
from ._identifiers import identified


class Query(NamedTuple):
    cls: str
    method: str
    source_sha256: str
    scope: str


MODELS = {
    "highres-biosolutions-microserve": Query(
        "pylabrobot.high_res.micro_serve.micro_serve.HighResMicroServe",
        "request_firmware_version",
        "67a37d544865a30f86ae7a054e292605459196a591de4e65c5fe818f5b156c16",
        "Separate PyLabRobot PR 1246 snapshot. Single-line firmware only on a host-confirmed unit."),
    "hamilton-mpe2-monitored-positive-pressure-extraction": Query(
        "pylabrobot.hamilton.mpe2.mpe2.MPE2",
        "request_firmware_version",
        "9864fa7a4371ea074b30076e7205f8d0aa3affbe4d00c78f111f8bddb7d630ea",
        "Separate PyLabRobot PR 1701 snapshot. Main controller firmware only on a host-confirmed unit."),
    "beckman-coulter-biomek-i7": Query(
        "pylabrobot.beckman_coulter.biomek_i7.driver.master.BiomekI7Driver",
        "request_serial_numbers",
        "76553541c6433372d3aff39094f1a91d4f773b60edaeff04eceb916d1f0e7a15",
        "Separate PyLabRobot PR 1641 snapshot. Cached chassis serial comparison only. No fresh read."),
}


def _source_digest(fn):
    source = inspect.getsourcefile(fn)
    if source is None:
        raise ValueError("the reviewed SDK source file is required")
    try:
        return hashlib.sha256(Path(source).read_bytes()).hexdigest()
    except OSError:
        raise ValueError("the reviewed SDK source file is unavailable") from None


async def read_identity(handle, *, hall_id, host_confirmed_hall_id, expected_serial=None):
    if (type(hall_id) is not str or type(host_confirmed_hall_id) is not str
            or hall_id != host_confirmed_hall_id or hall_id not in MODELS):
        raise ValueError("host must confirm the exact Hall ID")
    q = MODELS[hall_id]
    cls = type(handle)
    if cls.__module__ + "." + cls.__qualname__ != q.cls:
        raise ValueError("unexpected SDK class")
    serial = q.method == "request_serial_numbers"
    if serial:
        if (type(expected_serial) is not str or not identified(expected_serial)
                or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{2,63}", expected_serial)
                or not any(c.isdigit() for c in expected_serial) or len(set(expected_serial)) == 1):
            raise ValueError("supply a supported chassis serial from the unit label")
    elif expected_serial is not None:
        raise ValueError("firmware cannot validate a serial")
    fn = getattr(cls, q.method, None)
    if not inspect.iscoroutinefunction(fn) or _source_digest(fn) != q.source_sha256:
        raise ValueError("the reviewed SDK implementation is required")
    try:
        reply = await fn(handle)
    except (TimeoutError, asyncio.TimeoutError):
        raise TransportTimeout("inventory read timed out") from None
    except Exception:
        raise ProtocolError("inventory read failed") from None
    if serial:
        if (type(reply) is not dict or type(reply.get("chassis")) is not str
                or reply["chassis"] != expected_serial):
            raise ProtocolError("cached chassis identity missing or mismatched")
        fields = {"cached_chassis_match": True}
    else:
        if (type(reply) is not str or not re.fullmatch(r"[vV]?[0-9][0-9A-Za-z_.-]{0,62}", reply)
                or not reply.strip("vV0.-_")):
            raise ProtocolError("unrecognized firmware version")
        fields = {"firmware": reply}
    return dict(hall_id=hall_id, readback=q.method, identity_source="host",
                hardware_verified=False, host_read_utc=datetime.now(timezone.utc).isoformat(), **fields)
