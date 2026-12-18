"""Version pairs and in-memory SDK doubles. All values are test inputs, never a compatibility list."""

from dataclasses import dataclass
import json

from tests import legacy_readbacks as legacy
from tests import test_biometra_identity as bio, test_biostack_status as stack
from tests import test_camera_identity as camera, test_component_firmware as part
from tests import test_device_metadata as meta, test_empower_status as cds
from tests import test_harvard_identity as pump, test_highres_identity as storage
from tests import test_opc_status as opc, test_optics_status as optics
from tests import test_plr_status as plr, test_preciseflex_identity as arm
from tests import test_session_identity as host, test_station_identity as station
from tests import test_cds_session as system
from tests import test_bmg_remote as bmg
from tests import test_sila_identity as soap
from tests import test_octet_version as octet
from tests import test_serial_panels as panels
from tests import test_meter_descriptor as usb
from tests import test_bravo_monitor as bravo
from tests import test_cfx_status as cfx, test_centrifuge_version as centrifuge
from tests import test_trobot_monitor as tr
from tests import test_sila_service as sila
from tests import test_tempo_identity as tempo, test_version_drift as drift


@dataclass(frozen=True)
class Change:
    scope: str
    field: str
    original: object
    candidate: object
    listed: bool = True


def cases():
    """Declare expectations separately from adapter outputs. No ordering by version string."""
    out = {k: Change("firmware", "firmware", old, new) for k, (old, new) in drift.PAIRS.items()}
    for key in (drift.c.LC, drift.h.SQUID):
        out[key] = Change("session_cache", "firmware", *drift.PAIRS[key])
    out[bravo.b.VAC] = Change("component", "device_version", bravo.REV, bravo.NEW)
    out[usb.ID] = Change("usb_descriptor", "device_version", usb.REV, usb.NEW)
    out[panels.HEI] = Change("software_and_hardware", "software_version+hardware_version",
                             panels.REV, panels.UPDATE)
    out[centrifuge.KEY] = Change("software_and_hardware", "software_version+hardware_version",
                                 centrifuge.ORIGINAL, centrifuge.OTHER)
    out[host.BRAVO] = Change("controller", "master_firmware", "1.2.3", "1.2.4")
    out[host.COMBI] = Change("session_cache", "firmware", "2.00.29", "2.00.30")
    out[part.KX2] = Change("component", "firmware", "v1.02.3", "v1.02.4")
    out[part.CELIGO] = Change("component", "firmware", "1.3.0", "1.3.1")
    out[meta.OPTIMELT] = Change("firmware", "firmware", "010", "011")
    out[meta.REGLO] = Change("firmware", "firmware", "0114", "0115")
    out[meta.STRIP] = Change("firmware", "firmware", "0102", "0103")
    out[pump.PHD] = Change("firmware", "firmware", "3.2.1", "3.2.2")
    out[pump.ELITE] = Change("firmware", "firmware", "4.3.2.1", "4.3.2.2")
    out["basler-ace-2"] = Change("firmware", "firmware", "1.2.3", "1.2.4")
    out["intel-realsense-d435i"] = Change("firmware", "firmware", "5.15.1.1", "5.15.1.2")
    out[station.FOURIER] = Change("software", "topspin_version", "4.3.1", "4.3.2")
    out[tempo.HALL_ID] = Change("device_and_api", "device_version+automation_api",
                                ("1.2.0", "1.0.0"), ("1.2.1", "1.0.0"))
    out[optics.L96] = Change("api", "api_version", 12, 13)
    out[bio.b.TROBOT] = Change("sdk", "sdk_version", "1.2.3.4", "1.2.3.5")
    # The type library is pinned by code. This case must stay held even in simulation.
    out[stack.STACK] = Change("sdk", "type_library_version", "1.0", "2.0", False)
    for k in system.MODELS:
        out[k] = Change("sdk", "sdk_version", "3.0.201.1", "3.0.201.2")
    for k in bmg.MODELS:
        out[k] = Change("software", "software_version+type_library_version", ("1.07", "1.0"), ("1.08", "1.0"))
    out[tr.tr.MODEL] = Change("software", "software_version+api_version", tr.OLD, tr.NEW)
    for k in octet.MODELS:
        out[k] = Change("software", "software_version+api_version", octet.ORIGINAL, octet.CANDIDATE)
    for k in cfx.MODELS:
        out[k] = Change("component", "software_version+firmware", (cfx.SOFTWARE, "1.01|2.02|3.03|4.04"),
                        (cfx.SOFTWARE, "1.01|2.02|3.03|4.05"))
    for k in soap.MODELS:
        out[k] = Change("device_and_api", "firmware+api_version", ("1.2.03", "1.2"), ("1.2.04", "1.2"))
    for k in sila.MODELS:
        out[k] = Change("server", "server_version", "1.0", "1.1")
    for k in opc.MODELS:
        start = "2.1.17" if k.startswith("cytiva-") else "6.1.123"
        out[k] = Change("server", "server_build", start, "2.1.18" if start[0] == "2" else "6.1.124")
    for k in storage.STORES:
        out[k] = Change("firmware", "firmware_version", "3.0.0.119", "3.0.0.120")
    for k in arm.MODELS:
        out[k] = Change("server", "tcs_version", "3.0D4", "3.0D5")
    for k in cds.MODELS:
        out[k] = Change("api", "api_version", "1.0", "3.0")
    for k, spec in plr.MODELS.items():
        field = spec.field
        if field == "software_version":
            out[k] = Change("software", field, "7.0.1", "7.0.2")
        elif field == "firmware":
            out[k] = Change("firmware", field, "v2.1", "v2.2")
        elif field == "api_version":
            out[k] = Change("api", field, 3, 4)
        elif field == "versions":
            out[k] = Change("component", field, ("0002", "0003", "0004"), ("0002", "0003", "0005"))
    for key in legacy.cache.CASES:
        out[key] = Change("session_cache", "firmware", "01.21", "01.22")
    for key, query in legacy.extra_identity.MODELS.items():
        if query.method == "request_firmware_version":
            out[key] = Change("firmware", "firmware", "v1.23", "v1.24")
    for key in legacy.FLEET:
        field = legacy.fleet_identity.MODELS[key].field
        if field == "firmware_build":
            # A build date alone can change, even when the firmware text is unchanged.
            out[key] = Change("firmware", field, ("7.6S", "2021-11-05"), ("7.6S", "2021-11-06"))
        elif field == "version_report":
            out[key] = Change("firmware", field, "MS-1.3.3", "MS-1.3.4")
        elif field == "firmware":
            out[key] = Change("firmware", field, "v1.2", "v1.3")
    out["keyence-sr-1000"] = Change("firmware", "firmware", "2.01", "2.02")
    out["paa-kx2-onboard-barcode-reader"] = Change("component", "software_version", "SIM 2.4", "SIM 2.5")
    out["vacuubrand-cvc-3000"] = Change("firmware", "firmware", "1.23", "1.24")
    return out


