"""One component firmware query on an existing, host-confirmed PyLabRobot session."""

import asyncio
import re

from core import ProtocolError, TransportTimeout
from .device_metadata import Route

KX2 = "paa-kx2"
CELIGO = "revvity-celigo"
_KX2 = "pylabrobot.paa.kx2.kx2.KX2"
_CELIGO = "pylabrobot.revvity.celigo.celigo."
_SOURCE = "https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/"


def _class(obj):
    return type(obj).__module__ + "." + type(obj).__qualname__


def _confirmed(key, hall_id, host_id):
    return type(hall_id) is str and type(host_id) is str and key == hall_id == host_id


async def _read(method, *args):
    try:
        return await method(*args)
    except (asyncio.TimeoutError, TimeoutError, TransportTimeout):
        raise TransportTimeout("component firmware read timed out") from None
    except Exception:
        raise ProtocolError("component firmware read failed") from None


def _drive_open(handle, node):
    if _class(handle) != _KX2:
        return False
    nodes = getattr(handle, "motion_node_ids", None)
    return (getattr(handle, "setup_finished", None) is True
            and getattr(getattr(handle, "io", None), "connected", None) is True
            and type(nodes) is list and all(type(n) is int for n in nodes) and nodes.count(node) == 1)


async def read_drive(handle, *, hall_id, host_confirmed_hall_id, node_id, host_confirmed_node_id):
    """Read a single KX2 drive's software version. The string does not echo a node ID."""
    if (not _confirmed(KX2, hall_id, host_confirmed_hall_id)
            or type(node_id) is not int or type(host_confirmed_node_id) is not int
            or node_id != host_confirmed_node_id or not 1 <= node_id <= 4
            or not _drive_open(handle, node_id)):
        raise ValueError("confirm an open KX2 and the selected drive node")
    version = await _read(getattr(handle, "request_drive_version", None), node_id)
    if (not _drive_open(handle, node_id) or type(version) is not str
            or not re.fullmatch(r"[Vv]?[0-9]{1,8}(?:\.[0-9]{1,8}){1,3}", version)):
        raise ProtocolError("invalid KX2 firmware or changed drive association")
    return dict(hall_id=hall_id, component="drive", node_id=node_id, firmware=version,
                identity_source="host", hardware_verified=False)


def _board(info, index):
    return (_class(info) == _CELIGO + "ControllerInfo"
            and type(getattr(info, "device_index", None)) is int and info.device_index == index)


def _controller_open(handle, index):
    return (_class(handle) == _CELIGO + "Celigo" and getattr(handle, "_connected", None) is True
            and _board(getattr(handle, "controller_info", None), index))


async def read_controller(handle, *, hall_id, host_confirmed_hall_id, expected_device_index):
    """Check the host's board index against both the session and the new reply."""
    index = expected_device_index
    if (not _confirmed(CELIGO, hall_id, host_confirmed_hall_id)
            or type(index) is not int or not 0 <= index <= 32767 or not _controller_open(handle, index)):
        raise ValueError("confirm an open Celigo and the selected controller index")
    info = await _read(getattr(handle, "request_controller_info", None))
    if not _controller_open(handle, index) or not _board(info, index):
        raise ProtocolError("unexpected Celigo controller")
    version = getattr(info, "firmware_version", None)
    if (type(version) is not tuple or len(version) != 3
            or any(type(v) is not int or not 0 <= v <= 255 for v in version)):
        raise ProtocolError("invalid Celigo firmware")
    return dict(hall_id=hall_id, component="controller", device_index=index,
                firmware=".".join(map(str, version)), identity_source="host", hardware_verified=False)


ROUTES = {
    KX2: Route("sdk_readback", read_drive,
               "KX2 firmware for one host-confirmed drive node (1 to 4). No robot identity check.",
               _SOURCE + "paa/kx2/kx2.py#L2204-L2208",
               "Compare the selected drive node and firmware with an independent host record."),
    CELIGO: Route("sdk_readback", read_controller,
                  "Celigo controller firmware only. Match the board index on an existing session.",
                  _SOURCE + "revvity/celigo/celigo.py#L736-L754",
                  "Compare the controller index and firmware with the host's independent record."),
}
