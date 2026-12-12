"""One passive query on an existing, operator-selected handle. No session setup or retries."""

import asyncio
from datetime import datetime, timezone
import re
from typing import NamedTuple

from core import ProtocolError, TransportTimeout
from ._identifiers import identified


class Query(NamedTuple):
    cls: str
    method: str
    variants: tuple
    scope: str


# Python keeps the defining module when the parent package re-exports the class.
_Q = "controllably.Make.Mixture.QInstruments.qinstruments_api.qinstruments_api.QInstrumentsDevice"
_CPAC = "pylabrobot.inheco.cpac.InhecoCPAC"
_TEC = "pylabrobot.inheco.thermoshake.InhecoThermoShake"
_STACK = "pylabrobot.legacy.storage.inheco.incubator_shaker_backend.InhecoIncubatorShakerStackBackend"
_ODTC = "pylabrobot.inheco.odtc.odtc.ODTC"
_SCILA = "pylabrobot.inheco.scila.scila.SCILA"
_SERIAL = "PyLabRobot module serial check at a host-confirmed control-box slot."
_STATUS = "PyLabRobot status only. Model and unit require host confirmation."
_STACK_TYPE = "PyLabRobot legacy type check for a host-confirmed stack slot. No unique unit ID."

MODELS = {
    "inheco-cpac-microplate": Query(_CPAC, "request_device_info", (None, "CPAC Microplate"), _SERIAL),
    "inheco-cpac-ultraflat": Query(_CPAC, "request_device_info", ("inheco_cpac_ultraflat",), _SERIAL),
    "inheco-thermoshake": Query(_TEC, "request_device_info", ("inheco_thermoshake",), _SERIAL),
    "inheco-odtc-96": Query(_ODTC, "request_status", (96,), _STATUS),
    "inheco-odtc-384": Query(_ODTC, "request_status", (384,), _STATUS),
    "inheco-scila": Query(_SCILA, "request_status", (), _STATUS),
}
for _suffix, _values in {
    "mp": ("incubator_mp",),
    "dwp": ("incubator_dwp",),
    "shaker-mp": ("incubator_shaker_mp",),
    "shaker-dwp": ("incubator_shaker_dwp",),
    "mp-dwp": ("incubator_mp", "incubator_dwp"),
}.items():
    MODELS["inheco-single-plate-incubator-" + _suffix] = Query(
        _STACK, "request_incubator_type", _values, _STACK_TYPE)

# Exact article numbers from the vendor's 010.8 product table. A nameplate,
# not an SDK constructor or the serial alone, identifies the model variant.
for _suffix, _part in {
    "bioshake-3000": "2016-0016",
    "bioshake-3000-elm": "2016-0017",
    "bioshake-3000-t-elm": "2016-0517",
    "bioshake-5000-elm": "2016-0022",
    "bioshake-d30-t-elm": "2016-0518",
    "bioshake-q1": "2016-0600",
    "bioshake-q2": "2016-0620",
    "heatplate": "2016-0100",
    "coldplate": "2016-0110",
}.items():
    MODELS["qinstruments-" + _suffix] = Query(
        _Q, "getSerial", (_part,), f"control-lab-ly serial check. Host confirms article {_part}.")


def _arguments(query, handle, serial, part, index):
    cls = type(handle)
    if f"{cls.__module__}.{cls.__qualname__}" != query.cls:
        raise ValueError("wrong SDK class")
    if query.method in ("getSerial", "request_device_info"):
        if (type(serial) is not str or not identified(serial)
                or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", serial)
                or not any(c.isdigit() for c in serial) or not serial.strip("0")
                or re.match(r"^(ERR(OR)?|FAIL(ED)?|NAK|UNKNOWN|NULL|NONE|UNSET)[0-9._-]", serial, re.I)):
            raise ValueError("supply an independent label serial as text")
    elif serial is not None:
        raise ValueError("this status read cannot verify a serial")
    if query.cls == _Q:
        if type(part) is not str or part not in query.variants:
            raise ValueError("the nameplate article must match the selected model")
    elif part is not None:
        raise ValueError("this read cannot verify a part number")
    if query.cls == _STACK:
        if type(index) is not int or not 0 <= index <= 5:
            raise ValueError("confirm the stack index")
        return (index,)
    if query.cls in (_CPAC, _TEC):
        if (type(index) is not int or not 1 <= index <= 6
                or type(getattr(handle, "index", None)) is not int or handle.index != index
                or getattr(handle, "model", "") not in query.variants):
            raise ValueError("model or control-box slot mismatch")
        return (2,)  # request_device_info selector for serial number
    if index is not None:
        raise ValueError("unexpected module index")
    if query.cls == _ODTC and (type(getattr(handle, "variant", None)) is not int
                               or handle.variant not in query.variants):
        raise ValueError("ODTC variant mismatch")
    return ()


async def read_identity(handle, *, hall_id, host_confirmed_hall_id, expected_serial=None,
                        expected_part=None, expected_index=None):
    """Return a serial-match flag, unit type or status, with no raw serial or sample fields."""
    if (type(hall_id) is not str or type(host_confirmed_hall_id) is not str
            or hall_id != host_confirmed_hall_id or hall_id not in MODELS):
        raise ValueError("require a reviewed Hall model confirmed by the host")
    query = MODELS[hall_id]
    args = _arguments(query, handle, expected_serial, expected_part, expected_index)
    try:
        method = getattr(handle, query.method)
        value = await asyncio.to_thread(method) if query.cls == _Q else await method(*args)
    except (asyncio.TimeoutError, TimeoutError):
        raise TransportTimeout("inventory request timed out") from None
    except Exception:
        raise ProtocolError("inventory request failed") from None
    out = {"hall_id": hall_id, "readback": query.method, "identity_source": "host",
           "host_read_utc": datetime.now(timezone.utc).isoformat()}
    if expected_serial is not None:
        if type(value) is not str or value != expected_serial:
            raise ProtocolError("unit serial missing or mismatched")
        out.update(identity_source="host_and_serial_match", serial_match=True)
    elif query.cls == _STACK:
        if type(value) is not str or value not in query.variants:
            raise ProtocolError("unexpected or unknown unit type")
        out["unit_type"] = value
    else:
        if type(value) is not str or value not in (
                "Startup", "Standby", "Idle", "Busy", "InError", "ErrorHandling"):
            raise ProtocolError("unknown or invalid state")
        out["status"] = value
    return out
