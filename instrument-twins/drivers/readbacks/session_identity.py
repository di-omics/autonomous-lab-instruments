"""Version and identity comparisons on exclusive, already established SDK sessions."""

import asyncio
import re

from core import ProtocolError, TransportTimeout
from ._identifiers import identified
from .device_metadata import Route

BRAVO = "agilent-bravo-automated-liquid-handling-platform"
MULTIFLO = "agilent-multiflo"
FX = "agilent-multiflo-fx"
CERTUS = "fritz-gyger-certus-flex"
COMBI = "thermo-fisher-scientific-multidrop-combi"

_SDK = "https://github.com/PyLabRobot/pylabrobot/blob/"
_LHC = "pylabrobot.agilent.biotek.lhc."
_LHC_SOURCE = _SDK + "9f78688ee04e7d65602408f9bc19046e3d04ee2d/pylabrobot/agilent/biotek/lhc/devices/"
_FAMILIES = {MULTIFLO: ("multiflo.MultiFlo", "MULTIFLO"), FX: ("multiflo_fx.MultiFloFX", "MULTIFLO_FX")}
_BRAVO = "pylabrobot.agilent.bravo.controllers."
_CERTUS = "pylabrobot.gyger.certus_flex."
_COMBI = "pylabrobot.bulk_dispensers.thermo_scientific.multidrop_combi.backend.MultidropCombiBackend"


def _class(obj):
    return type(obj).__module__ + "." + type(obj).__qualname__


def _confirm(hall_id, host_id, models):
    if type(hall_id) is not str or type(host_id) is not str or hall_id != host_id or hall_id not in models:
        raise ValueError("confirm the selected instrument model")


def _serial(value, limit=64):
    if (type(value) is not str or not identified(value) or len(value) > limit
            or not re.fullmatch(r"[A-Za-z0-9]+(?:[-.][A-Za-z0-9]+)*", value)
            or not value.replace("-", "").replace(".", "").strip("0")):
        raise ValueError("require an independent unit serial")


def _version(value):
    return type(value) is str and re.fullmatch(r"[0-9]{1,8}(?:\.[0-9]{1,8}){1,3}", value) is not None


def _idle(lock):
    return isinstance(lock, asyncio.Lock) and not lock.locked()


async def _query(method, *args):
    try:
        return await method(*args)
    except (asyncio.TimeoutError, TimeoutError, TransportTimeout):
        raise TransportTimeout("serial identity query timed out") from None
    except Exception:
        raise ProtocolError("serial identity query failed") from None


def _multiflo_open(handle, key, link, transport):
    suffix, family = _FAMILIES[key]
    try:
        runtime = handle._runtime
        return (_class(handle) == _LHC + "devices." + suffix
                and runtime.link is link and link._io is transport and transport is not None
                and link.is_open is True and link.family is handle.family and handle.family.name == family
                and runtime.reported_settings is not None and runtime.in_batch is False
                and runtime.aborting is False and _idle(runtime.port) and _idle(link._exchange))
    except AttributeError:
        return False


async def read_multiflo(handle, *, hall_id, host_confirmed_hall_id, expected_serial):
    """Compare one freshly queried serial. These two variants share a method, not a binding."""
    _confirm(hall_id, host_confirmed_hall_id, _FAMILIES)
    _serial(expected_serial, limit=24)
    link = getattr(getattr(handle, "_runtime", None), "link", None)
    transport = getattr(link, "_io", None)
    if not _multiflo_open(handle, hall_id, link, transport):
        raise ValueError("require the idle MultiFlo variant on a dedicated link")
    reply = await _query(getattr(handle, "get_serial_number", None))
    if (not _multiflo_open(handle, hall_id, link, transport)
            or type(reply) is not str or reply != expected_serial):
        raise ProtocolError("changed MultiFlo session or unexpected unit serial")
    return dict(hall_id=hall_id, serial_match=True, identity_source="sdk_reply", hardware_verified=False)


def _certus_open(handle, client, socket, serial):
    try:
        return (_class(handle) == _CERTUS + "device.CertusFlex" and handle._inco is client
                and _class(client) == _CERTUS + "_inco.Inco" and client._connected is True
                and socket is not None and client.io is socket
                and type(handle.serial_number) is str and handle.serial_number == serial
                and handle._active_run is None and handle._idle_run is None
                and _idle(handle._operation_lock) and _idle(client._lock))
    except AttributeError:
        return False


async def read_certus(handle, *, hall_id, host_confirmed_hall_id, expected_serial):
    """Recheck the serial property only on the TCP INCO variant used by the SDK."""
    _confirm(hall_id, host_confirmed_hall_id, (CERTUS,))
    _serial(expected_serial)
    client = getattr(handle, "_inco", None)
    socket = getattr(client, "io", None)
    if not _certus_open(handle, client, socket, expected_serial):
        raise ValueError("confirm an idle CERTUS FLEX TCP session with a matching cached identity")
    reply = await _query(getattr(client, "get_string", None), "Machine.Entity.Dispenser.Act.Serialnumber")
    if (not _certus_open(handle, client, socket, expected_serial)
            or type(reply) is not str or reply != expected_serial):
        raise ProtocolError("changed CERTUS FLEX session or unexpected unit serial")
    return dict(hall_id=hall_id, serial_match=True, identity_source="sdk_reply", hardware_verified=False)


