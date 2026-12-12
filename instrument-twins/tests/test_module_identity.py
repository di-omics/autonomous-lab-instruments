"""In-memory single-call SDK doubles. No connection or hardware side effects."""

import asyncio
from collections import Counter
import json
from pathlib import Path
import unittest

from core import ProtocolError, TransportTimeout
from drivers.readbacks.module_identity import MODELS, read_identity


SERIAL = "0000012345"
PARTS = {
    "qinstruments-bioshake-3000": "2016-0016",
    "qinstruments-bioshake-3000-elm": "2016-0017",
    "qinstruments-bioshake-3000-t-elm": "2016-0517",
    "qinstruments-bioshake-5000-elm": "2016-0022",
    "qinstruments-bioshake-d30-t-elm": "2016-0518",
    "qinstruments-bioshake-q1": "2016-0600",
    "qinstruments-bioshake-q2": "2016-0620",
    "qinstruments-coldplate": "2016-0110",
    "qinstruments-heatplate": "2016-0100",
}
STACK = {
    "inheco-single-plate-incubator-mp": "incubator_mp",
    "inheco-single-plate-incubator-dwp": "incubator_dwp",
    "inheco-single-plate-incubator-shaker-dwp": "incubator_shaker_dwp",
    "inheco-single-plate-incubator-shaker-mp": "incubator_shaker_mp",
    "inheco-single-plate-incubator-mp-dwp": "incubator_dwp",
}
MODULES = {"inheco-cpac-microplate": None, "inheco-cpac-ultraflat": "inheco_cpac_ultraflat",
           "inheco-thermoshake": "inheco_thermoshake"}
STATUS = {"inheco-scila": "Standby", "inheco-odtc-384": "Busy", "inheco-odtc-96": "Idle"}


def fixture(key):
    kwargs = dict(hall_id=key, host_confirmed_hall_id=key)
    calls = []

    def respond(*args):
        calls.append(args)
        if isinstance(obj.reply, BaseException):
            raise obj.reply
        return obj.reply

    async def async_respond(*args):
        return respond(*args)

    if key in PARTS:
        cls = "controllably.Make.Mixture.QInstruments.qinstruments_api.qinstruments_api.QInstrumentsDevice"
        method, args, value = "getSerial", (), SERIAL
        kwargs.update(expected_serial=SERIAL, expected_part=PARTS[key])
    elif key in MODULES:
        cls = ("pylabrobot.inheco.thermoshake.InhecoThermoShake" if key == "inheco-thermoshake"
               else "pylabrobot.inheco.cpac.InhecoCPAC")
        method, args, value = "request_device_info", (2,), SERIAL
        kwargs.update(expected_serial=SERIAL, expected_index=4)
    elif key in STACK:
        cls = "pylabrobot.legacy.storage.inheco.incubator_shaker_backend.InhecoIncubatorShakerStackBackend"
        method, args, value = "request_incubator_type", (3,), STACK[key]
        kwargs.update(expected_index=3)
    else:
        cls = ("pylabrobot.inheco.scila.scila.SCILA" if key == "inheco-scila"
               else "pylabrobot.inheco.odtc.odtc.ODTC")
        method, args, value = "request_status", (), STATUS[key]
    module, _, name = cls.rpartition(".")
    obj = type(name, (), {"__module__": module})()
    setattr(obj, method, respond if key in PARTS else async_respond)
    if key in MODULES:
        obj.index, obj.model = 4, MODULES[key]
    if key.startswith("inheco-odtc-"):
        obj.variant = int(key.split("-")[-1])
    obj.reply = value
    return obj, kwargs, calls, args


