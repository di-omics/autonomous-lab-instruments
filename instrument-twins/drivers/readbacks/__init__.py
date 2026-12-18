"""Additional readbacks indexed by exact Hall ID. Selecting a route performs no I/O."""

from dataclasses import dataclass
from inspect import iscoroutinefunction
from typing import Callable, Optional

from . import buchi_status, luxendo_status, harvard_identity, imagexpress_export, octet_export, session_status
from . import optics_status, robot_status, spectroscopy_export
from . import cary_export, element_inventory, hig_link, imager_export, metrology_export, optical_export, rail_identity
from . import camera_identity, fcs_identity, gen5_identity, image_metadata
from . import extra_identity, hettich_identity, fleet_identity, module_identity, potentiostat_identity, reader_identity, robot_identity
from . import plr_status, sevenexcellence, spectrum_metadata, trios_identity
from . import highres_identity, inheco_status, serial_identity, softmax_status
from . import ufactory_identity, vantastar_status
from . import bmg_status, palmsens_identity, preciseflex_identity
from . import component_firmware, device_metadata, ot2_modules, ziath_identity
from . import controller_identity, empower_status, host_monitor, sdk_inventory, station_identity
from . import masterflex_status
from . import biometra_identity
from . import biostack_status
from . import opc_status
from . import masterflex_contacts
from . import knauer_status
from . import sila_service
from . import cds_session
from . import bmg_remote
from . import sila_identity
from . import cfx_status
from . import trobot_monitor
from . import selekt_monitor
from . import lpx_monitor
from . import archive_identity, autosuite_files, metadata_records, xl20_export
from . import centrifuge_version
from . import vicell_identity
from . import qiacuity_status
from . import zen_focus
from . import octet_version
from . import cytomat_diagnostics
from . import serial_panels
from . import quantos_panel
from . import rd235_monitor
from . import meter_descriptor
from . import bravo_monitor
from . import simpliamp_metadata
from . import freezone_monitor
from . import reader_session, session_identity, tempo_identity
from . import bench_sessions, gen5_connector, result_tables, sbi_weight, shaker_serial


DEVICE_KINDS = frozenset({"sdk_readback", "serial_readback", "tcp_readback"})


@dataclass(frozen=True)
class Binding:
    kind: str
    operation: Callable
    scope: str
    source_function: Callable
    source: str = ""
    next_evidence: str = ""

    def describe(self):
        fn = self.source_function
        return {"kind": self.kind, "name": f"{fn.__module__}.{fn.__name__}",
                "scope": self.scope, "notes": f"notes/{fn.__module__.split('.')[-1]}.md",
                "async": iscoroutinefunction(self.operation)}


_BINDINGS = {}
_INVENTORY = {}
_EXPORTS = {}


def _register(key, kind, fn, scope, bind=True, *, inventory=False, source="", next_evidence=""):
    table = _INVENTORY if inventory else _BINDINGS
    if kind in ("export_identity", "captured_result"):
        table = _EXPORTS
    if key in table:
        raise ValueError(f"duplicate readback for {key}")
    if not bind:
        operation = fn
    elif iscoroutinefunction(fn):
        async def operation(*args, **kwargs):
            return await fn(*args, hall_id=key, **kwargs)
    else:
        def operation(*args, **kwargs):
            return fn(*args, hall_id=key, **kwargs)
    table[key] = Binding(kind, operation, scope, fn, source, next_evidence)


for _module in (extra_identity, hettich_identity, fleet_identity, module_identity, reader_identity, robot_identity):
    for _key, _q in _module.MODELS.items():
        _register(_key, "sdk_readback", _module.read_identity, _q.scope, inventory=True)
for _key in potentiostat_identity.MODELS:
    _register(_key, "sdk_readback", potentiostat_identity.read_identity,
              "PyPalmSens serial and device-family check on an existing host-confirmed unit or channel.",
              inventory=True)
for _key, _q in session_status.MODELS.items():
    if _key == session_status.STAR_WASH:
        _register(_key, "sdk_readback", session_status.read_status, _q.scope,
                  source="https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/"
                         "pylabrobot/legacy/liquid_handling/backends/hamilton/STAR_backend.py#L5065-L5085",
                  next_evidence="Confirm station 1, physical variant and controller revision independently. "
                                "Compare the installed flag with the host's own configuration record.")
    elif _key == session_status.VANTAGE_20:
        _register(_key, "sdk_readback", session_status.read_status, _q.scope,
                  source="https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/"
                         "pylabrobot/legacy/liquid_handling/backends/hamilton/vantage_backend.py#L1513-L1526",
                  next_evidence="Check arm status support against the installed 2.0 controller and a same-unit report.")
    else:
        _register(_key, "sdk_readback", session_status.read_status, _q.scope)
for _key, _scope in buchi_status.MODELS.items():
    _register(_key, "sdk_readback", buchi_status.read_status, _scope)