def _bridge(key, version, expected, fault):
    if key in octet.MODELS:
        return octet.fixture(key, fault=fault, observed=version, pinned=expected)
    if key == centrifuge.KEY:
        return centrifuge.fixture(key, fault=fault, observed=version, pinned=expected)
    if key in cds.MODELS:
        h, args = cds.fixture(key)
        h.headers["api-version"] = args["api_version"] = expected
        rows = [*cds.ROWS]
        if fault:
            rows[1] = dict(name="SystemName", value="Other system")
        h.data = json.dumps({"results" if version == "1.0" else "data": rows, "apiVersion": version}).encode()
    elif key in system.MODELS:
        h, args = system.fixture(key, fault=fault, version=version)
        args["assembly_version"] = expected
    elif key in bmg.MODELS:
        h, args = bmg.fixture(key, fault=fault)
        h.handle.GetVersion.return_value = version[0]
        args["remote_version"] = expected[0]
    elif key == tr.tr.MODEL:
        h, args = tr.fixture(key, fault=fault, version=version, pinned=expected)
    elif key in cfx.MODELS:
        h, args = cfx.fixture(key, fault=fault)
        raw = h.SendServiceRequest.return_value
        h.SendServiceRequest.return_value = raw.replace("4.04", version[1].split("|")[-1])
        args["expected_firmware"] = tuple(expected[1].split("|"))
    elif key in soap.MODELS:
        h, args = soap.fixture(key, fault=fault)
        desc = h.request.return_value.deviceDescription
        desc.DeviceFirmwareVersion, desc.SiLAInterfaceVersion = version
        args["expected_firmware"], args["interface_version"] = expected
    elif key in sila.MODELS:
        h, args = sila.fixture(key)
        args["expected_version"] = expected
        stub = h.SiLAService._grpc_stub
        stub.Get_ServerVersion.return_value = version
        if fault:
            stub.Get_ImplementedFeatures.return_value = [sila._FEATURES[0]]
    elif key in opc.MODELS:
        h, args = opc.fixture(key, fault=fault)
        server = (h[0] if type(h) is tuple else h).Parent.Parent
        server.MajorVersion, server.MinorVersion, server.BuildNumber = map(int, version.split("."))
        args["server_version"] = tuple(map(int, expected.split(".")))
    elif key == bio.b.TROBOT:
        h, args = bio.fixture(key, fault=fault)
        args["sdk_version"] = expected
        result, serial = h.GetDeviceSerial.return_value
        descriptor = args["device"]
        for obj in (h, descriptor, descriptor.DeviceSerialNum, result, result.ResultData.ResultValue, serial):
            obj.GetType().Assembly.GetName().Version.ToString = lambda: version
    elif key == stack.STACK:
        h, args = stack.fixture(key, fault=fault)
        type(h).__module__ = stack._GEN.replace("x0x1x0", "x0x2x0") if version == "2.0" else stack._GEN
    elif key == station.FOURIER:
        h, args = station.fixture(key)
        h.top.getVersion.return_value = "bad" if fault else version
        args["expected_software_version"] = expected
    else:
        raise KeyError(key)
    return h, args


