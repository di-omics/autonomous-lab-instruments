"""One PyLabRobot VANTAstar status snapshot. A flag is not an acceptance verdict."""

import asyncio
from datetime import datetime, timezone

from core import ProtocolError, TransportTimeout


HALL_ID = "bmg-labtech-vantastar"
_BASE = "pylabrobot.bmg_labtech.vantastar.driver."
_DRIVER = _BASE + "master.VANTAstarDriver"
_SIMULATOR = _BASE + "simulator.VANTAstarSimulationDriver"
_STATUS = _BASE + "master.VANTAstarStatus"
_FLAGS = ("busy", "plate_detected", "drawer_open", "motors_enabled", "reader_cover_open", "device_stopped")


def _class_path(obj):
    cls = type(obj)
    return f"{cls.__module__}.{cls.__qualname__}"


async def read_status(handle, *, hall_id, host_confirmed_hall_id, simulation=False):
    """Read six flags only. The SDK can also return flags on a refused status request."""
    if (type(hall_id) is not str or hall_id != HALL_ID or type(host_confirmed_hall_id) is not str
            or host_confirmed_hall_id != HALL_ID):
        raise ValueError("the host must confirm the VANTAstar model")
    if type(simulation) is not bool or _class_path(handle) != (_SIMULATOR if simulation else _DRIVER):
        raise ValueError("the VANTAstar class and requested mode must match")
    if simulation and getattr(handle, "io", False) is not None:
        raise ValueError("the VANTAstar simulator must have no transport")
    try:
        status = await handle.request_status(retries=1)
    except (asyncio.TimeoutError, TimeoutError) as exc:
        raise TransportTimeout("VANTAstar status timed out") from exc
    except Exception as exc:
        raise ProtocolError("VANTAstar status request failed") from exc
    if _class_path(status) != _STATUS:
        raise ProtocolError("wrong VANTAstar status type")
    flags = {name: getattr(status, name, None) for name in _FLAGS}
    if any(type(value) is not bool for value in flags.values()):
        raise ProtocolError("missing or nonboolean VANTAstar status flag")
    return {"hall_id": hall_id, "readback": "request_status", "flags": flags,
            "simulation": simulation, "identity_source": "simulator" if simulation else "host",
            "hardware_verified": False, "host_read_utc": datetime.now(timezone.utc).isoformat()}
