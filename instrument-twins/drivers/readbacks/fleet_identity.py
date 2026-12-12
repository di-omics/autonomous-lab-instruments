"""Passive inventory on caller-supplied PyLabRobot objects. No setup or control."""
import asyncio
from datetime import date, datetime, timezone
from enum import IntFlag
from typing import NamedTuple

from core import ProtocolError, TransportTimeout
from ._identifiers import identified
from .plr_status import _version


class Query(NamedTuple):
    cls: str
    method: str
    field: str
    variant: str = ""

    @property
    def scope(self):
        suffix = f" ({self.variant})" if self.variant else ""
        return (f"PyLabRobot {self.method}, {self.field} only{suffix}. "
                "Requires a matching host-confirmed unit. No control operations.")


MODELS = {
    "agilent-vspin-access2-loader": Query("agilent.vspin.access2.Access2Driver", "request_firmware_version", "firmware"),
    "bigbear-orbital-shaker": Query("big_bear.orbital_shaker.BigBearOrbitalShaker", "get_serial_number", "serial_match", "single unit"),
    "azenta-life-sciences-xpeel-automated-plate-seal-remover":
        Query("azenta.xpeel.XPeel", "request_status", "status_codes"),
    "byonoy-luminescence-96-automate":
        Query("byonoy.luminescence_96.ByonoyLuminescence96", "request_api_version", "api_version"),
    "formulatrix-lc3-chip-carousel":
        Query("formulatrix.mantis.driver.master.MantisDriver", "request_firmware_version", "firmware", "LC3"),
    "hamilton-microlab-prep": Query("hamilton.prep.driver.master.PrepDriver", "request_firmware_version", "firmware"),
    "highres-biosolutions-microspin":
        Query("legacy.centrifuge.highres.microspin_backend.MicroSpinBackend", "request_version", "version_report"),
    "molecular-devices-spectramax-plus-384": Query(
        "molecular_devices.spectramax.spectramax_384_plus.SpectraMax384Plus", "request_firmware_version", "version_tokens"),
    "tecan-spark-20m": Query("legacy.plate_reading.tecan.spark20m.controls.config_control.ConfigControl",
                            "get_config_sap_instrument_serial_number", "serial_match"),
}
for _name in ("Ambi", "Steri", "Tundra"):
    MODELS["highres-biosolutions-" + _name.lower() + "store"] = Query(
        f"high_res.sample_storage.{_name.lower()}_store.{_name}Store", "request_version", "version_report", _name + "Store")
for _model in ("v3", "v4"):
    MODELS["formulatrix-mantis-" + _model] = Query(
        "formulatrix.mantis.driver.master.MantisDriver", "request_firmware_version", "firmware", _model)
for _frame in ("star", "starlet", "starplus"):
    MODELS["hamilton-microlab-" + _frame] = Query(
        "hamilton.star.driver.master.STARDriver", "request_firmware_version", "firmware_build", _frame)
for _name, _variant in (("pro", "PRO"), ("xt-pro", "XTPro")):
    MODELS["kbiosystems-ultraseal-" + _name] = Query(
        f"kbiosystems.ultraseal_{_name.replace('-', '_')}.KBiosystemsUltraseal{_variant}",
        "request_status", "status_mask", f"Ultraseal{_variant}Status")
for _suffix, _model in (("", ""), ("-gen1", "magneticModuleV1"), ("-gen2", "magneticModuleV2")):
    MODELS["opentrons-magnetic-module" + _suffix] = Query(
        "opentrons.ot2.ot2.OT2", "list_connected_modules", "module_model", _model)


def _serial(value, expected):
    if type(value) is not str or value != expected:
        raise ProtocolError("reported identity is missing or mismatched")
    return True


def _parse(q, obj, serial):
    if q.field == "serial_match":
        return _serial(obj, serial)
    if q.field == "firmware":
        return _version(obj)
    if q.field == "firmware_build":
        if type(obj) is tuple and len(obj) == 2 and type(obj[1]) is date:
            return {"version": _version(obj[0]), "reported_date": obj[1].isoformat()}
    elif q.field == "version_tokens":
        if type(obj) is list and 1 <= len(obj) <= 12 and all(identified(x) for x in obj):
            return _version(" ".join(obj))
    elif q.field == "status_codes":
        if type(obj) is tuple and len(obj) == 3 and all(type(x) is int and 0 <= x <= 255 for x in obj):
            return list(obj)
    elif q.field == "status_mask":
        if (isinstance(obj, IntFlag) and type(obj).__name__ == q.variant and
                type(obj).__module__ == "pylabrobot." + q.cls.rpartition(".")[0] and 0 <= int(obj) <= 255):
            return int(obj)
    elif q.field == "api_version":
        if type(obj) is int and 0 < obj < 2**32:
            return obj
    elif q.field == "version_report":
        if q.variant:
            if getattr(obj, "product_name", None) != q.variant:
                raise ProtocolError("wrong product in version report")
            _serial(getattr(obj, "serial_number", None), serial)
            return _version(getattr(obj, "firmware_version", None))
        if type(obj) is dict:
            _serial(obj.get("Serial Number"), serial)
            return _version(obj.get("Version"))
    elif q.field == "module_model" and type(obj) is tuple:
        matches = [m for m in obj if getattr(m, "serial_number", None) == serial]
        if len(matches) == 1:
            model = getattr(matches[0], "model", None)
            if model in ("magneticModuleV1", "magneticModuleV2") and (not q.variant or model == q.variant):
                return model
    raise ProtocolError(f"invalid {q.field} response")


async def read_identity(handle, *, hall_id, host_confirmed_hall_id, expected_serial=None):
    """Read one SDK field. Status values are uninterpreted, never a ready signal."""
    if type(hall_id) is not str or hall_id not in MODELS or host_confirmed_hall_id != hall_id:
        raise ValueError("the selected Hall ID requires host confirmation")
    q = MODELS[hall_id]
    cls = type(handle)
    if f"{cls.__module__}.{cls.__qualname__}" != "pylabrobot." + q.cls:
        raise ValueError("SDK class does not match the reviewed source")
    needs_serial = q.field in {"serial_match", "version_report", "module_model"}
    if needs_serial and (not identified(expected_serial) or " " in expected_serial):
        raise ValueError("supply a separate identity from the device label")
    if not needs_serial and expected_serial is not None:
        raise ValueError("this readback cannot verify a serial")
    if q.variant == "single unit" and (type(getattr(handle, "num_shakers", None)) is not int or handle.num_shakers != 1):
        raise ValueError("only a single attached unit is supported")
    kwargs = {"board": 12} if q.variant == "LC3" else {}
    try:
        result = await getattr(handle, q.method)(**kwargs)
    except (asyncio.TimeoutError, TimeoutError) as exc:
        raise TransportTimeout("inventory request timed out") from exc
    except Exception as exc:
        raise ProtocolError("inventory request failed") from exc
    return {"hall_id": hall_id, "readback": q.method, q.field: _parse(q, result, expected_serial),
            "identity_source": "host_and_serial" if needs_serial else "host",
            "host_read_utc": datetime.now(timezone.utc).isoformat()}
