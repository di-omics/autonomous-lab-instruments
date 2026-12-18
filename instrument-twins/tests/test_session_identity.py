"""Strict SDK-shaped doubles. No transport libraries, SDK setup or devices."""

import asyncio
import inspect
from types import SimpleNamespace as Box
import unittest
from unittest.mock import Mock, AsyncMock

from core import ProtocolError, TransportTimeout
from drivers.readbacks.session_identity import BRAVO, CERTUS, COMBI, MULTIFLO, FX, ROUTES

MODELS = tuple(ROUTES)
_AGILE = "pylabrobot.agilent.bravo.controllers."
_SERIAL = "SIM-4051"


def _fake(path, **fields):
    module, name = path.rsplit(".", 1)
    obj = type(name, (), {"__module__": module})()
    vars(obj).update(fields)
    return obj


def _version(value):
    return _fake(_AGILE + "base.FirmwareVersion", master=value, sub1="", sub2="")


def fixture(key, fault=False):
    args = dict(host_confirmed_hall_id=key, expected_serial=_SERIAL)
    returned = "SIM-4052" if fault else _SERIAL
    if key == BRAVO:
        args = dict(host_confirmed_hall_id=key, expected_firmware="1.2.3")
        port = object()
        handle = _fake(_AGILE + "agile.AgileController", is_connected=True, model_name="Bravo",
                       _transport=port, _comm=Box(transport=port), firmware_version=_version("1.2.3"))

        def query():
            handle.firmware_version = _version("1.2.4" if fault else "1.2.3")
            return handle.firmware_version

        handle.get_firmware_version = Mock(side_effect=query)
    elif key in (MULTIFLO, FX):
        family = Box(name="MULTIFLO" if key == MULTIFLO else "MULTIFLO_FX")
        model = "multiflo.MultiFlo" if key == MULTIFLO else "multiflo_fx.MultiFloFX"
        link = Box(_io=object(), is_open=True, family=family, _exchange=asyncio.Lock())
        runtime = Box(link=link, reported_settings=object(), in_batch=False, aborting=False, port=asyncio.Lock())
        handle = _fake("pylabrobot.agilent.biotek.lhc.devices." + model, family=family, _runtime=runtime,
                       get_serial_number=AsyncMock(return_value=returned))
    elif key == CERTUS:
        client = _fake("pylabrobot.gyger.certus_flex._inco.Inco", _connected=True,
                       _lock=asyncio.Lock(), io=object(), get_string=AsyncMock(return_value=returned))
        handle = _fake("pylabrobot.gyger.certus_flex.device.CertusFlex", _inco=client, serial_number=_SERIAL,
                       _operation_lock=asyncio.Lock(), _active_run=None, _idle_run=None)
    elif key == COMBI:
        info = dict(instrument_name="MultidropCombi", serial_number=returned, firmware_version="2.00.29")
        handle = _fake("pylabrobot.bulk_dispensers.thermo_scientific.multidrop_combi.backend.MultidropCombiBackend",
                       io=Box(_ser=Box(is_open=True)), _command_lock=asyncio.Lock(), get_version=Mock(return_value=info))
    else:
        raise ValueError(key)
    return handle, args


def method(handle, key):
    if key == CERTUS:
        return handle._inco.get_string
    if key == BRAVO:
        return handle.get_firmware_version
    if key == COMBI:
        return handle.get_version
    return handle.get_serial_number


async def read(key, handle, args, **kwargs):
    reply = ROUTES[key].operation(handle, **dict({"hall_id": key, **args}, **kwargs))
    return await reply if inspect.isawaitable(reply) else reply


