"""Synthetic public-method boundary checks without constructing device objects."""
import asyncio
from collections import Counter
from types import SimpleNamespace
import unittest

from core import ProtocolError, TransportTimeout
from drivers.readbacks.reader_identity import MODELS, read_identity, _parse


async def _exercise():
    sample = {
        "agilent-benchcel-4r": (SimpleNamespace(raw_payload=bytes(66)), 66,
                                SimpleNamespace(raw_payload=bytes(65))),
        "molecular-devices-imagexpress-pico": ([{"Id": "A"}, {"id": "B"}], 2,
                                               [{"Id": "A"}, {"id": "a"}]),
        "tecan-infinite-200-pro": (False, False, 0),
    }
    check = unittest.TestCase()
    check.assertEqual(set(sample), set(MODELS))
    results = []
    for key, q in MODELS.items():
        calls = []

        async def stub(obj):
            calls.append(1)
            if isinstance(obj.value, Exception):
                raise obj.value
            return obj.value

        path, _, name = q.cls.rpartition(".")
        obj = type(name, (), {"__module__": "pylabrobot." + path, q.method: stub})()
        args = dict(hall_id=key, host_confirmed_hall_id=key)
        obj.value, expected, bad = sample[key]
        with check.assertRaises(ValueError):
            await read_identity(obj, hall_id=key, host_confirmed_hall_id="other")
        with check.assertRaises(ValueError):
            await read_identity(object(), **args)
        check.assertEqual(calls, [])
        results.append((key, "rejected"))
        reply = await read_identity(obj, **args)
        check.assertEqual(calls, [1])
        check.assertEqual(reply[q.field], expected)
        check.assertEqual(reply["hall_id"], key)
        results.append((key, "matched"))
        obj.value = bad
        with check.assertRaises(ProtocolError):
            await read_identity(obj, **args)
        check.assertEqual(len(calls), 2)
        results.append((key, "rejected"))
        obj.value = TimeoutError()
        with check.assertRaises(TransportTimeout):
            await read_identity(obj, **args)
        check.assertEqual(len(calls), 3)
        results.append((key, "error"))
    return results


def iter_checks():
    yield from asyncio.run(_exercise())


class InventoryTests(unittest.TestCase):
    def test_exact_reads(self):
        self.assertEqual(Counter(s for _, s in iter_checks()), {"matched": 3, "rejected": 6, "error": 3})

    def test_invalid_or_ambiguous_inventory(self):
        for items in (None, [], [{}], ["X"], [{"Id": "unknown"}], [{"Id": "A", "id": "B"}]):
            with self.assertRaises(ProtocolError):
                _parse("compatible_filter_count", items)
