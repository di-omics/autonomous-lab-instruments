"""Offline SDK doubles for the inventory readbacks."""

import asyncio
import inspect
from types import SimpleNamespace as Box
import unittest
from unittest.mock import AsyncMock, Mock, PropertyMock

from core import ProtocolError, TransportTimeout
from drivers.readbacks.sdk_inventory import E525, E650, ATC, TILT, CIELO, WASH, DUO, ROUTES, AGROW, FAN, NANO

MODELS = tuple(ROUTES)
_METHODS = {E525: "get_instrument_info", E650: "get_instrument_info", TILT: "tilt_request_error",
            ATC: "get_block_id", CIELO: "request_identity", WASH: "ping", DUO: "get_firmware_version"}


def _fake(path, **fields):
    module, name = path.rsplit(".", 1)
    obj = type(name, (), {"__module__": "pylabrobot." + module})()
    vars(obj).update(fields)
    return obj


def _identity(device):
    return _fake("azure_biosystems.cielo6.Cielo6Identity", device_id=device, name="Cielo", transport="USB")


def fixture(key, fault=False):
    args = dict(host_confirmed_hall_id=key)
    serial = Box(port="SIM", is_open=True, timeout=1, write_timeout=1)
    io = _fake("io.serial.Serial", _ser=serial, port="SIM")
    if key in (AGROW, FAN, NANO):
        if key == AGROW:
            args.update(expected_channels=2)
            h = _fake("agrowpumps.agrow_pump_array.AgrowPumpArray", port="SIM", address=1,
                      _keep_alive_thread_active=True, _keep_alive_thread=Box(is_alive=lambda: True),
                      modbus=Box(connected=True))
            h.channels = [Box(driver=h, _channel=i) for i in range(2)]
            obj, attr, value = h, "num_channels", (3 if fault else 2)
        elif key == FAN:
            args.update(expected_bridge_serial="SIM-123")
            io = _fake("io.ftdi.FTDI", ftdi_library="libftdi", _dev=Box(closed=False),
                       _vid=0x0856, _pid=0xAC11, _usb_address=None, _pending_read=None, _unread=bytearray())
            h = _fake("legacy.only_fans.hamilton_hepa_fan_backend.HamiltonHepaFanBackend", io=io)
            obj, attr, value = io, "device_id", ("SIM-999" if fault else "SIM-123")
        else:
            args.update(expected_usb_serial="SIM-321")
            dev = type("Device", (), {"__module__": "usb.core", "idVendor": 0x2457,
                                      "idProduct": 0x1002, "iSerialNumber": 3})()
            io = _fake("io.usb.USB", dev=dev, _id_vendor=0x2457, _id_product=0x1002,
                       read_endpoint=Box(bEndpointAddress=0x87), write_endpoint=Box(bEndpointAddress=2))
            h = _fake("thermo_fisher.nanodrop_1000.nanodrop_1000.ThermoFisherNanoDrop1000", io=io,
                      _connected=True)
            obj, attr, value = dev, "serial_number", ("SIM-999" if fault else "SIM-321")
        h.query = PropertyMock(return_value=value)
        setattr(type(obj), attr, h.query)
        return h, args
    if key in (E525, E650):
        args.update(expected_serial="SIM-525")
        model = "Echo 525" if key == E525 else "Echo 650"
        h = _fake("labcyte.echo.MedmanEchoDriver", model=model, host="echo.invalid", rpc_port=8080,
                  _token="synthetic", _rpc_lock=asyncio.Lock(), _lock_held=False, timeout=1)
        value = "SIM-526" if fault else "SIM-525"
        reply = _fake("labcyte.echo.EchoInstrumentInfo", model=model, serial_number=value,
                      raw={"Model": model, "SerialNumber": value})
    elif key == TILT:
        args.update(expected_frame="T1REer00\r\n")
        h = _fake("legacy.tilting.hamilton_backend.HamiltonTiltModuleBackend", io=io, com_port="SIM")
        reply = "T1REer01\r\n" if fault else args["expected_frame"]
    elif key == ATC:
        io = _fake("io.socket.Socket", _host="atc.invalid", _port=7000,
                   _reader=Box(at_eof=Mock(return_value=False)), _writer=Box(is_closing=Mock(return_value=False)))
        h = _fake("legacy.thermocycling.thermo_fisher.atc.ATCBackend", io=io, ip="atc.invalid", port=7000,
                  bid="31", available_blocks=[0], current_runs={})
        reply = "12" if fault else "31"
    elif key == CIELO:
        args.update(expected_device_id="SIM00001")
        h = _fake("azure_biosystems.cielo6.Cielo6", io=io, _is_setup=True, device_id="SIM00001",
                  identity=_identity("SIM00001"), _operation_lock=asyncio.Lock(), _request_lock=asyncio.Lock(),
                  _run_transition_lock=asyncio.Lock(), _active_program=None, _active_run_identity=None,
                  _run_phase=Box(name="NONE"), _receive_buffer=bytearray())
        reply = _identity("SIM00002" if fault else "SIM00001")
    elif key == WASH:
        h = _fake("curiox.ht2000.CurioxHT2000", io=io)
        reply = ("busy" if fault else "ready", "operation", None)
    elif key == DUO:
        args.update(expected_firmware="1.2.3")
        h = _fake("hse.evifluor.EviFluor", io=io, _connected=True, _faulted=False, _lock=asyncio.Lock())
        reply = "1.2.4" if fault else "1.2.3"
    else:
        raise ValueError(key)
    setattr(h, _METHODS[key], AsyncMock(return_value=reply))
    return h, args


