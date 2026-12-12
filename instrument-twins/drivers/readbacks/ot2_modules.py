"""Check a module label against one snapshot of a host-selected OT-2 inventory."""
import asyncio
from datetime import datetime, timezone
import re

from core import ProtocolError, TransportTimeout
from ._identifiers import identified


MODELS = {
    "opentrons-magnetic-module": ("magneticModuleType", ("magneticModuleV1", "magneticModuleV2")),
    "opentrons-magnetic-module-gen1": ("magneticModuleType", ("magneticModuleV1",)),
    "opentrons-magnetic-module-gen2": ("magneticModuleType", ("magneticModuleV2",)),
    "opentrons-heater-shaker-module-gen1": ("heaterShakerModuleType", ("heaterShakerModuleV1",)),
    "opentrons-thermocycler-module": ("thermocyclerModuleType", ("thermocyclerModuleV1", "thermocyclerModuleV2")),
}


def _serial(value):
    return (type(value) is str and identified(value) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{1,63}", value)
            and re.search(r"[1-9]", value))


async def read_identity(handle, *, hall_id, host_confirmed_hall_id, expected_model, expected_serial):
    """Use only the reported inventory. Never select a run, load modules or return identifiers."""
    if type(hall_id) is not str or hall_id not in MODELS or host_confirmed_hall_id != hall_id:
        raise ValueError("confirm an OT-2 module entry")
    family, versions = MODELS[hall_id]
    if type(expected_model) is not str or expected_model not in versions or not _serial(expected_serial):
        raise ValueError("require an independently verified module model and serial")
    cls = type(handle)
    if (cls.__module__, cls.__qualname__) != ("pylabrobot.opentrons.ot2.ot2", "OT2"):
        raise ValueError("need an authorized PyLabRobot OT-2 handle")
    try:
        rows = await handle.list_connected_modules()
    except (asyncio.TimeoutError, TimeoutError):
        raise TransportTimeout("OT-2 inventory request timed out") from None
    except Exception:
        raise ProtocolError("OT-2 inventory request failed") from None
    if type(rows) is not tuple or not rows:
        raise ProtocolError("missing module inventory")
    ids, serials = set(), set()
    match = False
    for row in rows:
        cls = type(row)
        if (cls.__module__, cls.__qualname__) != ("pylabrobot.opentrons.types", "ModuleInfo"):
            raise ProtocolError("unexpected module record")
        identity, serial = getattr(row, "id", None), getattr(row, "serial_number", None)
        if (type(identity) is not str or not identified(identity) or not _serial(serial)
                or identity in ids or serial in serials):
            raise ProtocolError("missing or ambiguous module identity")
        ids.add(identity)
        serials.add(serial)
        if serial == expected_serial:
            if getattr(row, "module_type", None) != family or getattr(row, "model", None) != expected_model:
                raise ProtocolError("module label and reported type or generation differ")
            match = True
    if not match:
        raise ProtocolError("expected module missing")
    return {"hall_id": hall_id, "model": expected_model, "serial_match": True,
            "identity_source": "controller_inventory", "readback": "list_connected_modules",
            "hardware_verified": False, "host_read_utc": datetime.now(timezone.utc).isoformat()}