def _bravo_open(handle, transport, expected):
    try:
        cache = handle.firmware_version
        return (_class(handle) == _BRAVO + "agile.AgileController" and handle.model_name == "Bravo"
                and transport is not None and handle._transport is transport
                and handle._comm.transport is transport and handle.is_connected is True
                and _class(cache) == _BRAVO + "base.FirmwareVersion"
                and type(cache.master) is str and cache.master == expected)
    except AttributeError:
        return False


def read_bravo(handle, *, hall_id, host_confirmed_hall_id, expected_firmware):
    """Check only the master controller version. No unit identifier in this reply."""
    _confirm(hall_id, host_confirmed_hall_id, (BRAVO,))
    transport = getattr(handle, "_transport", None)
    if not _version(expected_firmware) or not _bravo_open(handle, transport, expected_firmware):
        raise ValueError("confirm a legacy Agile controller and its cached master firmware")
    previous = handle.firmware_version
    try:
        reply = handle.get_firmware_version()
    except (TimeoutError, TransportTimeout):
        raise TransportTimeout("Bravo firmware query timed out") from None
    except Exception:
        raise ProtocolError("Bravo firmware query failed") from None
    # The SDK stores the returned object in the controller. A stale cache is inconclusive.
    if (reply is previous or not _bravo_open(handle, transport, expected_firmware)
            or handle.firmware_version is not reply):
        raise ProtocolError("unexpected Bravo master firmware or changed controller")
    return dict(hall_id=hall_id, master_firmware=expected_firmware, identity_source="host",
                hardware_verified=False)


def _combi_open(handle, port):
    try:
        return (_class(handle) == _COMBI and handle.io._ser is port and port.is_open is True
                and _idle(handle._command_lock))
    except AttributeError:
        return False


def read_combi_cache(handle, *, hall_id, host_confirmed_hall_id, expected_serial):
    """get_version() reads the existing setup cache. Never enter remote mode."""
    _confirm(hall_id, host_confirmed_hall_id, (COMBI,))
    _serial(expected_serial)
    port = getattr(getattr(handle, "io", None), "_ser", None)
    if not _combi_open(handle, port):
        raise ValueError("confirm an open Multidrop Combi session")
    try:
        info = handle.get_version()
    except Exception:
        raise ProtocolError("Multidrop Combi cache unavailable") from None
    if (not _combi_open(handle, port) or type(info) is not dict
            or set(info) != {"instrument_name", "serial_number", "firmware_version"}
            or type(info["instrument_name"]) is not str or info["instrument_name"] != "MultidropCombi"
            or type(info["serial_number"]) is not str or info["serial_number"] != expected_serial
            or not _version(info["firmware_version"])):
        raise ProtocolError("invalid Multidrop Combi cache or changed session")
    return dict(hall_id=hall_id, serial_match=True, firmware=info["firmware_version"],
                identity_source="sdk_cache", hardware_verified=False)


ROUTES = {
    BRAVO: Route("sdk_readback", read_bravo,
                 "Legacy Bravo Agile master firmware only. Host confirms unit and expected version.",
                 _SDK + "b968148ecf1307259cb4958d91b81e5d9344d72e/pylabrobot/agilent/bravo/controllers/agile.py#L541-L564",
                 "Compare the controller family and master firmware with the host's independent service record."),
    MULTIFLO: Route("sdk_readback", read_multiflo,
                    "BioTek MultiFlo serial match on a dedicated PyLabRobot link. Excludes FX.",
                    _LHC_SOURCE + "multiflo.py#L362-L372",
                    "Compare the returned serial with the MultiFlo label and record the SDK revision."),
    FX: Route("sdk_readback", read_multiflo,
              "BioTek MultiFlo FX serial match on a dedicated PyLabRobot link. Excludes base MultiFlo.",
              _LHC_SOURCE + "multiflo_fx.py#L385-L395",
              "Compare the FX serial with the unit label and verify the configured family."),
    CERTUS: Route("sdk_readback", read_certus,
                  "CERTUS FLEX serial match against the host label and TCP INCO session cache. Excludes UDP.",
                  _SDK + "757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/gyger/certus_flex/device.py#L324-L335",
                  "Confirm the INCO target and compare the fresh serial with the label and connection cache."),
    COMBI: Route("sdk_readback", read_combi_cache,
                 "PyLabRobot Multidrop Combi cached serial and firmware only. No fresh query.",
                 _SDK + "31998a7cd1440bc76c6cf415c410566ddb1464a3/pylabrobot/bulk_dispensers/thermo_scientific/multidrop_combi/queries.py#L13-L23",
                 "Check the setup record against the independent unit label and current firmware display."),
}
