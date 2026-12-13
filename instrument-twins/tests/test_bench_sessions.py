"""Offline checks of the four opened-session reads. No client library is imported."""

import json
from types import SimpleNamespace
import unittest

from core import ProtocolError, TransportTimeout
from drivers.readbacks.bench_sessions import CYCLER, MODELS, QPCR, WASHER, WORKSTATION, read_session


SERIAL = "TEST-0001"


class Status:
    def __init__(self, name):
        self.name = name

    def __str__(self):
        return self.name


GOOD = {WASHER: SERIAL + "  ", CYCLER: ["24.9", "25.0", "25.1", "25.0", "24.8", "25.2"],
        QPCR: SimpleNamespace(state="Idle", name="private-run"), WORKSTATION: Status("EditMode")}
BAD = {WASHER: "TEST-0002", CYCLER: ["25.0", "nan"], QPCR: SimpleNamespace(state=None), WORKSTATION: None}


def session(key, reply, *, level="Observer", current="Observer", connected=True, module=None):
    query = MODELS[key]
    path, _, name = query.cls.rpartition(".")
    calls = []

    def answer(self, **kwargs):
        calls.append(kwargs)
        if isinstance(reply, Exception):
            raise reply
        return reply

    async def answer_later(self, **kwargs):
        return answer(self, **kwargs)

    method = answer_later if key in (WASHER, CYCLER) else answer
    cls = type(name, (), {"__module__": module or path or "Tecan.VisionX.API.V2", query.method: method})
    handle = cls()
    handle.calls = calls
    if key == QPCR:
        handle.max_access_level = SimpleNamespace(value=level)
        handle._current_access_level = SimpleNamespace(value=current)
        handle.connected = connected
    return handle


def arguments(key):
    args = {"host_confirmed_hall_id": key}
    if key == WASHER:
        args["expected_serial"] = SERIAL
    if key == CYCLER:
        args["block"] = 0
    return args


def fixture(key, fault=False):
    return session(key, (BAD if fault else GOOD)[key]), arguments(key)


class SessionReads(unittest.IsolatedAsyncioTestCase):
    async def test_each_model_makes_exactly_one_read(self):
        expected = {WASHER: ("serial_match", True), CYCLER: ("block_temperature_c", [24.9, 25.0, 25.1, 25.0, 24.8, 25.2]),
                    QPCR: ("run_state", "Idle"), WORKSTATION: ("workstation_status", "EditMode")}
        self.assertEqual(set(expected), set(MODELS))
        for key, (field, value) in expected.items():
            with self.subTest(key=key):
                handle, args = fixture(key)
                report = await read_session(handle, hall_id=key, **args)
                self.assertEqual(report[field], value)
                self.assertIs(report["hardware_verified"], False)
                self.assertEqual(handle.calls, [{"block_id": 0}] if key == CYCLER else [{}])
                for private in (SERIAL, "private-run"):
                    self.assertNotIn(private, json.dumps(report))
                handle, args = fixture(key, fault=True)
                with self.assertRaises(ProtocolError):
                    await read_session(handle, hall_id=key, **args)

    async def test_wrong_host_input_never_reaches_the_client(self):
        for key in MODELS:
            with self.subTest(key=key):
                handle, args = fixture(key)
                other = next(k for k in MODELS if k != key)
                cases = [dict(args, host_confirmed_hall_id=other), dict(args, expected_serial="unknown"),
                         dict(args, block=7)]
                for bad in cases:
                    with self.assertRaises(ValueError):
                        await read_session(handle, hall_id=key, **bad)
                with self.assertRaises(ValueError):
                    await read_session(object(), hall_id=key, **args)
                with self.assertRaises(ValueError):
                    await read_session(session(key, GOOD[key], module="somewhere.else"), hall_id=key, **args)
                self.assertEqual(handle.calls, [])

    async def test_qpcr_session_must_already_be_open_at_observer(self):
        for options in (dict(level="Controller"), dict(level="Full"), dict(level=None), dict(current="Controller"),
                        dict(current=None), dict(connected=False), dict(connected=None)):
            handle = session(QPCR, GOOD[QPCR], **options)
            with self.assertRaises(ValueError):
                await read_session(handle, hall_id=QPCR, **arguments(QPCR))
            self.assertEqual(handle.calls, [])

    async def test_client_errors_are_typed_and_never_retried(self):
        for key in MODELS:
            for error, kind in ((TimeoutError(), TransportTimeout), (OSError("gone"), ProtocolError)):
                handle = session(key, error)
                with self.subTest(key=key, kind=kind), self.assertRaises(kind):
                    await read_session(handle, hall_id=key, **arguments(key))
                self.assertEqual(len(handle.calls), 1)

    async def test_out_of_range_or_untyped_values(self):
        for key, replies in {CYCLER: ([], ["25"] * 7, [True], ["131"], "25.0", [None]),
                             QPCR: (SimpleNamespace(state="Unknown"), SimpleNamespace(state="run 7"), None),
                             WORKSTATION: (12, "", Status("not a status")), WASHER: (None, 1, "")}.items():
            for reply in replies:
                with self.subTest(key=key, reply=str(reply)), self.assertRaises(ProtocolError):
                    await read_session(session(key, reply), hall_id=key, **arguments(key))
