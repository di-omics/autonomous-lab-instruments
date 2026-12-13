"""One conditional readback on an existing optical-reader handle. No lifecycle methods."""

import asyncio
import re

from core import ProtocolError, TransportTimeout

from . import softmax_status
from ._identifiers import identified


SOFTMAX = {
    "molecular-devices-spectramax-abs-plus": "AbsPlus",
    "molecular-devices-spectramax-id3": "SpectraMax iD3",
}
ABS96 = "byonoy-absorbance-96"
L96 = "byonoy-luminescence-96"
MODELS = (*SOFTMAX, ABS96, L96)
_L96_CLASS = "pylabrobot.byonoy.luminescence_96.ByonoyLuminescence96"
_TIMEOUTS = (TimeoutError, asyncio.TimeoutError, TransportTimeout)


def _confirm(hall_id, host_confirmed_hall_id, allowed):
    if (type(hall_id) is not str or hall_id not in allowed
            or type(host_confirmed_hall_id) is not str or host_confirmed_hall_id != hall_id):
        raise ValueError("host must independently confirm the exact reader variant")


def _softmax(handle, hall_id, *, reader_token, host_confirmed_guide, timeout_s=5):
    # The revision E spelling differs from D. Never call SetReader.
    if (type(host_confirmed_guide) is not str or host_confirmed_guide != "5049094 E"
            or type(reader_token) is not str or reader_token != SOFTMAX[hall_id]):
        raise ValueError("require the exact revision E reader token and host-confirmed guide")
    if type(timeout_s) not in (int, float) or not 0 < timeout_s <= 60:
        raise ValueError("invalid callback deadline")
    assembly = "SoftMaxPro.AutomationClient"
    try:
        cls = handle.GetType()
        matches = (cls.FullName == assembly + ".SMPAutomationClient"
                   and cls.Assembly.GetName().Name == assembly)
    except Exception:
        raise ValueError("require a SoftMax Pro .NET client") from None
    if not matches:
        raise ValueError("unexpected SoftMax Pro client type or assembly")
    try:
        key, value = softmax_status._query(handle, timeout_s)
    except _TIMEOUTS:
        raise TransportTimeout("status request timed out") from None
    except Exception:
        raise ProtocolError("failed or ambiguous status event") from None
    return {"command_id": key, "status": value}


def _manual_serial(line, *, expected_serial, host_confirmed_bare_serial):
    # Bare serial payload is a local profile. The published sample only establishes
    # command framing. The host must independently confirm the exact reply shape.
    if (host_confirmed_bare_serial is not True or type(expected_serial) is not str
            or not identified(expected_serial)
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{2,39}", expected_serial)
            or not any(c in "123456789" for c in expected_serial)):
        raise ValueError("require prior confirmation of a bare reply and an independent unit serial")
    try:
        opened = line.is_open
        limits = (line.timeout, line.write_timeout)
    except Exception:
        raise ValueError("unavailable serial transport metadata") from None
    if opened is not True or not all(type(t) in (int, float) and 0 < t <= 5 for t in limits):
        raise ValueError("require an open, bounded, exclusive line")
    command = b"!SN()\r\n"
    expected = command + expected_serial.encode("ascii") + b"\r\n#SN()\r\n"
    try:
        pending = line.in_waiting
        if type(pending) is not int or pending != 0:
            raise ProtocolError("input pending")
        n = line.write(command)
        if type(n) is not int or n != len(command):
            raise ProtocolError("incomplete write")
        reply = line.read_until(b"#SN()\r\n", size=len(expected))
        pending = line.in_waiting
    except _TIMEOUTS:
        raise TransportTimeout("serial request timed out") from None
    except Exception:
        raise ProtocolError("serial request failed") from None
    if type(reply) is not bytes or reply != expected or type(pending) is not int or pending:
        raise ProtocolError("unexpected serial reply")
    return {"serial_match": True}


def read_status(handle, *, hall_id, host_confirmed_hall_id, **evidence):
    """Read revision E SoftMax status or compare a manual Absorbance 96 serial."""
    _confirm(hall_id, host_confirmed_hall_id, (*SOFTMAX, ABS96))
    if hall_id == ABS96:
        fields = _manual_serial(handle, **evidence)
    else:
        fields = _softmax(handle, hall_id, **evidence)
    return {"hall_id": hall_id, "identity_source": "host", "hardware_verified": False, **fields}


async def read_l96_status(handle, *, hall_id, host_confirmed_hall_id):
    """API version on the standard L96 resource. L96A shares its class and is excluded."""
    _confirm(hall_id, host_confirmed_hall_id, (L96,))
    cls = type(handle)
    if f"{cls.__module__}.{cls.__qualname__}" != _L96_CLASS:
        raise ValueError("require the standard L96 reader class")
    try:
        pickup = handle.preferred_pickup_location
    except Exception:
        raise ValueError("unavailable L96 resource metadata") from None
    if pickup is not None:
        raise ValueError("require an unmodified PyLabRobot standard L96 reader resource")
    try:
        sizes = (handle.get_size_x(), handle.get_size_y(), handle.get_size_z())
    except Exception:
        raise ValueError("missing resource geometry") from None
    if (any(type(t) not in (int, float) for t in sizes) or sizes != (139.7, 97.5, 35)):
        raise ValueError("unexpected resource variant")
    try:
        version = await handle.request_api_version()
    except _TIMEOUTS:
        raise TransportTimeout("API version timed out") from None
    except Exception:
        raise ProtocolError("API version request failed") from None
    if type(version) is not int or not 0 < version < 2**32 - 1:
        raise ProtocolError("unexpected API version")
    return {"hall_id": hall_id, "identity_source": "host", "hardware_verified": False,
            "api_version": version}
