"""Status reads on already-connected, host-confirmed PyLabRobot sessions."""
import asyncio
import math
from typing import NamedTuple
from core import ProtocolError, TransportTimeout
from ._identifiers import identified


class Query(NamedTuple):
    cls: str
    method: str
    scope: str


STAR = "hamilton-microlab-ngs-star"
STAR_WASH = "hamilton-co-re-dual-chamber-wash-station-star"
VANTAGE = "hamilton-microlab-vantage-1-3"
VANTAGE_20 = "hamilton-microlab-vantage-2-0"
NIMBUS = "hamilton-microlab-nimbus"
HHC = "hamilton-hamilton-heater-cooler-hhc"
HHS = "hamilton-hamilton-heater-shaker"
EVO = "tecan-freedom-evo"
GRINDER = "cole-parmer-hg-600-geno-grinder-2010"
PRESTO = "thermo-fisher-scientific-kingfisher-presto"
HERAEUS = "thermo-fisher-scientific-heraeus-cytomat-legacy-unit"
_HAM = "legacy.liquid_handling.backends.hamilton."
_EVO = "legacy.liquid_handling.backends.tecan.EVO_backend."
MODELS = {
    STAR_WASH: Query(_HAM + "STAR_backend.STARBackend", "request_machine_configuration",
                     "Parent STAR reports station 1 configured. Host confirms the exact CO-RE accessory. "
                     "No chamber identity, readiness or function check."),
    STAR: Query(_HAM + "STAR_backend.STARBackend", "request_instrument_initialization_status",
                "Host-confirmed NGS STAR. Report only a positive SDK initialization flag. No identity match."),
    VANTAGE: Query(_HAM + "vantage_backend.VantageBackend", "arm_request_instrument_initialization_status",
                   "Vantage 1.3 arm initialization flag. A negative flag is inconclusive."),
    VANTAGE_20: Query(_HAM + "vantage_backend.VantageBackend", "arm_request_instrument_initialization_status",
                      "Host-confirmed Vantage 2.0 arm status interface only. No deck model or motion support."),
    NIMBUS: Query(_HAM + "nimbus_backend.NimbusBackend", "is_door_locked",
                  "NIMBUS with a door lock. SDK flag only, never a safety clearance."),
    HHC: Query(_HAM + "STAR_backend.STARBackend", "get_temperature_at_hhc",
               "STAR-connected HHC. Host confirms TCC address. Read two reported sensor values."),
    HHS: Query("legacy.heating_shaking.hamilton_backend.HamiltonHeaterShakerBackend",
               "get_current_temperature", "HHS middle sensor only. Host confirms the shaker index."),
    EVO: Query(_EVO + "LiHa", "report_number_tips",
               "Freedom EVO with LiHa. Compare reported count to independently confirmed configuration."),
    GRINDER: Query("cole_parmer.genogrinder.GenoGrinder", "request_status",
                   "HG-600 Geno/Grinder 2010. Recognized literal status replies only."),
    PRESTO: Query("thermo_fisher.kingfisher.presto.presto.KingFisherPresto", "get_status",
                  "KingFisher Presto status. Require matching connection serial. No fault acknowledgement."),
    HERAEUS: Query("legacy.storage.cytomat.heraeus_cytomat_backend.HeraeusCytomatBackend",
                   "read_plate_detection_xfer",
                   "Legacy Heraeus Cytomat. Only positive detection is conclusive. Cannot verify absence."),
}
_STATES = ("Locking", "Running Sample", "Mixing", "Unlocking", "Standby", "Run Complete")


def _class_name(obj):
    return type(obj).__module__ + "." + type(obj).__qualname__


def _presto_matches(handle, serial):
    return (getattr(handle, "instrument", None) == "KingFisher Presto"
            and getattr(handle, "serial", None) == serial)


def _sensor(value):
    if type(value) is not float or not math.isfinite(value) or value < -273.15:
        raise ProtocolError("invalid sensor report")
    return value


