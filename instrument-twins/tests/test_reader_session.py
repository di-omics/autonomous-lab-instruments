"""Synthetic SDK replies only. No reader package or hardware connection required."""

import asyncio
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock

from core import ProtocolError, TransportTimeout
from drivers.readbacks.reader_session import POWERWAVE, ROUTES, TECAN

MODELS = tuple(ROUTES)


def _fake(path, **fields):
    module, name = path.rsplit(".", 1)
    obj = type(name, (), {"__module__": module})()
    vars(obj).update(fields)
    return obj


def fixture(key, fault=False):
    args = dict(host_confirmed_hall_id=key)
    if key == TECAN:
        handle = _fake("pylabrobot.tecan.infinite_m1000_pro.InfiniteM1000Pro",
                       usb=object(), _lock=asyncio.Lock(), _buffer=bytearray(),
                       _ready=True, _initialized=True, _startup_done=True,
                       request_instrument_status=AsyncMock(return_value="error" if fault else "standby"))
    elif key == POWERWAVE:
        args.update(expected_port="COM5")
        handle = _fake("pylabrobot.agilent.biotek.powerwave.powerwave.PowerWaveX",
                       io=object(), port="COM5", model="PowerWaveX", connected=True,
                       _port_owner=None, _halt_owner=None,
                       request_model=AsyncMock(return_value="PowerWaveX Select" if fault else "PowerWaveX"))
    else:
        raise ValueError(key)
    return handle, args


def _method(handle, key):
    return handle.request_instrument_status if key == TECAN else handle.request_model


class ReaderSessionTests(unittest.IsolatedAsyncioTestCase):
    async def test_one_query_and_limited_scope(self):
        for key, expected in ((TECAN, {"status": "standby"}), (TECAN, {"status": "busy"}),
                              (POWERWAVE, {"model": "PowerWaveX"})):
            handle, args = fixture(key)
            method = _method(handle, key)
            method.return_value = next(iter(expected.values()))
            result = await ROUTES[key].operation(handle, hall_id=key, **args)
            self.assertEqual(result, dict(hall_id=key, identity_source="host", hardware_verified=False, **expected))
            method.assert_awaited_once_with()

    async def test_reject_unconfirmed_or_wrong_handle_without_query(self):
        for key in MODELS:
            handle, args = fixture(key)
            query = ROUTES[key].operation
            for change in (dict(hall_id="other"), dict(host_confirmed_hall_id="other")):
                with self.assertRaises(ValueError):
                    await query(handle, **dict(dict(hall_id=key, **args), **change))
            with self.assertRaises(ValueError):
                await query(SimpleNamespace(**vars(handle)), hall_id=key, **args)
            if key == POWERWAVE:
                for port in ("COM6", None, " COM5"):
                    with self.assertRaises(ValueError):
                        await query(handle, hall_id=key, **dict(args, expected_port=port))
            _method(handle, key).assert_not_awaited()

    async def test_pending_bytes_and_owned_lock_are_untouched(self):
        handle, args = fixture(TECAN)
        handle._buffer.extend(b"pending")
        with self.assertRaises(ValueError):
            await ROUTES[TECAN].operation(handle, hall_id=TECAN, **args)
        self.assertEqual(handle._buffer, b"pending")
        handle._buffer.clear()
        async with handle._lock:
            with self.assertRaises(ValueError):
                await ROUTES[TECAN].operation(handle, hall_id=TECAN, **args)
        handle.request_instrument_status.assert_not_awaited()

    async def test_session_checks_before_and_after_query(self):
        for key, fields in ((TECAN, dict(_ready=1, _initialized=False, _startup_done=False,
                                         usb=None, _buffer=bytearray(b"pending"), _lock=None)),
                            (POWERWAVE, dict(connected=1, model="PowerWaveX Select", port="COM6",
                                             _port_owner=object(), _halt_owner=object(), io=None))):
            for name, value in fields.items():
                with self.subTest(key=key, field=name):
                    handle, args = fixture(key)
                    setattr(handle, name, value)
                    with self.assertRaises(ValueError):
                        await ROUTES[key].operation(handle, hall_id=key, **args)
                    _method(handle, key).assert_not_awaited()
            for name, value in list(fields.items()) + [("usb" if key == TECAN else "io", object())]:
                with self.subTest(key=key, changed=name):
                    handle, args = fixture(key)
                    method = _method(handle, key)

                    def change():
                        setattr(handle, name, value)
                        return method.return_value

                    method.side_effect = change
                    with self.assertRaises(ProtocolError):
                        await ROUTES[key].operation(handle, hall_id=key, **args)
                    method.assert_awaited_once_with()

    async def test_strict_replies(self):
        for key in MODELS:
            handle, args = fixture(key, fault=True)
            method = _method(handle, key)
            invalid = ("ST", "Busy", "standby ") if key == TECAN else (
                "PowerWave 200", "PowerWaveX w/ Incubator", "PowerWaveX 340 w/ Incubator", "PowerWaveX ")
            for value in (method.return_value, True, b"busy", None) + invalid:
                method.return_value = value
                with self.assertRaises(ProtocolError):
                    await ROUTES[key].operation(handle, hall_id=key, **args)

    async def test_does_not_retry_or_swallow_cancellation(self):
        for key in MODELS:
            for failure, error in ((TimeoutError, TransportTimeout), (asyncio.TimeoutError, TransportTimeout),
                                   (ValueError, ProtocolError), (asyncio.CancelledError, asyncio.CancelledError)):
                handle, args = fixture(key)
                method = _method(handle, key)
                method.side_effect = failure
                with self.assertRaises(error):
                    await ROUTES[key].operation(handle, hall_id=key, **args)
                method.assert_awaited_once_with()
