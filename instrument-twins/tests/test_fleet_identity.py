"""Recorded behavior at the public SDK boundary, with in-memory objects only."""
import asyncio
from collections import Counter
from datetime import date
from enum import IntFlag
import json
from types import SimpleNamespace
import unittest

from core import ProtocolError, TransportTimeout
from drivers.readbacks import inventory_for, fleet_identity as inventory

SERIAL = "HOST12345"


def inputs(q):
    if q.field == "serial_match":
        return SERIAL, True, "WRONG"
    if q.field == "version_report":
        if q.variant:
            return (SimpleNamespace(product_name=q.variant, firmware_version="3.0.1", serial_number=SERIAL),
                    "3.0.1", SimpleNamespace(product_name="Other", firmware_version="3.0.1", serial_number=SERIAL))
        return ({"Version": "MS-1.3.3", "Serial Number": SERIAL}, "MS-1.3.3",
                {"Version": "MS-1.3.3", "Serial Number": "WRONG"})
    if q.field == "status_mask":
        cls = IntFlag(q.variant, {"FLAG": 4}, module="pylabrobot." + q.cls.rpartition(".")[0])
        return cls.FLAG, 4, 4
    if q.field == "module_model":
        model = q.variant or "magneticModuleV1"
        item = SimpleNamespace(model=model, serial_number=SERIAL)
        return (item,), model, (item, item)
    return {
        "firmware": ("v1.2", "v1.2", "Error 43"),
        "firmware_build": (("7.6S", date(2021, 11, 5)), {"version": "7.6S", "reported_date": "2021-11-05"},
                           ("7.6S", "2021-11-05")),
        "status_codes": ((1, 2, 0), [1, 2, 0], (False, 2, 0)),
        "version_tokens": (["FW", "1.2"], "FW 1.2", ["FW", "UNKNOWN"]),
        "api_version": (12345, 12345, True),
    }[q.field]


def kwargs(key, q):
    args = {"host_confirmed_hall_id": key}
    if q.field in ("version_report", "module_model", "serial_match"):
        args["expected_serial"] = SERIAL
    return args


async def exercise():
    check = unittest.TestCase()
    records = []
    for key, q in inventory.MODELS.items():
        module, _, name = q.cls.rpartition(".")
        calls = []
        good, expected, bad = inputs(q)
        async def mock(handle, **params):
            calls.append(params)
            if isinstance(handle.answer, Exception):
                raise handle.answer
            return handle.answer
        handle = type(name, (), {"__module__": "pylabrobot." + module, q.method: mock, "num_shakers": 1})()
        handle.answer = good
        read = inventory_for(key).operation
        args = kwargs(key, q)
        with check.assertRaises(ValueError):
            await read(handle, **dict(args, host_confirmed_hall_id="another-id"))
        with check.assertRaises(ValueError):
            await read(object(), **args)
        if "expected_serial" in args:
            with check.assertRaises(ValueError):
                await read(handle, **dict(args, expected_serial="unknown"))
        check.assertEqual(calls, [])
        records.append((key, "rejected"))
        result = await read(handle, **args)
        check.assertEqual(result["hall_id"], key)
        check.assertEqual(result[q.field], expected)
        check.assertNotIn(SERIAL, json.dumps(result))
        check.assertEqual(calls, [{"board": 12} if key == "formulatrix-lc3-chip-carousel" else {}])
        records.append((key, "matched"))
        handle.answer = bad
        with check.assertRaises(ProtocolError):
            await read(handle, **args)
        records.append((key, "rejected"))
        handle.answer = TimeoutError()
        with check.assertRaises(TransportTimeout):
            await read(handle, **args)
        records.append((key, "error"))
        check.assertEqual(len(calls), 3)
    return records


def iter_checks():
    yield from asyncio.run(exercise())


class SyntheticReaders(unittest.TestCase):
    def test_all_inventory_routes(self):
        n = len(inventory.MODELS)
        self.assertEqual(n, 22)
        self.assertEqual(Counter(v for _, v in iter_checks()),
                         {"matched": n, "rejected": 2 * n, "error": n})

    def test_generation_and_serial_cannot_be_substituted(self):
        v1 = inventory.MODELS["opentrons-magnetic-module-gen1"]
        for model, serial in [("magneticModuleV2", SERIAL), ("magneticModuleV1", "WRONG")]:
            with self.assertRaises(ProtocolError):
                inventory._parse(v1, (SimpleNamespace(model=model, serial_number=serial),), SERIAL)

    def test_reject_ambiguous_bus(self):
        key = "bigbear-orbital-shaker"
        q = inventory.MODELS[key]
        module, _, name = q.cls.rpartition(".")
        obj = type(name, (), {"__module__": "pylabrobot." + module, "num_shakers": 2})()
        with self.assertRaises(ValueError):
            asyncio.run(inventory_for(key).operation(obj, **kwargs(key, q)))
