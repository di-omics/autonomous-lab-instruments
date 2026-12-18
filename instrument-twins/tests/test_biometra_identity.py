"""Synthetic projections of the documented .NET metadata. No vendor assembly."""

from types import SimpleNamespace as Box
import unittest
from unittest.mock import Mock

from core import ProtocolError, TransportTimeout
from drivers.readbacks import binding_for, biometra_identity as b

MODELS = b.ROUTES
VERSION = "1.2.3.4"
SERIAL = "0012400"
read = binding_for(b.TROBOT).operation


def typed(name, text="", version=VERSION, **values):
    assembly = Box(Name="BiometraLibraryNet", Version=Box(ToString=lambda: version))
    cls = Box(FullName=name, Assembly=Box(GetName=lambda: assembly))
    return Box(GetType=lambda: cls, ToString=lambda: text, **values)


def fixture(key, fault=False):
    desc = typed(b._INFO + "DeviceDescription",
                 DeviceSerialNum=typed(b._INFO + "DeviceSerialNumber", SERIAL))
    rc = typed(b._TCDA + "EnTcdaComResult", "RESULT_CANCEL" if fault else "RESULT_OK")
    state = typed(b._CHECK, InnerCheckState=None, ResultData=Box(ResultValue=rc))
    reply = typed(b._INFO + "DeviceSerialNumber", SERIAL)
    device = typed(b._TCDA + "TcdaCmds", GetDeviceSerial=Mock(return_value=(state, reply)))
    return device, dict(host_confirmed_hall_id=key, device=desc, expected_serial=SERIAL, sdk_version=VERSION)


class Identity(unittest.TestCase):
    def test_one_serial_query(self):
        sdk, kw = fixture(b.TROBOT)
        report = read(sdk, **kw)
        sdk.GetDeviceSerial.assert_called_once_with(kw["device"])
        self.assertTrue(report["serial_match"])
        self.assertNotIn(SERIAL, repr(report))
        self.assertFalse(report["hardware_verified"])

    def test_before_io_guard(self):
        sdk, kw = fixture(b.TROBOT)
        for changes in (dict(device=None), dict(host_confirmed_hall_id="analytik-jena-biometra-trobot"),
                        dict(sdk_version="1.2.3.5"), dict(sdk_version=None), dict(expected_serial="0000"),
                        dict(expected_serial="12400"), dict(expected_serial="unknown")):
            with self.assertRaises(ValueError):
                read(sdk, **dict(kw, **changes))
        sdk.GetDeviceSerial.assert_not_called()

    def test_error_even_with_correct_serial(self):
        for failure in ("cancel", "nested", "string", "wrong enum", "type", "serial", "version", "stale"):
            with self.subTest(failure=failure):
                sdk, kw = fixture(b.TROBOT, fault=failure == "cancel")
                call = sdk.GetDeviceSerial
                state, serial = call.return_value
                if failure == "nested":
                    state.InnerCheckState = object()
                if failure == "string":
                    state.ResultData.ResultValue = "RESULT_OK"
                if failure == "wrong enum":
                    state.ResultData.ResultValue = typed(b._TCDA + "Other", "RESULT_OK")
                if failure == "type":
                    call.return_value = (True, serial)
                if failure == "serial":
                    serial.ToString = lambda: "9999999"
                if failure == "version":
                    call.return_value = (state, typed(b._INFO + "DeviceSerialNumber", SERIAL, "1.2.3.5"))
                if failure == "stale":
                    def switched(device):
                        device.DeviceSerialNum = None
                        return state, serial
                    call.side_effect = switched
                with self.assertRaises(ProtocolError):
                    read(sdk, **kw)
                call.assert_called_once()

    def test_timeout(self):
        sdk, kw = fixture(b.TROBOT)
        sdk.GetDeviceSerial.side_effect = TimeoutError()
        with self.assertRaises(TransportTimeout):
            read(sdk, **kw)
        sdk.GetDeviceSerial.assert_called_once()