def _sample(key, version, expected, fault):
    if key == bravo.b.VAC:
        return bravo.vacuum(fault, observed=version, pinned=expected)
    if key == usb.ID:
        return usb.fixture(key, fault, observed=version, pinned=expected)
    if key == panels.HEI:
        return panels.fixture(key, fault, observed=version, pinned=expected)
    if key in drift.PAIRS:
        # A valid response for the other revision is a strong negative control for a pinned reader.
        if fault:
            version = next(v for v in drift.PAIRS[key] if v != expected)
        return drift.scenario(key, version, expected)
    if key == host.BRAVO:
        h, args = host.fixture(key)
        args["expected_firmware"] = expected
        h.firmware_version = host._version(expected)

        def query():
            h.firmware_version = host._version("0.1.1" if fault else version)
            return h.firmware_version

        h.get_firmware_version.side_effect = query
    elif key == host.COMBI:
        h, args = host.fixture(key, fault=fault)
        h.get_version.return_value["firmware_version"] = version
    elif key == part.CELIGO:
        h, args = part.fixture(key)
        h.request_controller_info.return_value = part._info(int(fault), tuple(map(int, version.split("."))))
    elif key == part.KX2:
        h, args = part.fixture(key)
        h.request_drive_version.return_value = "ERROR" if fault else version
    elif key == meta.OPTIMELT:
        reply = meta.IDENTITY.replace(b"010", version.encode())
        if fault:
            reply = reply.replace(b"00001", b"00003")
        h, args = meta.usb(key, reply)[0], dict(expected_serial=meta.SERIAL)
    elif key == meta.REGLO:
        reply = b"xxxx\r\n" if fault else version.encode() + b"\r\n"
        h, args = meta.usb(key, reply)[0], {}
    elif key == meta.STRIP:
        h, args = meta.fixture(key, fault=fault)
        if not fault:
            h.call_device.return_value.data["version"] = version
    elif key in (pump.PHD, pump.ELITE):
        short = pump._SHORT[key].replace(pump._VERSION[key], version.encode())
        long = pump._long(key).replace(pump._VERSION[key], version.encode())
        if fault:
            long = long.replace(b"C012345", b"C012346")
        h, args = pump._session(pump._port(short, long), key), dict(expected_serial="C012345")
    elif key == "basler-ace-2":
        h, args = camera.basler(), dict(expected_model=camera.SKU, expected_serial=camera.SERIAL)
        h.DeviceFirmwareVersion.Value = version
        if fault:
            h.DeviceSerialNumber.Value = "other"
    elif key == "intel-realsense-d435i":
        h, args = camera.intel(), dict(camera_info=camera.INFO, expected_serial=camera.SERIAL)
        fields = camera.INFO
        h.get_info.side_effect = {fields.name: "RealSense D435I", fields.product_id: "0B3A",
                                  fields.serial_number: "other" if fault else camera.SERIAL,
                                  fields.firmware_version: version}.__getitem__
    elif key in storage.STORES:
        h, args = storage.fixture(key)
        info = h.request_version.return_value
        info.firmware_version = info.raw["Firmware Version"] = version
        if fault:
            info.raw["Serial Number"] = "wrong"
    elif key in arm.MODELS:
        reply = arm.D4 if version == "3.0D4" else arm.D5
        h, _, args = arm.fixture(key, b"1 failure\r\n" if fault else reply)
    elif key in plr.MODELS:
        h, method, args = plr.fixture(key)
        field = plr.MODELS[key].field
        if fault:
            method.return_value = None
        elif field == "versions":
            v = method.return_value
            v.unit, v.touchscreen, v.light_curtain = version
        elif field == "software_version":
            method.return_value.software_version = version
        else:
            method.return_value = version
    elif key == optics.L96:
        h, args = optics.fixture(key)
        h.request_api_version.return_value = True if fault else version
    elif key == tempo.HALL_ID:
        h, args = tempo.fixture(key, fault=fault)
        reply = h.get.return_value
        doc = json.loads(reply.content)
        doc["device"]["ver"], doc["device"]["details"]["automationAPI"] = version
        reply.content = json.dumps(doc).encode()
    else:
        return _bridge(key, version, expected, fault)
    return h, args


def fixture(key, *, observed, pinned, fault=False):
    """Each call creates a fresh double. The pin is never learned from the reader."""
    case = cases()[key]
    if observed not in (case.original, case.candidate) or pinned not in (case.original, case.candidate):
        raise ValueError("only the two synthetic revisions are available")
    return _sample(key, observed, pinned, fault)
