"""HighRes identity queries with synthetic SDK responses only."""

from datetime import datetime, timezone
import json
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock

from core import ProtocolError, TransportTimeout
from drivers.readbacks.highres_identity import MODELS, read_version


STORES = {
    "highres-biosolutions-ambistore": ("ambi_store", "AmbiStore"),
    "highres-biosolutions-steristore": ("steri_store", "SteriStore"),
    "highres-biosolutions-tundrastore": ("tundra_store", "TundraStore"),
}
LABEL = "TEST-1400-001"


def fixture(key):
    module, model = STORES[key]
    cls = type(model, (), {"__module__": "pylabrobot.high_res.sample_storage." + module})
    handle = cls()
    handle.model = model
    version = SimpleNamespace(product_name=model, serial_number=LABEL, firmware_version="3.0.0.119",
                              firmware_build="B200", raw={"Product Name": model,
                              "Serial Number": LABEL, "Firmware Version": "3.0.0.119"})
    handle.request_version = AsyncMock(return_value=version)
    return handle, dict(hall_id=key, host_confirmed_hall_id=key, expected_serial=LABEL)


class HighResIdentityTests(unittest.IsolatedAsyncioTestCase):
    async def test_each_version_once_and_redacted(self):
        self.assertEqual(set(STORES), set(MODELS))
        for key, (_, model) in STORES.items():
            with self.subTest(key=key):
                handle, args = fixture(key)
                result = await read_version(handle, **args)
                handle.request_version.assert_awaited_once_with()
                self.assertEqual(result["hall_id"], key)
                self.assertEqual(result["product_name"], model)
                self.assertEqual(result["firmware_version"], "3.0.0.119")
                self.assertTrue(result["serial_match"])
                self.assertFalse(result["hardware_verified"])
                self.assertNotIn(LABEL, json.dumps(result))
                self.assertEqual(datetime.fromisoformat(result["host_read_utc"]).tzinfo, timezone.utc)

    async def test_all_mismatched_classes_configurations_and_host_labels_rejected(self):
        for key in STORES:
            handle, args = fixture(key)
            for other in STORES:
                if key == other:
                    continue
                with self.subTest(key=key, other=other):
                    wrong, _ = fixture(other)
                    wrong.model = handle.model
                    with self.assertRaises(ValueError):
                        await read_version(wrong, **args)
                    wrong.request_version.assert_not_awaited()
                    with self.assertRaises(ValueError):
                        await read_version(handle, **dict(args, host_confirmed_hall_id=other))
            for bad in ("-", "unknown", "N/A", None, "0", " TEST-1"):
                with self.assertRaises(ValueError):
                    await read_version(handle, **dict(args, expected_serial=bad))
            handle.model = "HighResSampleStorage"
            with self.assertRaises(ValueError):
                await read_version(handle, **args)
            handle.request_version.assert_not_awaited()

    async def test_all_products_reject_wrong_units_and_incomplete_versions(self):
        for key in STORES:
            for field, bad in (("serial_number", "TEST-1400-002"), ("product_name", "Other"),
                               ("product_name", None), ("firmware_version", None),
                               ("firmware_version", "ERROR 20"), ("firmware_version", "0.0.0"),
                               ("firmware_version", "3.0\n"), ("raw", {}), ("raw", None)):
                with self.subTest(key=key, field=field, bad=bad):
                    handle, args = fixture(key)
                    setattr(handle.request_version.return_value, field, bad)
                    with self.assertRaises(ProtocolError):
                        await read_version(handle, **args)
                    handle.request_version.assert_awaited_once_with()
            handle, args = fixture(key)
            handle.request_version.return_value.raw["Serial Number"] = "TEST-999"
            with self.assertRaises(ProtocolError):
                await read_version(handle, **args)

    async def test_all_products_fail_on_timeout_and_driver_exception_without_retries(self):
        for key in STORES:
            for error, expected in ((TimeoutError(), TransportTimeout), (OSError(), ProtocolError)):
                with self.subTest(key=key, error=error):
                    handle, args = fixture(key)
                    handle.request_version.side_effect = error
                    with self.assertRaises(expected):
                        await read_version(handle, **args)
                    handle.request_version.assert_awaited_once_with()
