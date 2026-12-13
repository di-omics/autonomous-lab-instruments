"""One read on a session the host has already opened, for four shared bench instruments.

This module never connects. Opening a session is the host's step, and in two of the
reviewed clients it is not passive. See notes/bench_sessions.md before connecting.
"""

import asyncio
from datetime import datetime, timezone
from inspect import isawaitable
import math
import re
from typing import NamedTuple

from core import ProtocolError, TransportTimeout
from ._identifiers import identified


class Query(NamedTuple):
    cls: str
    method: str
    field: str
    scope: str


WASHER = "agilent-405-ts"
CYCLER = "thermo-fisher-scientific-proflex-pcr-system"
QPCR = "thermo-fisher-scientific-quantstudio-5-real-time-pcr-system"
WORKSTATION = "tecan-fluent"

MODELS = {
    WASHER: Query(
        "pylabrobot.agilent.biotek.lhc.devices.washer_405ts.Washer405TS", "get_serial_number", "serial_match",
        "PyLabRobot pull request 1266 serial number match. Unmerged client code at a pinned commit."),
    CYCLER: Query(
        "pylabrobot.legacy.thermocycling.thermo_fisher.proflex.ProflexBackend", "get_block_current_temperature",
        "block_temperature_c",
        "PyLabRobot block temperatures on one selected block. The client's own setup() powers on and heats."),
    QPCR: Query(
        "qslib.machine.Machine", "run_status", "run_state",
        "qslib run state through a session capped at Observer access. The 384-well block is unconfirmed."),
    WORKSTATION: Query(
        "RuntimeController", "GetFluentStatus", "workstation_status",
        "FluentControl runtime status name from the licensed VisionX API. No method or motion call."),
}


def _class_matches(hall_id, cls, expected):
    if hall_id == WORKSTATION:
        # The vendor assembly supplies this type at run time through pythonnet.
        return cls.__name__ == expected and cls.__module__.startswith("Tecan.VisionX")
    return f"{cls.__module__}.{cls.__qualname__}" == expected


def _temperatures(reply):
    if type(reply) is not list or not 1 <= len(reply) <= 6:
        raise ProtocolError("expected one to six block temperatures")
    values = []
    for item in reply:
        if type(item) is str and re.fullmatch(r"-?[0-9]{1,3}(?:\.[0-9]+)?", item):
            item = float(item)
        if type(item) not in (int, float) or not math.isfinite(item) or not -20 <= item <= 130:
            raise ProtocolError("invalid block temperature")
        values.append(float(item))
    return values


def _parse(field, reply, expected_serial):
    if field == "serial_match":
        if type(reply) is not str or reply.strip() != expected_serial:
            raise ProtocolError("unit serial missing or mismatched")
        return True
    if field == "block_temperature_c":
        return _temperatures(reply)
    if field == "run_state":
        state = getattr(reply, "state", None)
        if type(state) is str and re.fullmatch("[A-Z][A-Za-z]{2,23}", state) and state != "Unknown":
            return state
    if field == "workstation_status" and reply is not None:
        name = str(reply)
        if re.fullmatch("[A-Z][A-Za-z]{2,39}", name) and name != "None":
            return name
    raise ProtocolError(f"unrecognized {field} reply")


async def read_session(handle, *, hall_id, host_confirmed_hall_id, expected_serial=None, block=None):
    """Make one read on an authorized, already opened session. Never retry or reconnect."""
    if type(hall_id) is not str or hall_id not in MODELS or host_confirmed_hall_id != hall_id:
        raise ValueError("require a supported model confirmed by the host")
    query = MODELS[hall_id]
    if not _class_matches(hall_id, type(handle), query.cls):
        raise ValueError("unexpected client class")
    if hall_id == WASHER:
        if not identified(expected_serial) or " " in expected_serial:
            raise ValueError("supply the serial from the washer's label")
    elif expected_serial is not None:
        raise ValueError("this read cannot verify a serial")
    arguments = {}
    if hall_id == CYCLER:
        if type(block) is not int or not 0 <= block <= 2:
            raise ValueError("select block 0, 1 or 2")
        arguments["block_id"] = block
    elif block is not None:
        raise ValueError("only the thermal cycler read selects a block")
    if hall_id == QPCR:
        level = getattr(handle, "max_access_level", None)
        if getattr(level, "value", level) != "Observer":
            raise ValueError("cap the session at Observer access first")
        # An idle client would connect by itself, and lowering the cap later keeps the old access.
        current = getattr(handle, "_current_access_level", None)
        if getattr(handle, "connected", None) is not True or getattr(current, "value", current) != "Observer":
            raise ValueError("open the session at Observer access before reading")
    try:
        reply = getattr(handle, query.method)(**arguments)
        if isawaitable(reply):
            reply = await reply
    except (asyncio.TimeoutError, TimeoutError) as exc:
        raise TransportTimeout("session read timed out") from exc
    except Exception as exc:
        raise ProtocolError("session read failed") from exc
    return {"hall_id": hall_id, "readback": query.method, "hardware_verified": False,
            "identity_source": "serial_match" if hall_id == WASHER else "host",
            query.field: _parse(query.field, reply, expected_serial),
            "host_read_utc": datetime.now(timezone.utc).isoformat()}