async def _exercise():
    check = unittest.TestCase()
    check.assertEqual(set(MODELS), set(PARTS) | set(MODULES) | set(STACK) | set(STATUS))
    results = []
    for key in sorted(MODELS):
        obj, kwargs, calls, args = fixture(key)
        actual = await read_identity(obj, **kwargs)
        check.assertEqual(calls, [args])
        check.assertEqual(actual["hall_id"], key)
        check.assertNotIn(SERIAL, json.dumps(actual))
        if key in PARTS or key in MODULES:
            check.assertIs(actual["serial_match"], True)
            obj.reply = SERIAL.lstrip("0")
        elif key in STACK:
            check.assertEqual(actual["unit_type"], STACK[key])
            obj.reply = "incubator_shaker_mp" if "shaker" not in key else "incubator_mp"
        else:
            check.assertEqual(actual["status"], STATUS[key])
            obj.reply = "Unknown"
        results.append((key, "matched"))
        calls.clear()
        with check.assertRaises(ProtocolError):
            await read_identity(obj, **kwargs)
        check.assertEqual(calls, [args])
        results.append((key, "rejected"))
        calls.clear()
        with check.assertRaises(ValueError):
            await read_identity(obj, **dict(kwargs, host_confirmed_hall_id="other"))
        check.assertFalse(calls)
        results.append((key, "rejected"))
        obj.reply = TimeoutError()
        with check.assertRaises(TransportTimeout):
            await read_identity(obj, **kwargs)
        check.assertEqual(calls, [args])
        results.append((key, "error"))
    return results


def iter_checks():
    yield from asyncio.run(_exercise())


class InventoryTests(unittest.TestCase):
    def test_every_route_and_its_negative_controls(self):
        self.assertEqual(Counter(status for _, status in iter_checks()),
                         {"matched": 20, "rejected": 40, "error": 20})

    def test_coverage_is_present_in_catalog(self):
        root = Path(__file__).resolve().parents[1]
        catalog = json.loads((root / "fleet/interfaces/catalog.json").read_text())["instruments"]
        for key in MODELS:
            entry = catalog[key]
            self.assertEqual(entry["interface_status"], "device_route_listed")
            source = "control-lab-ly" if key in PARTS else "PyLabRobot"
            self.assertTrue(any(source in route["url"] for route in entry["routes"]), key)


class EdgeCases(unittest.IsolatedAsyncioTestCase):
    async def test_qinstruments_reexport_is_not_the_defining_module(self):
        for key in PARTS:
            with self.subTest(hall_id=key):
                obj, kwargs, calls, _ = fixture(key)
                type(obj).__module__ = "controllably.Make.Mixture.QInstruments.qinstruments_api"
                with self.assertRaisesRegex(ValueError, "wrong SDK class"):
                    await read_identity(obj, **kwargs)
                self.assertFalse(calls)

    async def test_identity_checks_run_before_reads(self):
        for key, replacements in [
                ("qinstruments-bioshake-q1", {"expected_part": "2016-0601"}),
                ("qinstruments-coldplate", {"expected_part": "2016-0111"}),
                ("qinstruments-heatplate", {"expected_serial": "unknown"}),
                ("qinstruments-heatplate", {"expected_serial": "ERROR-4"}),
                ("inheco-cpac-ultraflat", {"expected_index": True}),
                ("inheco-cpac-microplate", {"expected_index": 3}),
                ("inheco-thermoshake", {"expected_serial": "000000"}),
                ("inheco-single-plate-incubator-dwp", {"expected_index": 6}),
                ("inheco-single-plate-incubator-mp", {"expected_index": False}),
                ("inheco-scila", {"expected_serial": SERIAL})]:
            obj, kwargs, calls, _ = fixture(key)
            with self.assertRaises(ValueError):
                await read_identity(obj, **{**kwargs, **replacements})
            self.assertFalse(calls)

    async def test_wrong_model_or_variant(self):
        for key, field, value in [("inheco-odtc-96", "variant", 384),
                                  ("inheco-odtc-384", "variant", 384.0),
                                  ("inheco-cpac-microplate", "model", "inheco_cpac_ultraflat"),
                                  ("inheco-thermoshake", "model", "inheco_thermoshake_ac")]:
            obj, kwargs, calls, _ = fixture(key)
            setattr(obj, field, value)
            with self.assertRaises(ValueError):
                await read_identity(obj, **kwargs)
            with self.assertRaises(ValueError):
                await read_identity(object(), **kwargs)
            self.assertFalse(calls)

    async def test_raw_identifiers_do_not_enter_error_messages(self):
        obj, kwargs, calls, args = fixture("qinstruments-heatplate")
        obj.reply = RuntimeError(SERIAL)
        with self.assertRaises(ProtocolError) as caught:
            await read_identity(obj, **kwargs)
        self.assertNotIn(SERIAL, str(caught.exception))
        self.assertEqual(calls, [args])
