"""One read per caller-supplied PyLabRobot handle. No setup, writes, scans or retries."""

import asyncio
import math
import re
import struct
from datetime import datetime, timezone
from typing import NamedTuple

from ._identifiers import identified
from core import ProtocolError, TransportTimeout


PIN = "757081535b9897dc0de94cd946c90e6ee9ab6d18"


class Query(NamedTuple):
    cls: str
    method: str
    field: str
    variant: str = ""


# FQCN, one reviewed method, output field, optional independent variant check.
MODELS = {
    "agilent-benchcel-4r": Query("agilent.benchcel.benchcel.BenchCel4R", "request_arm_pose", "gripper_position_raw"),
    "agilent-vspin-access2-loader": Query("agilent.vspin.access2.Access2Driver", "request_firmware_version", "firmware"),
    "azenta-life-sciences-xpeel-automated-plate-seal-remover": Query("azenta.xpeel.XPeel", "request_status", "error_codes"),
    "byonoy-luminescence-96-automate": Query("byonoy.luminescence_96.ByonoyLuminescence96", "request_api_version", "api_version"),
    "kbiosystems-ultraseal-pro": Query("kbiosystems.ultraseal_pro.KBiosystemsUltrasealPRO", "request_temperature", "temperature_c"),
    "kbiosystems-ultraseal-xt-pro": Query("kbiosystems.ultraseal_xt_pro.KBiosystemsUltrasealXTPro", "request_temperature", "temperature_c"),
    "li-cor-odyssey-classic": Query("li_cor.odyssey.odyssey.OdysseyClassic", "request_status", "scanner_state"),
    "opentrons-flex": Query("opentrons.flex.flex.Flex", "get_health", "software_version", "OT-3 Standard"),
    "opentrons-ot-2": Query("opentrons.ot2.ot2.OT2", "get_health", "software_version", "OT-2 Standard"),
    "agilent-el406": Query("agilent.biotek.el406.el406.EL406", "request_serial_number", "serial_match"),
    "agilent-plateloc-thermal-microplate-sealer": Query("agilent.plateloc.plateloc.PlateLoc", "request_cycle_complete", "cycle_flag"),
    "agilent-vspin": Query("agilent.vspin.vspin.VSpin", "request_tachometer", "signed_rpm"),
    "azenta-life-sciences-a4s-automated-roll-heat-sealer": Query("azenta.a4s.A4S", "request_current_temperature", "temperature_c"),
    "azenta-life-sciences-fluidx-intellixcap-96": Query("azenta.fluidx.intellixcap96.FluidXIntelliXcap96", "request_firmware_versions", "versions"),
    "btx-gemini-x2": Query("thermo_fisher.btx.gemini.X2.gemini_x2.BTXGeminiX2", "request_serial_number", "serial_match"),
    "byonoy-absorbance-96-automate": Query("byonoy.absorbance_96.ByonoyAbsorbance96", "request_available_absorbance_wavelengths", "available_nm"),
    "highres-biosolutions-lidvalet": Query("high_res.lid_valet.HighResLidValet", "request_firmware_version", "firmware"),
    "kbioscience-kube": Query("kbioscience.kube.KBioscienceKUBE", "request_firmware_version", "firmware"),
    "kbiosystems-ultraseal-epro": Query("kbiosystems.ultraseal_epro.KBiosystemsUltrasealEPRO", "request_firmware_version", "firmware"),
    "mettler-toledo-industrial-weighing-terminals-and-scales-with-mt-sics":
        Query("mettler_toledo.scales.driver.MTSICSDriver", "request_serial_number", "serial_match"),
}
for _serie in ("300", "3000", "5000"):
    MODELS["thermo-fisher-scientific-alps-" + _serie] = Query(
        f"thermo_fisher.alps.alps{_serie}.ThermoScientificALPS{_serie}",
        "request_temperature", "temperature_c")
for _name, _label in {"2-c425": "C2C_425", "2-c450-shake": "C2C_450_SHAKE",
                      "5c": "C5C", "6000": "C6000", "6002": "C6002"}.items():
    MODELS["thermo-fisher-scientific-cytomat-" + _name] = Query(
        "legacy.storage.cytomat.cytomat.CytomatBackend", "get_temperature", "temperature_c", _label)


