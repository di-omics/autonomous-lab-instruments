"""Passive INHECO serial comparisons and SiLA status reads on supplied PyLabRobot handles."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import NamedTuple

from core import ProtocolError, TransportTimeout
from ._identifiers import identified


class Query(NamedTuple):
    cls: str
    method: str
    variants: tuple
    scope: str


_STACK = "legacy.storage.inheco.incubator_shaker_backend."
_BOX = "inheco.control_box.InhecoTECControlBox"
_ODTC = "inheco.odtc.odtc.ODTC"
_SCILA = "inheco.scila.scila.SCILA"
MODELS = {}

for _key, _cls, _variant, _caveat in (
    ("cpac-ultraflat", "cpac.InhecoCPAC", "inheco_cpac_ultraflat", ""),
    ("cpac-microplate", "cpac.InhecoCPAC", "CPAC Microplate", " Requires a host-labelled handle."),
    ("thermoshake", "thermoshake.InhecoThermoShake", "inheco_thermoshake", ""),
    ("thermoshake-ac", "thermoshake.InhecoThermoShake", "inheco_thermoshake_ac", " SDK factory unavailable."),
    ("thermoshake-rm", "thermoshake.InhecoThermoShake", "inheco_thermoshake_rm", " SDK factory unavailable."),
):
    MODELS["inheco-" + _key] = Query(
        "inheco." + _cls, "request_device_info", (_variant,),
        "PyLabRobot request_device_info(2) serial match on a host-confirmed module and slot." + _caveat)

for _key, _variants in (
    ("mp", ("incubator_mp",)), ("dwp", ("incubator_dwp",)),
    ("mp-dwp", ("incubator_mp", "incubator_dwp")),
    ("shaker-mp", ("incubator_shaker_mp",)), ("shaker-dwp", ("incubator_shaker_dwp",)),
):
    MODELS["inheco-single-plate-incubator-" + _key] = Query(
        _STACK + "InhecoIncubatorShakerUnit", "request_serial_number", _variants,
        "PyLabRobot request_serial_number on a host-confirmed stack unit. Variant from cached composition.")

for _key, _variants in (
    ("multi-tec-control-mtc", ("MTC",)), ("single-tec-control-stc", ("STC",)),
    ("mtc-stc-control-box", ("MTC", "STC")),
):
    MODELS["inheco-" + _key] = Query(
        _BOX, "hid.Device.serial", _variants,
        "Serial descriptor check on an open PyLabRobot USB HID handle. MTC/STC variant confirmed by host.")

for _variant in (96, 384):
    MODELS[f"inheco-odtc-{_variant}"] = Query(
        _ODTC, "request_status", (_variant,),
        "PyLabRobot request_status on a host-confirmed ODTC variant. SiLA state only.")
MODELS["inheco-scila"] = Query(
    _SCILA, "request_status", ("Inheco SCILA",),
    "PyLabRobot request_status on a host-confirmed SCILA. Only the documented Standby fixture is accepted.")


def _check_class(handle, name):
    cls = type(handle)
    if f"{cls.__module__}.{cls.__qualname__}" != "pylabrobot." + name:
        raise ValueError("wrong PyLabRobot handle")


def _check_slot(handle, index, start):
    actual = getattr(handle, "index", None)
    if type(index) is not int or type(actual) is not int or actual != index or index not in range(start, start + 6):
        raise ValueError("expected an exact active slot index")


def _open_hid(box):
    _check_class(box, _BOX)
    io = getattr(box, "io", None)
    _check_class(io, "io.hid.HID")
    if getattr(io, "device", None) is None or not isinstance(getattr(io, "_executor", None), ThreadPoolExecutor):
        raise ValueError("require an open HID device and its owning executor")
    return io


async def read_status(handle, *, hall_id, host_confirmed_hall_id, expected_variant,
                      expected_serial=None, expected_index=None):
    """Make one read, returning no serial or endpoint details. Caller owns session lifetime."""
    if not isinstance(hall_id, str) or hall_id not in MODELS or host_confirmed_hall_id != hall_id:
        raise ValueError("host must confirm the exact INHECO ID")
    query = MODELS[hall_id]
    _check_class(handle, query.cls)
    if type(expected_variant) is not type(query.variants[0]) or expected_variant not in query.variants:
        raise ValueError("require the exact supported variant")
    serial_check = query.method != "request_status"
    if serial_check:
        if not identified(expected_serial) or " " in expected_serial:
            raise ValueError("supply a serial from an independent record")
    elif expected_serial is not None:
        raise ValueError("the state response cannot verify a serial")
    if query.cls in (_SCILA, _ODTC, _BOX) and expected_index is not None:
        raise ValueError("slot index is not applicable")

    if query.method == "request_device_info":
        _check_slot(handle, expected_index, 1)
        if getattr(handle, "model", None) != expected_variant:
            raise ValueError("wrong module label")
        _open_hid(getattr(handle, "interface", None))
    elif query.method == "request_serial_number":
        _check_slot(handle, expected_index, 0)
        backend = getattr(handle, "backend", None)
        _check_class(backend, _STACK + "InhecoIncubatorShakerStackBackend")
        units = getattr(backend, "unit_composition", None)
        if (getattr(backend, "setup_finished", None) is not True or type(units) is not list
                or expected_index >= len(units) or units[expected_index] != expected_variant):
            raise ValueError("missing or mismatched stack configuration")
    elif query.cls == _BOX:
        io = _open_hid(handle)
        if (getattr(io, "vid", None), getattr(io, "pid", None)) != (0x03EB, 0x2023):
            raise ValueError("unreviewed HID device identifiers")
        if getattr(io, "serial_number", None) != expected_serial:
            raise ValueError("the host must have selected the same serial explicitly")
    elif query.cls == _ODTC:
        if (type(getattr(handle, "variant", None)) is not int or handle.variant != expected_variant
                or getattr(handle, "_connected", None) is not True):
            raise ValueError("wrong ODTC variant or disconnected session")
    elif (getattr(handle, "model", None) != expected_variant or
          getattr(getattr(handle, "_sila_interface", None), "_server", None) is None):
        raise ValueError("wrong SCILA model or disconnected session")

    try:
        if query.method == "request_device_info":
            value = await handle.request_device_info(2)
        elif query.method == "request_serial_number":
            value = await handle.request_serial_number()
        elif query.cls == _BOX:
            device = io.device
            value = await asyncio.get_running_loop().run_in_executor(io._executor, lambda: device.serial)
            if io.device is not device:
                raise RuntimeError("HID session changed")
        else:
            value = await handle.request_status()
    except (asyncio.TimeoutError, TimeoutError):
        raise TransportTimeout("INHECO read timed out") from None
    except Exception:
        raise ProtocolError("INHECO read failed") from None

    receipt = {"hall_id": hall_id, "readback": query.method, "variant": expected_variant,
               "identity_source": "serial_match" if serial_check else "host",
               "host_read_utc": datetime.now(timezone.utc).isoformat(), "hardware_verified": False}
    if serial_check:
        if type(value) is not str or value != expected_serial:
            raise ProtocolError("serial missing or mismatched")
        receipt["serial_match"] = True
    else:
        states = ({"standby"} if query.cls == _SCILA else
                  {"startup", "standby", "idle", "busy", "inerror", "errorhandling"})
        if type(value) is not str or not value.isascii() or value.lower() not in states:
            raise ProtocolError("missing or unrecognized INHECO state")
        receipt["state"] = value
    return receipt