class IdentityReads(unittest.IsolatedAsyncioTestCase):
    async def test_only_supported_metadata(self):
        for key in MODELS:
            with self.subTest(key=key):
                h, args = fixture(key)
                receipt = await read(key, h, args)
                expected = dict(serial_match=True, identity_source="sdk_reply")
                if key == BRAVO:
                    expected = dict(identity_source="host", master_firmware="1.2.3")
                if key == COMBI:
                    expected.update(identity_source="sdk_cache", firmware="2.00.29")
                self.assertEqual(receipt, dict(hall_id=key, hardware_verified=False, **expected))
                method(h, key).assert_called_once_with(*(("Machine.Entity.Dispenser.Act.Serialnumber",)
                                                       if key == CERTUS else ()))

    async def test_no_query_without_host_and_session(self):
        for key in MODELS:
            h, args = fixture(key)
            for update in (dict(hall_id="different"), dict(host_confirmed_hall_id="different")):
                with self.assertRaises(ValueError):
                    await read(key, h, args, **update)
            with self.assertRaises(ValueError):
                await read(key, Box(**vars(h)), args)
            field = "expected_firmware" if key == BRAVO else "expected_serial"
            for value in (False, "unknown", "000", "0-0", " ", None, "N/A", "A\n", "4" * 65):
                with self.assertRaises(ValueError):
                    await read(key, h, args, **{field: value})
            if key == BRAVO:
                h._comm.transport = object()
            elif key == CERTUS:
                h._active_run = object()
            elif key == COMBI:
                h.io._ser.is_open = False
            else:
                h._runtime.in_batch = True
            with self.assertRaises(ValueError):
                await read(key, h, args)
            method(h, key).assert_not_called()

    async def test_multiflo_family_and_port_are_exclusive(self):
        for key, other in ((FX, MULTIFLO), (MULTIFLO, FX)):
            h, args = fixture(key)
            with self.assertRaises(ValueError):
                await read(other, h, dict(args, host_confirmed_hall_id=other))
            with self.assertRaises(ValueError):
                await read(key, h, args, expected_serial="A" * 25)
            for lock in (h._runtime.port, h._runtime.link._exchange):
                async with lock:
                    with self.assertRaises(ValueError):
                        await read(key, h, args)
            h._runtime.link.family = Box(name="MULTIFLO")
            with self.assertRaises(ValueError):
                await read(key, h, args)
            h.get_serial_number.assert_not_called()

    async def test_reject_wrong_unit_changed_session_and_malformed_reply(self):
        for key in MODELS:
            h, args = fixture(key, fault=True)
            with self.assertRaises(ProtocolError):
                await read(key, h, args)
            method(h, key).assert_called_once()
            h, args = fixture(key)
            call = method(h, key)
            call.side_effect = None
            for bad in (None, b"SIM-4051", "SIM-4051\n", True, "unknown", {}, _version("1.2.3")):
                call.return_value = bad
                with self.assertRaises(ProtocolError):
                    await read(key, h, args)

            def swap(*_):
                if key == BRAVO:
                    h.is_connected = False
                    return h.firmware_version
                if key == COMBI:
                    h.io._ser = Box(is_open=True)
                    return dict(instrument_name="MultidropCombi", serial_number=_SERIAL, firmware_version="2.0")
                if key == CERTUS:
                    h._inco.io = object()
                else:
                    h._runtime.link._io = object()
                return _SERIAL

            call.side_effect = swap
            with self.assertRaises(ProtocolError):
                await read(key, h, args)

    async def test_bad_cache(self):
        h, args = fixture(BRAVO)
        h.get_firmware_version.side_effect = None
        h.get_firmware_version.return_value = h.firmware_version
        with self.assertRaises(ProtocolError):
            await read(BRAVO, h, args)
        h, args = fixture(COMBI)
        info = h.get_version.return_value
        for bad in (dict(instrument_name="Multidrop"), dict(firmware_version="Unknown"), dict(error=4)):
            h.get_version.return_value = dict(info, **bad)
            with self.assertRaises(ProtocolError):
                await read(COMBI, h, args)
        h, args = fixture(CERTUS)
        h.serial_number = "SIM-4052"
        with self.assertRaises(ValueError):
            await read(CERTUS, h, args)
        method(h, CERTUS).assert_not_called()

    async def test_closed_or_contended_sessions_never_query(self):
        for key in MODELS:
            h, args = fixture(key)
            if key == BRAVO:
                h.is_connected = False
            elif key == CERTUS:
                await h._inco._lock.acquire()
            elif key == COMBI:
                await h._command_lock.acquire()
            elif key == FX:
                h._runtime.link.is_open = False
            else:
                h._runtime.reported_settings = None
            with self.assertRaises(ValueError):
                await read(key, h, args)
            method(h, key).assert_not_called()

    async def test_one_attempt_on_failure(self):
        for key in MODELS:
            for problem in (TimeoutError, RuntimeError, asyncio.CancelledError):
                h, args = fixture(key)
                call = method(h, key)
                call.side_effect = problem
                expected = TransportTimeout if problem is TimeoutError and key != COMBI else ProtocolError
                with self.assertRaises(asyncio.CancelledError if problem is asyncio.CancelledError else expected):
                    await read(key, h, args)
                call.assert_called_once()
