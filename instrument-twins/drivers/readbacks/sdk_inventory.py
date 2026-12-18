"""One metadata query on an exclusive host-prepared PyLabRobot session."""

import asyncio
import math
import re

from core import ProtocolError, TransportTimeout
from .device_metadata import Route
from .session_identity import _class, _confirm, _idle, _serial, _version
from ._identifiers import identified

E525 = "beckman-coulter-life-sciences-echo-525"
E650 = "beckman-coulter-life-sciences-echo-650"
FAN = "hamilton-hepa-fan-old-hepa-cap-for-star-starlet"
AGROW = "agrowtek-pump-array-agrowdose-adi-digital-peristaltic-dosing-pumps"
NANO = "thermo-fisher-scientific-nanodrop-1000"
TILT = "hamilton-tilt-module"
ATC = "thermo-fisher-scientific-automated-thermal-cycler-atc"
CIELO = "azure-biosystems-cielo-6"
WASH = "curiox-biosystems-laminar-wash-ht2000"
DUO = "hse-ag-evifluor-duo"

_ECHO = {E525: "Echo 525", E650: "Echo 650"}
_MODELS = {
    FAN: "legacy.only_fans.hamilton_hepa_fan_backend.HamiltonHepaFanBackend",
    AGROW: "agrowpumps.agrow_pump_array.AgrowPumpArray",
    NANO: "thermo_fisher.nanodrop_1000.nanodrop_1000.ThermoFisherNanoDrop1000",
    E525: "labcyte.echo.MedmanEchoDriver",
    E650: "labcyte.echo.MedmanEchoDriver",
    TILT: "legacy.tilting.hamilton_backend.HamiltonTiltModuleBackend",
    ATC: "legacy.thermocycling.thermo_fisher.atc.ATCBackend",
    CIELO: "azure_biosystems.cielo6.Cielo6",
    WASH: "curiox.ht2000.CurioxHT2000",
    DUO: "hse.evifluor.EviFluor",
}


def _exact(value, required):
    return type(value) is str and value == required


def _positive(value):
    return type(value) in (float, int) and 0 < value <= 300 and math.isfinite(value)


def _cielo_id(reply, device_id):
    return (_class(reply) == "pylabrobot.azure_biosystems.cielo6.Cielo6Identity"
            and _exact(reply.device_id, device_id) and _exact(reply.transport, "USB")
            and type(reply.name) is str and identified(reply.name) and len(reply.name) <= 20)


def _binding(h, key, expected):
    """Snapshot the existing binding. Never initialize or reconnect the handle."""
    if _class(h) != "pylabrobot." + _MODELS[key]:
        return None
    if key in _ECHO:
        if (_exact(h.model, _ECHO[key]) and _idle(h._rpc_lock) and h._lock_held is False
                and type(h._token) is str and h._token and _positive(h.timeout)
                and type(h.host) is str and identified(h.host)
                and type(h.rpc_port) is int and 1 <= h.rpc_port <= 65535):
            return (h.host, h.rpc_port, h._rpc_lock, h._token)
        return None
    if key == AGROW:
        if (h.modbus.connected is True and h._keep_alive_thread_active is True
                and h._keep_alive_thread.is_alive() is True
                and type(h.address) is int and 1 <= h.address <= 247
                and type(h.port) is str and identified(h.port)
                and type(h.channels) is list and 1 <= len(h.channels) <= 9
                and all(ch.driver is h and type(ch._channel) is int and ch._channel == i
                        for i, ch in enumerate(h.channels))):
            return (h.modbus, h.port, h.address, len(h.channels))
        return None
    io = h.io
    if key == FAN:
        if (_class(io) == "pylabrobot.io.ftdi.FTDI" and io.ftdi_library == "libftdi"
                and io._vid == 0x0856 and io._pid == 0xAC11 and io._usb_address is None
                and io._dev.closed is False and io._pending_read is None and not io._unread):
            return (io, io._dev)
        return None
    if key == NANO:
        if (h._connected is True and _class(io) == "pylabrobot.io.usb.USB"
                and _class(io.dev) == "usb.core.Device"
                and io._id_vendor == io.dev.idVendor == 0x2457
                and io._id_product == io.dev.idProduct == 0x1002
                and io.read_endpoint.bEndpointAddress == 0x87 and io.write_endpoint.bEndpointAddress == 0x02
                and type(io.dev.iSerialNumber) is int and 1 <= io.dev.iSerialNumber <= 255):
            return (io, io.dev, io.dev.iSerialNumber)
        return None
    if key == ATC:
        if (_class(io) == "pylabrobot.io.socket.Socket" and io._reader.at_eof() is False
                and io._writer.is_closing() is False and _exact(h.bid, "31")
                and type(h.ip) is str and identified(h.ip) and _exact(io._host, h.ip)
                and type(h.port) is int and 1 <= h.port <= 65535 and io._port == h.port
                and h.available_blocks == [0] and h.current_runs == {}):
            return (io, io._reader, io._writer, h.ip, h.port)
        return None
    if (_class(io) != "pylabrobot.io.serial.Serial" or io._ser.is_open is not True
            or type(io.port) is not str or not identified(io.port) or not _exact(io._ser.port, io.port)
            or not _positive(io._ser.timeout) or not _positive(io._ser.write_timeout)):
        return None
    session = (io, io._ser, io.port)
    if key == TILT and _exact(h.com_port, io.port):
        return session
    if key == WASH:
        return session
    if key == DUO and h._connected is True and h._faulted is False and _idle(h._lock):
        return (*session, h._lock)
    if (key == CIELO and h._is_setup is True and _exact(h.device_id, expected)
            and _cielo_id(h.identity, expected) and not h._receive_buffer
            and _idle(h._operation_lock) and _idle(h._request_lock) and _idle(h._run_transition_lock)
            and h._active_program is None and h._active_run_identity is None and h._run_phase.name == "NONE"):
        return (*session, h.identity.name, h._request_lock, h._operation_lock, h._run_transition_lock)
    return None


