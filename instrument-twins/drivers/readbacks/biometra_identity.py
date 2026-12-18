"""One TRobot II identity read through a host-owned BiometraLibraryNet session."""

import re

from core import ProtocolError, TransportTimeout
from ._identifiers import identified
from .device_metadata import Route

TROBOT = "analytik-jena-biometra-trobot-ii"
_DOC = ("https://github.com/AD-SDL/biometra_module/blob/4431a61c9bf79fa09944b500d84016538a77430c/"
        "biometra_node/BiometraLibrary/BiometraLibraryNet.xml#L50733-L50755")
_SYSTEM = "BiometraLibrary.DeviceExtComClasses.SystemClasses."
_TCDA = _SYSTEM + "TcdaClasses."
_INFO = _SYSTEM + "InfoClasses.InfoDataClasses."
_CHECK = "BiometraLibrary.HelperClasses.CheckStateHelperClasses.CheckStateResult"


def _exact(value, name, version):
    cls = value.GetType()
    assembly = cls.Assembly.GetName()
    return (cls.FullName == name and assembly.Name == "BiometraLibraryNet"
            and assembly.Version.ToString() == version)


def _matches(serial, version, label):
    return _exact(serial, _INFO + "DeviceSerialNumber", version) and serial.ToString() == label


def _session(handle, device, version, label):
    return (_exact(handle, _TCDA + "TcdaCmds", version)
            and _exact(device, _INFO + "DeviceDescription", version)
            and _matches(device.DeviceSerialNum, version, label))


def read_identity(handle, *, hall_id, host_confirmed_hall_id, device, expected_serial, sdk_version):
    """Require the projected (CheckStateResult, out DeviceSerialNumber) pair."""
    if (type(hall_id) is not str or hall_id != TROBOT or type(host_confirmed_hall_id) is not str
            or host_confirmed_hall_id != TROBOT or type(sdk_version) is not str
            or not re.fullmatch(r"[0-9]{1,5}(?:\.[0-9]{1,5}){3}", sdk_version)
            or not sdk_version.strip("0.") or type(expected_serial) is not str or not identified(expected_serial)
            or not expected_serial.strip("0-") or not re.fullmatch("[0-9A-Za-z][0-9A-Za-z-]{2,47}", expected_serial)):
        raise ValueError("confirm the TRobot II, SDK assembly version and independent label")
    try:
        bound = _session(handle, device, sdk_version, expected_serial)
    except Exception:
        bound = False
    if not bound:
        raise ValueError("wrong TRobot II descriptor or assembly")
    try:
        pair = handle.GetDeviceSerial(device)
        if type(pair) is not tuple or len(pair) != 2:
            raise ValueError
        result, observed = pair
        if (not _exact(result, _CHECK, sdk_version) or result.InnerCheckState is not None
                or not _matches(observed, sdk_version, expected_serial)):
            raise ValueError
        rc = result.ResultData.ResultValue
        if (not _exact(rc, _TCDA + "EnTcdaComResult", sdk_version) or rc.ToString() != "RESULT_OK"
                or not _session(handle, device, sdk_version, expected_serial)):
            raise ValueError
    except (TimeoutError, TransportTimeout):
        raise TransportTimeout("TRobot II identity timeout") from None
    except Exception:
        raise ProtocolError("TRobot II identity or communication mismatch") from None
    return dict(hall_id=TROBOT, hardware_verified=False, identity_source="sdk_reply",
                sdk_version=sdk_version, serial_match=True)


ROUTES = {
    TROBOT: Route("sdk_readback", read_identity,
                  "TRobot II only. Check the serial returned by BiometraLibraryNet, typed success and descriptor.",
                  _DOC, "Verify the SDK types, assembly and returned serial against the installed TRobot II label."),
}