def _version(value):
    if (not isinstance(value, str) or value != value.strip()
            or not re.fullmatch(r"[ -~]{1,128}", value) or not re.search("[0-9]", value)
            or re.search(r"\b(?:ERR(?:OR)?|FAIL(?:ED)?|NAK)\b", value, re.I)):
        raise ProtocolError("unexpected version response")
    return value


def _check(query, value, serial):
    field = query.field
    if field == "error_codes" and type(value) is tuple and len(value) == 3:
        if all(type(v) is int and 0 <= v <= 99 for v in value):
            return list(value)
    if field == "api_version" and type(value) is int and 0 <= value < 2**32:
        return value
    if field == "scanner_state":
        state = getattr(value, "state", None)
        if type(state) is str and state in ("Idle", "Configured", "Initializing", "Scanning",
                                             "Paused", "Stopped", "Completed", "Failed"):
            return state
    if field == "gripper_position_raw":
        position = getattr(value, "gripper_position", None)
        payload = getattr(value, "raw_payload", None)
        if (type(payload) is bytes and len(payload) == 66
                and type(position) is float and math.isfinite(position)):
            if position == struct.unpack_from("<f", payload, 28)[0]:
                return position
    if field == "serial_match":
        if not isinstance(value, str) or value != serial:
            raise ProtocolError("unit serial mismatch")
        return True
    if field == "software_version":
        if getattr(value, "model", None) != query.variant or getattr(value, "serial_number", None) != serial:
            raise ProtocolError("robot identity missing or mismatched")
        return _version(getattr(value, "software_version", None))
    if field == "firmware":
        return _version(value)
    if field == "versions":
        parts = {name: getattr(value, name, None) for name in ("unit", "touchscreen", "light_curtain")}
        if all(isinstance(s, str) and re.fullmatch("[0-9]{4}", s) for s in parts.values()):
            return parts
    if field == "available_nm":
        if (type(value) is list and 1 <= len(value) <= 30
                and all(type(n) in (float, int) and 0 < n <= 32767 for n in value)):
            return list(value)
    if field == "cycle_flag" and type(value) is bool:
        return value
    if query.cls.startswith("kbiosystems.") and field == "temperature_c" and type(value) is not int:
        raise ProtocolError("expected an integer temperature from the sealer SDK")
    if field in ("temperature_c", "signed_rpm") and type(value) in (float, int):
        if abs(value) <= 1e308 and math.isfinite(value) and (field != "temperature_c" or value >= -273.15):
            return value
    raise ProtocolError(f"invalid {field} readback")


async def read_status(handle, *, hall_id, host_confirmed_hall_id, expected_serial=None):
    """Use a preselected, site-authorized SDK handle. Return no sample or serial fields."""
    if not isinstance(hall_id, str) or hall_id not in MODELS or host_confirmed_hall_id != hall_id:
        raise ValueError("require a reviewed model confirmed by the operator")
    query = MODELS[hall_id]
    cls = type(handle)
    if f"{cls.__module__}.{cls.__qualname__}" != "pylabrobot." + query.cls:
        raise ValueError("wrong PyLabRobot SDK class")
    if query.method == "get_temperature" and getattr(getattr(handle, "model", None), "value", None) != query.variant:
        raise ValueError("wrong or unsupported Cytomat model")
    serial_check = query.field in ("serial_match", "software_version")
    if serial_check:
        if not identified(expected_serial) or " " in expected_serial:
            raise ValueError("supply a serial from the device label")
    elif expected_serial is not None:
        raise ValueError("this readback cannot verify a serial")
    try:
        value = await getattr(handle, query.method)()
    except (asyncio.TimeoutError, TimeoutError) as exc:
        raise TransportTimeout("status request timed out") from exc
    except Exception as exc:
        raise ProtocolError("status request failed") from exc
    return {"hall_id": hall_id, "readback": query.method, "hardware_verified": False,
            "identity_source": "serial_match" if serial_check else "host",
            query.field: _check(query, value, expected_serial),
            "host_read_utc": datetime.now(timezone.utc).isoformat()}