async def _read(h, key, host, models, name, validate, expected=None):
    _confirm(key, host, models)
    try:
        binding = _binding(h, key, expected)
        method = getattr(h, name)
        valid = binding is not None and asyncio.iscoroutinefunction(method)
    except Exception:
        valid = False
    if not valid:
        raise ValueError("require the expected idle, host-prepared SDK session")
    try:
        reply = await asyncio.wait_for(method(), timeout=10)
        if binding == _binding(h, key, expected) and validate(reply):
            return
    except (asyncio.TimeoutError, TimeoutError, TransportTimeout):
        raise TransportTimeout("SDK metadata request timed out") from None
    except Exception:
        pass
    raise ProtocolError("metadata mismatch, failed request or changed session")


def _receipt(key, source="host", **fields):
    return dict(hall_id=key, hardware_verified=False, identity_source=source, **fields)


def _inventory_value(h, key, host, check):
    _confirm(key, host, (FAN, AGROW, NANO))
    try:
        binding = _binding(h, key, None)
    except Exception:
        binding = None
    if binding is None:
        raise ValueError("require a bound session and supported SDK metadata")
    try:
        if check() and binding == _binding(h, key, None):
            return
    except (TimeoutError, TransportTimeout):
        raise TransportTimeout("inventory read timed out") from None
    except Exception:
        pass
    raise ProtocolError("inventory unavailable, mismatch or changed session")


def read_fan(handle, *, hall_id, host_confirmed_hall_id, expected_bridge_serial):
    _confirm(hall_id, host_confirmed_hall_id, (FAN,))
    _serial(expected_bridge_serial)
    _inventory_value(handle, hall_id, host_confirmed_hall_id,
                     lambda: _exact(handle.io.device_id, expected_bridge_serial))
    return _receipt(hall_id, "sdk_cache", bridge_serial_match=True)


def read_agrow(handle, *, hall_id, host_confirmed_hall_id, expected_channels):
    _confirm(hall_id, host_confirmed_hall_id, (AGROW,))
    if type(expected_channels) is not int or not 1 <= expected_channels <= 9:
        raise ValueError("require the independently confirmed number of channels")

    def check():
        channels = handle.num_channels
        return type(channels) is int and channels == expected_channels == len(handle.channels)

    _inventory_value(handle, hall_id, host_confirmed_hall_id, check)
    return _receipt(hall_id, "sdk_cache", channel_count=expected_channels)


def read_nano(handle, *, hall_id, host_confirmed_hall_id, expected_usb_serial):
    _confirm(hall_id, host_confirmed_hall_id, (NANO,))
    _serial(expected_usb_serial)
    _inventory_value(handle, hall_id, host_confirmed_hall_id,
                     lambda: _exact(handle.io.dev.serial_number, expected_usb_serial))
    return _receipt(hall_id, "sdk_cache", usb_serial_match=True)


async def read_echo(handle, *, hall_id, host_confirmed_hall_id, expected_serial):
    _serial(expected_serial)

    def match(info):
        return (_class(info) == "pylabrobot.labcyte.echo.EchoInstrumentInfo"
                and _exact(info.model, _ECHO[hall_id]) and _exact(info.serial_number, expected_serial)
                and type(info.raw) is dict and _exact(info.raw.get("Model"), info.model)
                and _exact(info.raw.get("SerialNumber"), expected_serial))

    await _read(handle, hall_id, host_confirmed_hall_id, _ECHO, "get_instrument_info", match)
    return _receipt(hall_id, "sdk_reply", serial_match=True, model_match=True)