for _key, _scope in harvard_identity.MODELS.items():
    _register(_key, "serial_readback", harvard_identity.read_status, _scope)
for _key in luxendo_status.MODELS:
    _register(_key, "sdk_readback", luxendo_status.read_status,
              "Conditional Luxendo MQTT capabilities via an exclusive Paho session. "
              "Host must confirm the serial and scope token. Per-model tokens remain unverified.")
for _key, _q in plr_status.MODELS.items():
    _register(_key, "sdk_readback", plr_status.read_status,
              f"PyLabRobot {_q.method} on an operator-confirmed handle. Returns {_q.field}.")
for _key, _q in inheco_status.MODELS.items():
    _register(_key, "sdk_readback", inheco_status.read_status, _q.scope)
for _key, _q in palmsens_identity.MODELS.items():
    _register(_key, "sdk_readback", palmsens_identity.read_identity, _q.scope)
for _key in ot2_modules.MODELS:
    _register(_key, "sdk_readback", ot2_modules.read_identity,
              "PyLabRobot OT-2 connected module inventory. Compare type, generation and unique label serial.")
for _key, _model in ziath_identity.MODELS.items():
    _register(_key, "tcp_readback", ziath_identity.read_identity,
              f"Ziath {_model} scanner type via DataPaq 3.18. Host confirms model, variant and unit. "
              "Requires one attached scanner. No claim for Express 2 or a DP5-only deployment.")
for _key, _model in bmg_status.MODELS.items():
    _register(_key, "sdk_readback", bmg_status.read_status,
              f"{_model} ActiveX GetInfoV status on a preselected pywin32 handle. "
              "Host verifies control and dispatch interface GUID. Ready or Busy only.")
for _key, _model in preciseflex_identity.MODELS.items():
    _register(_key, "tcp_readback", preciseflex_identity.read_version,
              f"Brooks {_model} TCS version (reviewed builds 3.0D4/D5). "
              "Host confirms model and unit on an exclusive idle TCP session. No unit ID in reply.")
for _key in ufactory_identity.MODELS:
    _register(_key, "sdk_readback", ufactory_identity.read_identity,
              "UFACTORY get_robot_sn on a connected arm. Check model, axes and independently supplied serial.")
for _key in highres_identity.MODELS:
    _register(_key, "sdk_readback", highres_identity.read_version,
              "PyLabRobot storage controller version. Require model, product and serial to match.")
for _key in softmax_status.MODELS:
    _register(_key, "sdk_readback", softmax_status.read_status,
              "SoftMax Pro GetInstrumentStatus on an exclusive client. Host must confirm reader and model token.")
_register(vantastar_status.HALL_ID, "sdk_readback", vantastar_status.read_status,
          "PyLabRobot VANTAstar status flags only. Refused requests can still return flags. No readiness claim.")
for _key, (_article, _minimum) in serial_identity.Q_MODELS.items():
    _register(_key, "serial_readback", serial_identity.read_serial,
              f"QInstruments getSerial comparison. Host confirms article {_article}, firmware >= "
              f"{_minimum[0]}.{_minimum[1]} and an independent serial.")
_register(serial_identity.KEYENCE, "serial_readback", serial_identity.read_motor_state,
          "KEYENCE BL-600HA motor status only on a host-confirmed carriage-return channel.")
_register(serial_identity.LINE_SCANNER, "serial_readback", serial_identity.match_label,
          "Passive line input compared to a known test label. Cannot identify the scanner.")
for _key in gen5_connector.MODELS:
    _register(_key, "sdk_readback", gen5_connector.read_identity,
              "Conditional UniteLabs Gen5 reader identity only. Requires a host session and independent serial.")
for _key in gen5_identity._READER_TYPES:
    _register(_key, "sdk_readback", gen5_identity.read_biotek_serial, "PyLabRobot reader serial check.")
_register("agilent-biotek-epoch-2", "sdk_readback", gen5_identity.read_epoch2_status,
          "Gen5 status only. The host must confirm the active reader.", False)
_register("basler-ace-2", "sdk_readback", camera_identity.read_basler_ace2,
          "Read identity on four allowlisted ace 2 variants via an open pypylon handle.", False)
_register("intel-realsense-d435i", "sdk_readback", camera_identity.read_realsense_d435i,
          "Read model, serial, firmware and product ID via pyrealsense2.", False)
_register(sevenexcellence.HALL_ID, "captured_result", sevenexcellence.read_result,
          "Conditional SevenExcellence XML result. Host must confirm S470 compatibility, "
          "full measurement group and local time. Model and units require separate evidence.")
