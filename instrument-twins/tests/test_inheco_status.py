"""Offline single-read controls. No imports of PyLabRobot, pyhidapi or hardware transports."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock

from core import ProtocolError, TransportTimeout
from drivers.readbacks.inheco_status import MODELS, read_status


SERIAL = "Fixture-3841"
STACK = "legacy.storage.inheco.incubator_shaker_backend."
BOX = "inheco.control_box.InhecoTECControlBox"


def fake(path, **fields):
    module, _, name = path.rpartition(".")
    handle = type(name, (), {"__module__": "pylabrobot." + module})()
    vars(handle).update(fields)
    return handle


class SerialDevice:
    def __init__(self, request):
        self.request = request

    @property
    def serial(self):
        self.thread = threading.get_ident()
        return self.request()


def fixture(executor, key, variant=None):
    q = MODELS[key]
    variant = q.variants[0] if variant is None else variant
    options = dict(hall_id=key, host_confirmed_hall_id=key, expected_variant=variant)
    request = AsyncMock(return_value=SERIAL)
    if q.method == "request_status":
        if key == "inheco-scila":
            request.return_value = "Standby"
            handle = fake(q.cls, model="Inheco SCILA", request_status=request,
                          _sila_interface=SimpleNamespace(_server=object()))
        else:
            request.return_value = "Idle"
            handle = fake(q.cls, variant=variant, _connected=True, request_status=request)
    else:
        options["expected_serial"] = SERIAL
        if q.method == "request_serial_number":
            options["expected_index"] = 0
            backend = fake(STACK + "InhecoIncubatorShakerStackBackend",
                           unit_composition=[variant], setup_finished=True)
            handle = fake(q.cls, index=0, backend=backend, request_serial_number=request)
        else:
            box = fake(BOX, io=fake("io.hid.HID", vid=0x03EB, pid=0x2023, serial_number=SERIAL,
                                    _executor=executor, device=object()))
            if q.method == "request_device_info":
                options["expected_index"] = 1
                handle = fake(q.cls, index=1, interface=box, model=variant, request_device_info=request)
            else:
                request = Mock(return_value=SERIAL)
                box.io.device = SerialDevice(request)
                handle = box
    return handle, request, options

class TestInhecoStatus(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.executor = ThreadPoolExecutor(max_workers=1)
        self.addCleanup(self.executor.shutdown)

    def fixture(self, key, variant=None):
        return fixture(self.executor, key, variant)

    async def test_every_supported_variant_issues_exactly_one_passive_read(self):
        root = Path(__file__).resolve().parents[1]
        rows = json.loads((root / "fleet/interfaces/catalog.json").read_bytes())["instruments"]
        ids = {k for k, row in rows.items() if k.startswith("inheco-")
               and row["interface_status"] == "device_route_listed"}
        self.assertEqual(ids, set(MODELS))
        self.assertEqual(len(ids), 16)
        for key, q in MODELS.items():
            for variant in q.variants:
                with self.subTest(key=key, variant=variant):
                    handle, request, args = self.fixture(key, variant)
                    result = await read_status(handle, **args)
                    self.assertEqual(result["hall_id"], key)
                    self.assertEqual(result["variant"], variant)
                    self.assertNotIn(SERIAL, json.dumps(result))
                    self.assertIs(result["hardware_verified"], False)
                    if q.method == "request_status":
                        self.assertEqual(result["state"], request.return_value)
                        self.assertEqual(result["identity_source"], "host")
                        self.assertNotIn("serial_match", result)
                    else:
                        self.assertIs(result["serial_match"], True)
                    if q.cls == BOX:
                        request.assert_called_once_with()
                        self.assertNotEqual(handle.io.device.thread, threading.get_ident())
                    else:
                        expected = (2,) if q.method == "request_device_info" else ()
                        request.assert_awaited_once_with(*expected)

    async def test_each_id_rejects_mismatches_before_read(self):
        for key, q in MODELS.items():
            with self.subTest(key=key):
                handle, request, args = self.fixture(key)
                for change in [{"host_confirmed_hall_id": "other"}, {"expected_variant": "unverified"},
                               {"expected_index": True}, {"expected_serial": "N/A"}]:
                    with self.assertRaises(ValueError):
                        await read_status(handle, **dict(args, **change))
                with self.assertRaises(ValueError):
                    await read_status(object(), **args)
                if q.method == "request_device_info":
                    handle.model = "other"
                elif q.method == "request_serial_number":
                    handle.backend.unit_composition[0] = "unknown"
                elif q.cls == BOX:
                    handle.io.serial_number = "other"
                elif key == "inheco-scila":
                    handle._sila_interface._server = None
                else:
                    handle.variant = 384 if handle.variant == 96 else 96
                with self.assertRaises(ValueError):
                    await read_status(handle, **args)
                request.assert_not_called()

    async def test_each_id_rejects_bad_replies_and_does_not_retry(self):
        for key in MODELS:
            for bad in ("wrong-serial", None, "Unknown", True, b"fixture", RuntimeError(SERIAL), TimeoutError()):
                with self.subTest(key=key, bad=bad):
                    handle, request, args = self.fixture(key)
                    if isinstance(bad, Exception):
                        request.side_effect = bad
                    else:
                        request.return_value = bad
                    expected = TransportTimeout if isinstance(bad, TimeoutError) else ProtocolError
                    with self.assertRaises(expected) as raised:
                        await read_status(handle, **args)
                    self.assertNotIn(SERIAL, str(raised.exception))
                    self.assertEqual(request.call_count, 1)

    async def test_odtc_fault_is_preserved_and_cancellation_propagates(self):
        handle, request, args = self.fixture("inheco-odtc-96")
        request.return_value = "InError"
        self.assertEqual((await read_status(handle, **args))["state"], "InError")
        request.side_effect = asyncio.CancelledError
        with self.assertRaises(asyncio.CancelledError):
            await read_status(handle, **args)

    async def test_control_box_checks_the_live_descriptor_not_just_a_cached_serial(self):
        handle, request, args = self.fixture("inheco-multi-tec-control-mtc")

        def swap():
            handle.io.device = object()
            return SERIAL

        request.side_effect = swap
        with self.assertRaises(ProtocolError):
            await read_status(handle, **args)
        request.assert_called_once_with()