def method(handle, key):
    if key in (AGROW, FAN, NANO):
        return handle.query
    return getattr(handle, _METHODS[key])


async def read(key, handle, args):
    result = ROUTES[key].operation(handle, hall_id=key, **args)
    return await result if inspect.isawaitable(result) else result


def disconnect(handle, key):
    if key in (E525, E650):
        handle._token = None
    elif key == FAN:
        handle.io._dev.closed = True
    elif key == NANO:
        handle._connected = False
    elif key == AGROW:
        handle.modbus.connected = False
    elif key == ATC:
        handle.io._writer.is_closing.return_value = True
    else:
        handle.io._ser.is_open = False


class InventoryTests(unittest.IsolatedAsyncioTestCase):
    async def test_positive_and_negative(self):
        for key in MODELS:
            with self.subTest(key=key):
                h, args = fixture(key)
                receipt = await read(key, h, args)
                self.assertIs(receipt["hardware_verified"], False)
                self.assertEqual(receipt["hall_id"], key)
                self.assertNotIn("SIM", str(receipt))
                method(h, key).assert_called_once_with()
                h, args = fixture(key, True)
                with self.assertRaises(ProtocolError):
                    await read(key, h, args)
                method(h, key).assert_called_once_with()

    async def test_wrong_model_or_closed_session(self):
        for key in MODELS:
            h, args = fixture(key)
            for handle, kwargs in [(h, dict(args, host_confirmed_hall_id="OTHER")), (Box(**vars(h)), args)]:
                with self.assertRaises(ValueError):
                    await read(key, handle, kwargs)
            disconnect(h, key)
            with self.assertRaises(ValueError):
                await read(key, h, args)
            method(h, key).assert_not_called()

    async def test_connection_changed_during_query(self):
        for key in MODELS:
            h, args = fixture(key)
            query = method(h, key)

            def changed():
                disconnect(h, key)
                return query.return_value

            query.side_effect = changed
            with self.assertRaises(ProtocolError):
                await read(key, h, args)
            query.assert_called_once_with()

    async def test_no_retry_no_leak(self):
        for key in MODELS:
            for cause, error in [(RuntimeError("PRIVATE"), ProtocolError), (TimeoutError("PRIVATE"), TransportTimeout)]:
                h, args = fixture(key)
                method(h, key).side_effect = cause
                with self.assertRaises(error) as caught:
                    await read(key, h, args)
                self.assertNotIn("PRIVATE", str(caught.exception))
                method(h, key).assert_called_once_with()

    async def test_identity_and_type_conflicts(self):
        for key, malformed in [(ATC, 31), (TILT, "T1REer00\r\nT1REer02"), (DUO, "1.2.3 "),
                               (WASH, ("ready", "service", None)), (WASH, ("ready", "operation", "err"))]:
            h, args = fixture(key)
            method(h, key).return_value = malformed
            with self.assertRaises(ProtocolError):
                await read(key, h, args)
        for key in (E525, E650):
            h, args = fixture(key)
            method(h, key).return_value.raw["SerialNumber"] = None
            with self.assertRaises(ProtocolError):
                await read(key, h, args)
            h.model = "Echo 650" if key == E525 else "Echo 525"
            with self.assertRaises(ValueError):
                await read(key, h, args)
            method(h, key).assert_called_once_with()
        h, args = fixture(CIELO)
        h.identity.device_id = "DIFFERNT"
        with self.assertRaises(ValueError):
            await read(CIELO, h, args)
        method(h, CIELO).assert_not_called()
