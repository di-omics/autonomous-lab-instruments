"""Read-only robot inventory using an existing handle. No setup, retries or actuation."""

import asyncio
from datetime import datetime, timezone
import re
from typing import NamedTuple, Optional, Tuple

from core import ProtocolError, TransportTimeout
from ._identifiers import identified


class Query(NamedTuple):
    model: str
    scope: str
    axis_type: Optional[Tuple[int, int]] = None


def _ufactory(name, axes, kind):
    return Query(name, f"UFACTORY {name} ({axes}/{kind}). Rich version and arm serial check only.",
                 (axes, kind))


_PF400 = "brooks-automation-preciseflex-400"
_PF3400 = "brooks-automation-preciseflex-3400"
_UR5E = "universal-robots-ur5e"
MODELS = {
    "ufactory-lite-6": _ufactory("Lite 6", 6, 9),
    "ufactory-ufactory-850": _ufactory("UFACTORY 850", 6, 12),
    "ufactory-xarm-5": _ufactory("xArm 5", 5, 5),
    "ufactory-xarm-6": _ufactory("xArm 6", 6, 6),
    "ufactory-xarm-7": _ufactory("xArm 7", 7, 7),
    _PF400: Query("PreciseFlex 400", "PyLabRobot PF400 type, controller serial match and GPL version only."),
    _PF3400: Query("PreciseFlex 3400", "Legacy PyLabRobot PF3400 TCS version only. Host confirms identity."),
    _UR5E: Query("UR5e", "Conditional ur_rtde Dashboard binding with model and serial getters. Inventory only."),
}


def _require_class(handle, *names):
    if f"{type(handle).__module__}.{type(handle).__qualname__}" not in names:
        raise ValueError("wrong SDK class for inventory read")


def _check_serial(value, expected):
    if type(value) is not str or value != expected:
        raise ProtocolError("serial does not match inventory label")


def _sdk_value(reply):
    if (type(reply) is not tuple or len(reply) != 2 or type(reply[0]) is not int
            or reply[0] != 0 or type(reply[1]) is not str):
        raise ProtocolError("invalid UFACTORY identity response or SDK error")
    return reply[1]


def _xarm(handle, query, expected):
    _require_class(handle, "xarm.wrapper.xarm_api.XArmAPI")
    if handle.connected is not True:
        raise ProtocolError("arm disconnected")
    fields = _sdk_value(handle.get_version()).split(",")
    if (len(fields) != 5 or tuple(fields[:2]) != tuple(map(str, query.axis_type))
            or not re.fullmatch(r"[vV]?[0-9]{1,4}(?:\.[0-9]{1,4}){2}", fields[-1])):
        raise ProtocolError("unsupported UFACTORY model or version layout")
    # Independent reads must agree with each other and the host label. Never
    # rely on cached axis/type properties, which can initially report defaults.
    _check_serial(fields[2], expected)
    _check_serial(_sdk_value(handle.get_robot_sn()), expected)
    if handle.connected is not True:
        raise ProtocolError("arm disconnected during read")
    return {"firmware": fields[-1], "identity_source": "arm_type_and_serial_match"}


async def _preciseflex(handle, key, expected):
    if key == _PF3400:
        _require_class(handle, "pylabrobot.legacy.arms.precise_flex.pf_3400.PreciseFlex3400Backend")
        value = await handle.get_version()
        prefix = "TCP Command Server "
        source = "host"
        field = "tcs_version"
    else:
        mod = "pylabrobot.brooks.precise_flex.driver.master."
        _require_class(handle, mod + "PreciseFlexDriver", mod + "PreciseFlex")
        kind = await handle.request_robot_type()
        if type(kind) is not int or kind != 12:
            raise ProtocolError("expected PF400 robot type")
        _check_serial(await handle.request_controller_serial(), expected)
        value = await handle.request_gpl_version()
        prefix = "GPL "
        source = "robot_type_and_controller_serial_match"
        field = "gpl_version"
    if type(value) is not str or not value.isascii() or not value.isprintable():
        raise ProtocolError("invalid controller reply")
    # Omit module list and build metadata. Legacy fixtures can report v1.0.0.
    version = value.split(",", 1)[0].strip()
    if version.startswith(prefix):
        version = version[len(prefix):].split(" ", 1)[0]
    elif key != _PF3400 or not version.startswith("v"):
        raise ProtocolError("unexpected version prefix")
    if not re.fullmatch(r"v?[0-9]{1,4}(?:\.[0-9]{1,4}){1,3}(?:[A-Z][0-9]{1,4})?", version):
        raise ProtocolError("invalid controller version")
    return {field: version, "identity_source": source}


def _dashboard(handle, expected):
    # The ur_rtde C++ header defines the interface. Some Python bindings omit
    # one or more functions, so require all of them before making any calls.
    if not all(callable(getattr(handle, name, None)) for name in
               ("isConnected", "getRobotModel", "getSerialNumber")):
        raise ValueError("missing ur_rtde Dashboard identity binding")
    if handle.isConnected() is not True or handle.getRobotModel() != "UR5e":
        raise ProtocolError("expected connected UR5e")
    _check_serial(handle.getSerialNumber(), expected)
    if handle.isConnected() is not True:
        raise ProtocolError("Dashboard disconnected during read")
    return {"identity_source": "dashboard_model_and_serial_match"}


async def read_identity(handle, *, hall_id, host_confirmed_hall_id, expected_serial=None):
    """Return only inventory metadata. Caller owns the handle and sets SDK timeouts."""
    if type(hall_id) is not str or hall_id not in MODELS or host_confirmed_hall_id != hall_id:
        raise ValueError("require a reviewed model and matching host confirmation")
    if hall_id == _PF3400:
        if expected_serial is not None:
            raise ValueError("legacy PF3400 readback cannot verify serial numbers")
    elif (not identified(expected_serial) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", expected_serial)
          or not any(ch in "123456789" for ch in expected_serial)
          or (hall_id == _UR5E and not expected_serial.isdigit())):
        raise ValueError("require a non-placeholder inventory serial string")
    query = MODELS[hall_id]
    try:
        if query.axis_type is not None:
            fields = _xarm(handle, query, expected_serial)
        elif hall_id == _UR5E:
            fields = _dashboard(handle, expected_serial)
        else:
            fields = await _preciseflex(handle, hall_id, expected_serial)
    except (asyncio.TimeoutError, TimeoutError) as exc:
        raise TransportTimeout("robot inventory read timed out") from exc
    except (ValueError, ProtocolError):
        raise
    except Exception as exc:
        raise ProtocolError("robot inventory read failed") from exc
    return {"hall_id": hall_id, "model": query.model, **fields,
            "host_read_utc": datetime.now(timezone.utc).isoformat()}
