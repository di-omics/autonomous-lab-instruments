"""Synthetic replay of cached fields. No transport or upstream driver is installed or invoked."""

import asyncio
from collections import Counter
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from core import ProtocolError
from drivers.readbacks import hettich_identity
from drivers.readbacks.hettich_identity import read_identity


CASES = {
    "hettich-mikro-220-robotic": ("HettichMikro220RoboticCentrifuge", "MIKRO 220 POS", 0xE800),
    "hettich-rotanta-460-robotic": ("HettichRotanta460RoboticCentrifuge", "ROTANTA 460 R POS", 0xC901),
    "hettich-rotina-380-robotic": ("HettichRotina380RoboticCentrifuge", "ROTINA 380 POS", 0x8800),
}


def fixture(key):
    name, model, code = CASES[key]
    driver = type(name, (), {"__module__": "pylabrobot.hettich.centrifuge"})()
    driver.state = SimpleNamespace(connection="connected", activity="idle", recovery_required=False)
    driver.device_type_code = code
    driver.device_type = model
    driver.software_version = "01.21"
    driver.private_label = "fixture-382"
    return driver, dict(hall_id=key, host_confirmed_hall_id=key)


async def _run():
    check = unittest.TestCase()
    seen = []
    check.assertEqual(set(CASES), set(hettich_identity.MODELS))
    for key in CASES:
        handle, args = fixture(key)
        with patch.object(hettich_identity, "_source_digest", return_value="wrong"):
            with check.assertRaises(ValueError):
                await read_identity(handle, **args)
        with patch.object(hettich_identity, "_source_digest", return_value=hettich_identity.SOURCE_SHA256):
            with check.assertRaises(ValueError):
                await read_identity(handle, **dict(args, host_confirmed_hall_id="other"))
            seen.append((key, "rejected"))
            result = await read_identity(handle, **args)
            check.assertEqual(result["hall_id"], key)
            check.assertEqual(result["model"], CASES[key][1])
            check.assertEqual(result["firmware"], "01.21")
            check.assertIs(result["hardware_verified"], False)
            check.assertIs(result["live_read"], False)
            check.assertNotIn(handle.private_label, json.dumps(result))
            seen.append((key, "matched"))
            handle.device_type_code = 0x8901  # Different, refrigerated ROTINA variant
            with check.assertRaises(ProtocolError):
                await read_identity(handle, **args)
            seen.append((key, "rejected"))
            del handle.state
            with check.assertRaisesRegex(ProtocolError, "metadata unavailable"):
                await read_identity(handle, **args)
            seen.append((key, "error"))
    return seen


def iter_checks():
    yield from asyncio.run(_run())


class HettichIdentityTests(unittest.TestCase):
    def test_cached_identity_controls(self):
        self.assertEqual(Counter(event for _, event in iter_checks()),
                         {"matched": 3, "rejected": 6, "error": 3})


class IdentityGuards(unittest.IsolatedAsyncioTestCase):
    async def test_model_variants_and_host_binding(self):
        handle, args = fixture("hettich-mikro-220-robotic")
        with patch.object(hettich_identity, "_source_digest", return_value=hettich_identity.SOURCE_SHA256):
            handle.device_type_code = 0xE801
            self.assertEqual((await read_identity(handle, **args))["model"], "MIKRO 220 POS")
            for other in ("hettich-rotanta-460-robotic", "hettich-sbs-300-r-robotic"):
                with self.assertRaises(ValueError):
                    await read_identity(handle, hall_id=other, host_confirmed_hall_id=other)
            with self.assertRaises(TypeError):
                await read_identity(handle, expected_serial="fixture-382", **args)

    async def test_reject_missing_or_inconsistent_cache(self):
        for key in CASES:
            with self.subTest(hall_id=key), patch.object(
                    hettich_identity, "_source_digest", return_value=hettich_identity.SOURCE_SHA256):
                for field, bad in (("device_type_code", [None, 0, True, "0x8800"]),
                                   ("device_type", [None, "other", "ROTINA 380 R POS"]),
                                   ("software_version", ["1.21", "01.21\n", "FF.FF", "00.00", "41.10", None, 1.21])):
                    for value in bad:
                        handle, args = fixture(key)
                        setattr(handle, field, value)
                        with self.assertRaises(ProtocolError):
                            await read_identity(handle, **args)
                for field, value in (("connection", "disconnected"), ("activity", "setting_up"),
                                     ("recovery_required", True)):
                    handle, args = fixture(key)
                    setattr(handle.state, field, value)
                    with self.assertRaises(ProtocolError):
                        await read_identity(handle, **args)
