"""Synthetic module inventory only. The mock exposes no setup or run interface."""
import asyncio
import unittest
from unittest.mock import AsyncMock

from core import ProtocolError, TransportTimeout
from drivers.readbacks.ot2_modules import MODELS, read_identity


def row(model, family, serial="OT-001", identity="slot-id-a"):
    info = type("ModuleInfo", (), {"__module__": "pylabrobot.opentrons.types"})()
    info.model, info.module_type, info.id, info.serial_number = model, family, identity, serial
    return info


def fixture(key, fault=False, variant=None):
    family, versions = MODELS[key]
    model = variant or versions[0]
    handle = type("OT2", (), {"__module__": "pylabrobot.opentrons.ot2.ot2"})()
    args = dict(hall_id=key, host_confirmed_hall_id=key, expected_model=model, expected_serial="OT-001")
    handle.list_connected_modules = AsyncMock(return_value=(
        row(model, family, "OT-002", "slot-id-b"),
        row(model, family, "OT-003" if fault else "OT-001")))
    return handle, args


class ModuleIdentity(unittest.IsolatedAsyncioTestCase):
    async def test_exact_serial_in_multiple_modules(self):
        self.assertEqual(len(MODELS), 5)
        for key, (family, versions) in MODELS.items():
            for model in versions:
                with self.subTest(key=key, model=model):
                    handle, args = fixture(key, variant=model)
                    receipt = await read_identity(handle, **args)
                    handle.list_connected_modules.assert_awaited_once_with()
                    self.assertEqual((receipt["hall_id"], receipt["model"]), (key, model))
                    self.assertTrue(receipt["serial_match"])
                    self.assertFalse(receipt["hardware_verified"])
                    self.assertNotIn("OT-00", str(receipt))
                    self.assertNotIn("slot-id", str(receipt))

    async def test_wrong_or_ambiguous_inventory(self):
        for key, (family, versions) in MODELS.items():
            good = row(versions[0], family)
            for rows in ((), [good], (None,), (good, good), (row("other", family),),
                         (row(versions[0], "other"),), (row(versions[0], family, "OT-01"),),
                         (good, row(versions[0], family, identity="other")),
                         (good, row(versions[0], family, "OT-002"))):
                with self.subTest(key=key):
                    handle, args = fixture(key)
                    handle.list_connected_modules.return_value = rows
                    with self.assertRaises(ProtocolError):
                        await read_identity(handle, **args)

    async def test_no_implicit_generation_or_unknown_serial(self):
        for key in MODELS:
            handle, args = fixture(key)
            for change in (dict(host_confirmed_hall_id="other"), dict(expected_model=None),
                           dict(expected_serial="unknown"), dict(expected_serial="0000"),
                           dict(hall_id="opentrons-magnetic-block-gen1")):
                with self.assertRaises(ValueError):
                    await read_identity(handle, **dict(args, **change))
            if key.endswith("gen1"):
                with self.assertRaises(ValueError):
                    await read_identity(handle, **dict(args, expected_model="magneticModuleV2"))
            with self.assertRaises(ValueError):
                await read_identity(object(), **args)
            handle.list_connected_modules.assert_not_awaited()

    async def test_timeout_failure_and_cancellation(self):
        for cause, error in ((TimeoutError, TransportTimeout), (OSError, ProtocolError),
                             (asyncio.CancelledError, asyncio.CancelledError)):
            handle, args = fixture("opentrons-magnetic-module-gen2")
            handle.list_connected_modules.side_effect = cause()
            with self.assertRaises(error):
                await read_identity(handle, **args)
            handle.list_connected_modules.assert_awaited_once_with()