for _models, _fn, _scope in (
        (fcs_identity.MODELS, fcs_identity.read_identity, "FCS 3.1 primary metadata"),
        (spectrum_metadata.MODELS, spectrum_metadata.read_identity, "mzML default instrument header"),
        (image_metadata.MODELS, image_metadata.read_ome_metadata, "OME 2016-06 image metadata"),
        (trios_identity.MODELS, trios_identity.read_identity, "TRIOS JSON instrument metadata")):
    for _key in _models:
        _register(_key, "export_identity", _fn,
                  f"Conditional {_scope} check. Requires a matching host export. No device access.")
for _module in (device_metadata, component_firmware, reader_session, session_identity, tempo_identity,
                masterflex_status,
                biometra_identity,
                biostack_status,
                opc_status,
                masterflex_contacts,
                knauer_status,
                sila_service,
                cds_session,
                bmg_remote,
                sila_identity,
                cfx_status,
                trobot_monitor,
                selekt_monitor,
                lpx_monitor,
                archive_identity, autosuite_files, metadata_records, xl20_export,
                centrifuge_version,
                vicell_identity,
                qiacuity_status,
                zen_focus,
                octet_version,
                cytomat_diagnostics,
                serial_panels,
                quantos_panel,
                rd235_monitor,
                meter_descriptor,
                bravo_monitor,
                simpliamp_metadata,
                freezone_monitor,
                controller_identity, empower_status, host_monitor, sdk_inventory, station_identity):
    for _key, _route in _module.ROUTES.items():
        _register(_key, _route.kind, _route.operation, _route.scope,
                  source=_route.source, next_evidence=_route.next_evidence)
for _key, _q in bench_sessions.MODELS.items():
    _register(_key, "sdk_readback", bench_sessions.read_session, _q.scope)
for _key, _q in sbi_weight.MODELS.items():
    _register(_key, "serial_readback", sbi_weight.read_weight, _q.scope)
for _key, _scope in shaker_serial.MODELS.items():
    _register(_key, "serial_readback", shaker_serial.read_shaker, _scope)
for _key, _layout in result_tables.MODELS.items():
    _register(_key, "export_identity", result_tables.read_result,
              f"Conditional {_layout.name} check. Requires a host export and its run record. No device access.")

for _module, _scope in (
        (imagexpress_export, "MetaXpress HTD 1.0 plate ID and selection. Host confirms model and reference."),
        (octet_export, "Conditional Octet FRD header. Host confirms exact type, serial and run UUID."),
        (spectroscopy_export, "MicroCal ITC header or D8 ADVANCE DataContainer XML. Host confirms model and unit ID."),
        (cary_export, "Cary Scan file with a literal Cary 60 model field."),
        (element_inventory, "Saved Element inventory record with matching model and independent serial."),
        (imager_export, "Single-image TIFF. Typhoon model or iBright family only. Host confirms exact model."),
        (metrology_export, "ZS Xplorer metadata JSON. Host confirms Ultra and supplies an independent serial.")):
    for _key in _module.MODELS:
        _register(_key, "export_identity", _module.read_identity,
                  _scope + " No device access or measurement validation.")
for _key, _labels in optical_export.MODELS.items():
    _register(_key, "export_identity", optical_export.read_identity,
              f"{_labels[0]} FCS 3.1 header and primary TEXT with independent serial. "
              "No device access or measurement validation.")
_register(hig_link.HALL_ID, "sdk_readback", hig_link.read_link,
          "Host-confirmed HiG4 connector link flag only. Cannot infer model or readiness.", False)
for _key in rail_identity.MODELS:
    _register(_key, "sdk_readback", rail_identity.read_identity,
              "SDK cache compared with an earlier host status. No active query, identity or freshness check.")

for _key, _scope in robot_status.MODELS.items():
    _register(_key, "sdk_readback", robot_status.read_status, _scope)
for _key in optics_status.SOFTMAX:
    _register(_key, "sdk_readback", optics_status.read_status,
              "SoftMax Pro status only. Requires host confirmation of model, revision E and exact token.")
_register(optics_status.ABS96, "serial_readback", optics_status.read_status,
          "Conditional manual reader serial comparison. Host confirms exact reply framing independently.")
_register(optics_status.L96, "sdk_readback", optics_status.read_l96_status,
          "API version only. Host confirms a standard L96 on an existing PyLabRobot handle.")


def binding_for(hall_id: str) -> Optional[Binding]:
    """Return only an explicitly supported additional binding, or None."""
    return _BINDINGS.get(hall_id) or _INVENTORY.get(hall_id) or _EXPORTS.get(hall_id)


def export_for(hall_id: str) -> Optional[Binding]:
    """Select a registered data route explicitly, including alongside a device route."""
    return _EXPORTS.get(hall_id)


def inventory_for(hall_id: str) -> Optional[Binding]:
    """Explicit SDK inventory route. Never retry it after a failed primary read."""
    return _INVENTORY.get(hall_id)


def supported_ids():
    return tuple(sorted(_BINDINGS.keys() | _INVENTORY.keys() | _EXPORTS.keys()))
