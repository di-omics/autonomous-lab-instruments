"""Read-only device bindings. Synthetic SDK replies, no device initialization."""
import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

from core import ProtocolError, TransportTimeout
from drivers.readbacks import session_status as ss

MODELS = ss.MODELS


def _object(name):
    module, _, cls = name.rpartition(".")
    return type(cls, (), {"__module__": "pylabrobot." + module})()


def fixture(key, fault=False):
    args = {"host_confirmed_hall_id": key}
    handle = _object(MODELS[key].cls)
    if key == ss.VANTAGE_20:
        args["arm_status_confirmed"] = True
    if key == ss.EVO:
        handle.backend = _object(ss._EVO + "EVOBackend")
        handle.backend.liha = handle
        handle.module = "C5"
        args["expected_count"] = 8
    if key == ss.PRESTO:
        handle.instrument = "KingFisher Presto"
        args["expected_serial"] = handle.serial = "TEST1234"
    if key in (ss.HHS, ss.HHC):
        args["module_index"] = handle.index = 1
    good_bad = {
        ss.HHS: (0.0, float("inf")),
        ss.HHC: (dict(middle_T=0.0, edge_T=1.1), dict(middle_T=0.0, edge_T=True)),
        ss.STAR: (True, False),
        ss.EVO: (8, 4),
        ss.PRESTO: (SimpleNamespace(status="Idle", error_code=None, error_text=None),
                    SimpleNamespace(status="Idle", error_code=5, error_text="private")),
        ss.GRINDER: ("Standby", "Not Standby"),
        ss.VANTAGE: (True, False),
        ss.VANTAGE_20: (True, False),
        ss.HERAEUS: (True, False),
        ss.NIMBUS: (False, "False"),
    }
    setattr(handle, MODELS[key].method, AsyncMock(return_value=good_bad[key][int(fault)]))
    return handle, args


class SessionTests(unittest.IsolatedAsyncioTestCase):
    async def test_identity_and_replies(self):
        for key, q in MODELS.items():
            with self.subTest(key=key):
                h, kw = fixture(key)
                call = getattr(h, q.method)
                with self.assertRaises(ValueError):
                    await ss.read_status(h, hall_id=key, **dict(kw, host_confirmed_hall_id="other"))
                with self.assertRaises(ValueError):
                    await ss.read_status(object(), hall_id=key, **kw)
                call.assert_not_called()
                report = await ss.read_status(h, hall_id=key, **kw)
                call.assert_awaited_once_with(*((1,) if key == ss.HHC else ()))
                self.assertNotIn("TEST1234", str(report))
                self.assertIs(report["hardware_verified"], False)
                self.assertEqual(report["hall_id"], key)
                bad, kw = fixture(key, True)
                with self.assertRaises(ProtocolError):
                    await ss.read_status(bad, hall_id=key, **kw)
                call.side_effect = asyncio.TimeoutError
                with self.assertRaises(TransportTimeout):
                    await ss.read_status(h, hall_id=key, **kw)
                self.assertEqual(call.await_count, 2)

    async def test_verify_module_before_read(self):
        for key, change in ((ss.HHC,dict(module_index=True)), (ss.HHS,dict(module_index=2)),
                            (ss.STAR,dict(expected_serial="0000")), (ss.EVO,dict(expected_count=True)),
                            (ss.PRESTO,dict(expected_serial="mismatch"))):
            obj, kw = fixture(key)
            with self.assertRaises(ValueError):
                await ss.read_status(obj, hall_id=key, **dict(kw, **change))
            getattr(obj, MODELS[key].method).assert_not_called()

    async def test_vantage_20_requires_explicit_support(self):
        obj, kw = fixture(ss.VANTAGE_20)
        for flag in (None, False, 1, "yes"):
            with self.assertRaises(ValueError):
                await ss.read_status(obj, hall_id=ss.VANTAGE_20, **dict(kw, arm_status_confirmed=flag))
        obj.arm_request_instrument_initialization_status.assert_not_called()

    async def test_fault_is_observed_not_cleared(self):
        obj, kw = fixture(ss.PRESTO)
        obj.get_status.return_value = SimpleNamespace(status="In error", error_code=22, error_text="private")
        record = await ss.read_status(obj, hall_id=ss.PRESTO, **kw)
        self.assertEqual(record["state"], "In error")
        self.assertNotIn("private", str(record))

    async def test_wrong_or_changed_instrument(self):
        obj, kw = fixture(ss.PRESTO)
        obj.instrument = "KingFisher Flex"
        with self.assertRaises(ValueError):
            await ss.read_status(obj, hall_id=ss.PRESTO, **kw)
        obj.get_status.assert_not_called()
        obj.instrument = "KingFisher Presto"

        async def swapped():
            obj.serial = "OTHER"
            return SimpleNamespace(status="Idle", error_code=None, error_text=None)

        obj.get_status.side_effect = swapped
        with self.assertRaises(ProtocolError):
            await ss.read_status(obj, hall_id=ss.PRESTO, **kw)
