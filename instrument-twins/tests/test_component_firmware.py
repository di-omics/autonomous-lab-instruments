"""Synthetic async SDK doubles only. No driver import or hardware connection."""

import asyncio
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock

from core import ProtocolError, TransportTimeout
from drivers.readbacks.component_firmware import CELIGO, KX2, ROUTES

MODELS = tuple(ROUTES)


def _fake(path, **fields):
    module, name = path.rsplit(".", 1)
    obj = type(name, (), {"__module__": module})()
    vars(obj).update(fields)
    return obj


def _info(index, version):
    return _fake("pylabrobot.revvity.celigo.celigo.ControllerInfo", device_index=index,
                 firmware_version=version, uart_buffer_length=512)


def fixture(key, fault=False):
    args = dict(host_confirmed_hall_id=key)
    if key == KX2:
        handle = _fake("pylabrobot.paa.kx2.kx2.KX2", setup_finished=True,
                       io=SimpleNamespace(connected=True), motion_node_ids=[1, 2, 3, 4],
                       request_drive_version=AsyncMock(return_value="ERROR 4" if fault else "v1.02.3"))
        args.update(node_id=2, host_confirmed_node_id=2)
    elif key == CELIGO:
        handle = _fake("pylabrobot.revvity.celigo.celigo.Celigo", _connected=True,
                       controller_info=_info(0, (1, 2, 0)),
                       request_controller_info=AsyncMock(return_value=_info(int(fault), (1, 3, 0))))
        args.update(expected_device_index=0)
    else:
        raise ValueError(key)
    return handle, args


def method(handle, key):
    return handle.request_drive_version if key == KX2 else handle.request_controller_info


class FirmwareTests(unittest.IsolatedAsyncioTestCase):
    async def test_only_one_component_version(self):
        for key in MODELS:
            handle, args = fixture(key)
            reply = await ROUTES[key].operation(handle, hall_id=key, **args)
            expected = (dict(component="drive", node_id=2, firmware="v1.02.3") if key == KX2
                        else dict(component="controller", device_index=0, firmware="1.3.0"))
            self.assertEqual(reply, dict(hall_id=key, identity_source="host", hardware_verified=False, **expected))
            method(handle, key).assert_awaited_once_with(*((2,) if key == KX2 else ()))

    async def test_bad_binding_fails_before_query(self):
        for key in MODELS:
            handle, args = fixture(key)
            bad = ([dict(node_id=3), dict(host_confirmed_node_id=True),
                    dict(node_id=5, host_confirmed_node_id=5)] if key == KX2
                   else [dict(expected_device_index=False), dict(expected_device_index=1)])
            for update in bad + [dict(host_confirmed_hall_id="other"), dict(hall_id="other")]:
                with self.assertRaises(ValueError):
                    await ROUTES[key].operation(handle, **dict(dict(args, hall_id=key), **update))
            with self.assertRaises(ValueError):
                await ROUTES[key].operation(SimpleNamespace(**vars(handle)), hall_id=key, **args)
            if key == KX2:
                handle.io.connected = False
            else:
                handle._connected = False
            with self.assertRaises(ValueError):
                await ROUTES[key].operation(handle, hall_id=key, **args)
            method(handle, key).assert_not_awaited()

    async def test_invalid_or_crossed_reply(self):
        for key in MODELS:
            handle, args = fixture(key, fault=True)
            call = method(handle, key)
            malformed = (["", b"1.2", "1.2\n", "v1.3 extra", "0." * 64, "１.２"] if key == KX2
                         else [_info(False, (1, 0, 2)), SimpleNamespace(device_index=0, firmware_version=(1, 2, 3))]
                         + [_info(0, v) for v in ([1, 3, 0], (1,), (1, True, 0), (1, -1, 0), (1, 3, 256))])
            for value in [call.return_value, None] + malformed:
                call.return_value = value
                with self.assertRaises(ProtocolError):
                    await ROUTES[key].operation(handle, hall_id=key, **args)

    async def test_session_change_and_failures_do_not_retry(self):
        for key in MODELS:
            for failure, error in ((TimeoutError, TransportTimeout), (ValueError, ProtocolError),
                                   (asyncio.CancelledError, asyncio.CancelledError), (None, ProtocolError)):
                handle, args = fixture(key)
                call = method(handle, key)

                def change(*unused):
                    if key == KX2:
                        handle.motion_node_ids.remove(2)
                    else:
                        handle.controller_info = _info(1, (1, 3, 0))
                    return call.return_value

                call.side_effect = failure or change
                with self.assertRaises(error):
                    await ROUTES[key].operation(handle, hall_id=key, **args)
                call.assert_awaited_once()