async def read_atc(handle, *, hall_id, host_confirmed_hall_id):
    await _read(handle, hall_id, host_confirmed_hall_id, (ATC,), "get_block_id",
                lambda value: _exact(value, "31"))
    return _receipt(hall_id, block_id="31")


async def read_tilt(handle, *, hall_id, host_confirmed_hall_id, expected_frame):
    if type(expected_frame) is not str or not re.fullmatch(r"T1REer00(?:\r\n)?", expected_frame):
        raise ValueError("require a supported independent reference frame")
    await _read(handle, hall_id, host_confirmed_hall_id, (TILT,), "tilt_request_error",
                lambda value: _exact(value, expected_frame))
    return _receipt(hall_id, error_frame_match=True)


async def read_cielo(handle, *, hall_id, host_confirmed_hall_id, expected_device_id):
    _serial(expected_device_id, limit=8)
    if len(expected_device_id) != 8 or expected_device_id == "99999999":
        raise ValueError("require a unit-specific device ID")
    await _read(handle, hall_id, host_confirmed_hall_id, (CIELO,), "request_identity",
                lambda value: (_cielo_id(value, expected_device_id)
                               and value.name == handle.identity.name), expected_device_id)
    return _receipt(hall_id, "sdk_reply", device_id_match=True)


async def read_curiox(handle, *, hall_id, host_confirmed_hall_id):
    def valid(value):
        return (type(value) is tuple and len(value) == 3 and _exact(value[0], "ready")
                and _exact(value[1], "operation") and value[2] is None)

    await _read(handle, hall_id, host_confirmed_hall_id, (WASH,), "ping", valid)
    return _receipt(hall_id, reported_status="ready")


async def read_duo(handle, *, hall_id, host_confirmed_hall_id, expected_firmware):
    if not _version(expected_firmware):
        raise ValueError("require an independent dotted firmware version")
    await _read(handle, hall_id, host_confirmed_hall_id, (DUO,), "get_firmware_version",
                lambda value: _exact(value, expected_firmware))
    return _receipt(hall_id, firmware=expected_firmware)


_SDK = "https://github.com/PyLabRobot/pylabrobot/blob/"
_BASE = _SDK + "757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/"
ROUTES = {
    FAN: Route("sdk_readback", read_fan, "Legacy HEPA cap libftdi bridge serial from SDK cache only.",
               _BASE + "io/ftdi.py#L716-L750",
               "Check the bridge label and host mapping to the HEPA unit. No fan-state readback."),
    AGROW: Route("sdk_readback", read_agrow, "AgrowDose channel count from SDK setup cache only.",
                 _BASE + "agrowpumps/agrow_pump_array.py#L86-L94",
                 "Compare the connected array and its independently confirmed channel count."),
    NANO: Route("sdk_readback", read_nano, "NanoDrop 1000 USB serial descriptor if exposed. May be cached.",
                _BASE + "io/usb.py#L353-L361",
                "Check the USB serial and host mapping to the exact NanoDrop. No instrument status."),

    **{key: Route("sdk_readback", read_echo, model + " Medman model and serial comparison only.",
                  _SDK + "049d54755c0f559617bcc56771997532da934f42/pylabrobot/labcyte/echo.py#L1953-L1965",
                  "Check the Medman model and serial against the physical unit label.")
       for key, model in _ECHO.items()},
    ATC: Route("sdk_readback", read_atc, "ATC block type 31 only. Host confirms the instrument.",
               _BASE + "legacy/thermocycling/thermo_fisher/thermo_fisher_thermocycler.py#L649-L653",
               "Compare block type and model with the host inventory and local display."),
    TILT: Route("sdk_readback", read_tilt, "Conditional Tilt Module error frame comparison only.",
                _BASE + "legacy/tilting/hamilton_backend.py#L149-L156",
                "Require a known-good error reply for this exact firmware and port."),
    CIELO: Route("sdk_readback", read_cielo, "Cielo 6 USB device ID and cached name comparison.",
                 _SDK + "7fdcab9649f9588670e7b3bf5822611e2d5298bf/pylabrobot/azure_biosystems/cielo6.py#L1491-L1493",
                 "Confirm an exclusive USB session and the unit's eight-character ID."),
    WASH: Route("sdk_readback", read_curiox, "Curiox HT2000 SDK ready status in operation mode only.",
                _BASE + "curiox/ht2000.py#L257-L267",
                "Compare the indicated status with the same unit's display and firmware."),
    DUO: Route("sdk_readback", read_duo, "eviFluor Duo exact dotted firmware comparison only.",
               _SDK + "fa6733c4b3c168d73781c5881fa658ac48eeb399/pylabrobot/hse/evifluor.py#L275-L277",
               "Compare with the independently recorded version for this exact unit."),
}
