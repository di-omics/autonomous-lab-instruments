"""In-memory SDK contract checks. No hardware, vendor runtime or network."""
import asyncio
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import json
from types import SimpleNamespace
import unittest

from core import ProtocolError, TransportTimeout
from drivers.readbacks.potentiostat_identity import MODELS, read_identity


SERIAL = "00TEST42"
MULTI = {"palmsens-multiemstat4", "palmsens-multipalmsens4"}
FAMILY = {
    "palmsens-emstat4r": "EmStat4LR", "palmsens-emstat4s": "EmStat4HR",
    "palmsens-emstat4x": "EmStat4HR", "palmsens-multiemstat4": "EmStat4LR",
    "palmsens-multipalmsens4": "PalmSens4", "palmsens-nexus": "Nexus",
    "palmsens-palmsens3": "PalmSens3", "palmsens-palmsens4": "PalmSens4",
    "palmsens-sensit-bt": "EmStatPico",
}


class InstrumentManagerAsync:
    __module__ = "pypalmsens._instruments.instrument_manager_async"

    def __init__(self, key):
        self.instrument = SimpleNamespace(channel=2 if key in MULTI else -1)
        self.capabilities = SimpleNamespace(device_type=FAMILY[key], serial_number=SERIAL)
        self.serial = SERIAL
        self.read_count = 0
        self.connected = True
        self.on_read = None

    def is_connected(self):
        return self.connected

    async def get_instrument_serial(self):
        self.read_count += 1
        if self.on_read:
            self.on_read(self)
        if isinstance(self.serial, BaseException):
            raise self.serial
        return self.serial


def _args(key):
    return dict(hall_id=key, host_confirmed_hall_id=key, expected_serial=SERIAL,
                expected_channel=2 if key in MULTI else None)


async def _check(key):
    test = unittest.TestCase()
    args = _args(key)
    manager = InstrumentManagerAsync(key)
    result = await read_identity(manager, **args)
    test.assertEqual(manager.read_count, 1)
    test.assertIs(result["serial_match"], True)
    test.assertEqual(result["hall_id"], key)
    test.assertEqual(result["channel"], args["expected_channel"])
    test.assertEqual(result["device_type"], FAMILY[key])
    test.assertEqual(result["model_source"], "host")
    test.assertNotIn(SERIAL, json.dumps(result))
    test.assertEqual(datetime.fromisoformat(result["host_read_utc"]).tzinfo, timezone.utc)
    yield key, "matched"

    for field, value in [("serial", SERIAL[2:]), ("serial", None), ("serial", SERIAL.lower()),
                         ("connected", False), ("connected", 1)]:
        manager = InstrumentManagerAsync(key)
        setattr(manager, field, value)
        with test.assertRaises(ProtocolError):
            await read_identity(manager, **args)
        test.assertEqual(manager.read_count, int(field == "serial"))
        yield key, "rejected"

    for section, field, value in [("instrument", "channel", 3),
                                  ("capabilities", "serial_number", "unknown"),
                                  ("capabilities", "device_type", "EmStat4Bootloader")]:
        manager = InstrumentManagerAsync(key)
        setattr(getattr(manager, section), field, value)
        with test.assertRaises(ProtocolError):
            await read_identity(manager, **args)
        test.assertEqual(manager.read_count, 0)
        yield key, "rejected"

    for failure, error in [(TimeoutError(), TransportTimeout), (ConnectionError(), ProtocolError)]:
        manager = InstrumentManagerAsync(key)
        manager.serial = failure
        with test.assertRaises(error):
            await read_identity(manager, **args)
        test.assertEqual(manager.read_count, 1)
        yield key, "error"


def iter_checks():
    """Synchronous iterator for the offline batch runner."""
    async def run():
        return [entry for key in FAMILY async for entry in _check(key)]
    yield from asyncio.run(run())


class IdentityTests(unittest.TestCase):
    def test_all_bindings(self):
        catalog = json.loads((Path(__file__).resolve().parents[1] / "fleet/interfaces/catalog.json").read_bytes())
        self.assertEqual(set(FAMILY), set(MODELS))
        self.assertEqual({key for key in catalog["instruments"] if key.startswith("palmsens-")}, set(FAMILY))
        actual = Counter(iter_checks())
        for key in FAMILY:
            self.assertEqual(actual[key, "matched"], 1)
            self.assertEqual(actual[key, "rejected"], 8)
            self.assertEqual(actual[key, "error"], 2)


class GuardTests(unittest.IsolatedAsyncioTestCase):
    async def test_input_errors_before_sdk_read(self):
        for key in FAMILY:
            manager = InstrumentManagerAsync(key)
            for change in [dict(expected_serial=v) for v in ("?", "unknown", "", "000", 123, " 0ABC", "00X\n")] + [
                dict(expected_channel=False), dict(expected_channel=-1), dict(hall_id="unknown"),
                dict(host_confirmed_hall_id="another")
            ]:
                with self.assertRaises(ValueError):
                    await read_identity(manager, **{**_args(key), **change})
            self.assertEqual(manager.read_count, 0)
            with self.assertRaises(ValueError):
                await read_identity(SimpleNamespace(), **_args(key))

    async def test_unsupported_channel_and_identity_changes(self):
        key = "palmsens-multiemstat4"
        for mutation in (
            lambda m: setattr(m, "connected", False),
            lambda m: setattr(m, "instrument", SimpleNamespace(channel=2)),
            lambda m: setattr(m.instrument, "channel", 3),
            lambda m: setattr(m.capabilities, "device_type", "EmStat4HR"),
            lambda m: setattr(m.capabilities, "serial_number", "OTHER34"),
        ):
            manager = InstrumentManagerAsync(key)
            manager.on_read = mutation
            with self.assertRaises(ProtocolError):
                await read_identity(manager, **_args(key))
            self.assertEqual(manager.read_count, 1)
        with self.assertRaises(ValueError):
            await read_identity(manager, **{**_args(key), "expected_channel": None})