def _decode(key, value, tips):
    if key == STAR_WASH:
        if (_class_name(value) != "pylabrobot." + _HAM + "STAR_backend.MachineConfiguration"
                or getattr(value, "wash_station_1_installed", None) is not True
                or type(getattr(value, "wash_station_2_installed", None)) is not bool):
            raise ProtocolError("inconclusive STAR station configuration")
        return {"station_1_configured": True, "identity_source": "host", "component_verified": False}
    if key == STAR and value is True:
        return {"sdk_initialized": True}
    if key == PRESTO:
        state = getattr(value, "status", None)
        if (type(state) is str and state in ("Idle", "Busy", "In error")
                and (state == "In error" or (getattr(value, "error_code", False) is None
                                             and getattr(value, "error_text", False) is None))):
            return {"state": state, "connection_serial_match": True}
    if key == EVO and type(value) is int and value == tips:
        return {"configured_count": value}
    if key == HHS:
        return {"middle_c": _sensor(value)}
    if key == HHC and type(value) is dict and set(value) == {"middle_T", "edge_T"}:
        return {"middle_c": _sensor(value["middle_T"]), "edge_c": _sensor(value["edge_T"])}
    if key == GRINDER and type(value) is str and value in _STATES:
        return {"state": value}
    if key == NIMBUS and type(value) is bool:
        return {"sdk_lock_flag": value}
    # In this SDK a missing or unexpected reply can collapse to False.
    if key in (VANTAGE, VANTAGE_20) and value is True:
        return {"arm_initialized": True}
    if key == HERAEUS and value is True:
        return {"transfer_sensor_positive": True}
    raise ProtocolError("inconclusive, invalid or mismatched status")


async def read_status(handle, *, hall_id, host_confirmed_hall_id, expected_serial=None,
                      module_index=None, expected_count=None, arm_status_confirmed=None):
    """No setup, retries, motion, fault clearing or readiness decision."""
    if (type(hall_id) is not str or hall_id not in MODELS
            or type(host_confirmed_hall_id) is not str or host_confirmed_hall_id != hall_id):
        raise ValueError("verify the instrument and session first")
    if hall_id == VANTAGE_20:
        if arm_status_confirmed is not True:
            raise ValueError("confirm support for this arm status query on the installed controller")
    elif arm_status_confirmed is not None:
        raise ValueError("unexpected arm option")
    q = MODELS[hall_id]
    if _class_name(handle) != "pylabrobot." + q.cls:
        raise ValueError("wrong SDK handle")
    if hall_id == PRESTO:
        if not identified(expected_serial) or not expected_serial.strip("0") or " " in expected_serial:
            raise ValueError("independent serial required")
        if not _presto_matches(handle, expected_serial):
            raise ValueError("wrong connection model or serial")
    elif expected_serial is not None:
        raise ValueError("this read does not check identity")
    if hall_id in (HHC, HHS, STAR_WASH):
        if type(module_index) is not int or module_index < 0:
            raise ValueError("host must confirm a module index")
        if hall_id == STAR_WASH and module_index != 1:
            raise ValueError("only a host-confirmed STAR wash station at index 1 is supported")
        if hall_id == HHC and module_index not in (1, 2):
            raise ValueError("only the two reviewed TCC addresses are supported")
        if hall_id == HHS and (type(getattr(handle, "index", None)) is not int or handle.index != module_index):
            raise ValueError("wrong shaker index")
    elif module_index is not None:
        raise ValueError("unexpected module index")
    if hall_id == EVO:
        if (type(expected_count) is not int or expected_count <= 0
                or _class_name(getattr(handle, "backend", None)) != "pylabrobot." + _EVO + "EVOBackend"
                or getattr(handle, "module", None) != "C5"
                or getattr(handle.backend, "liha", None) is not handle):
            raise ValueError("verify EVO LiHa handle and independent configuration")
    elif expected_count is not None:
        raise ValueError("unexpected arm configuration")
    args = (module_index,) if hall_id == HHC else ()
    try:
        value = await getattr(handle, q.method)(*args)
    except (asyncio.TimeoutError, TimeoutError):
        raise TransportTimeout("status read timed out") from None
    except Exception:
        raise ProtocolError("SDK status read failed") from None
    if hall_id == PRESTO and not _presto_matches(handle, expected_serial):
        raise ProtocolError("connection changed during read")
    return {"hall_id": hall_id, "readback": q.method, "hardware_verified": False,
            **_decode(hall_id, value, expected_count)}
