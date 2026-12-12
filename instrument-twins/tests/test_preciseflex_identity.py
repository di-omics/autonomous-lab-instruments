"""Offline PreciseFlex version checks. No sockets are opened."""

import asyncio
import json
import unittest
from unittest.mock import AsyncMock, Mock

from core import ProtocolError, TransportTimeout
from drivers.readbacks.preciseflex_identity import MODELS, Session, read_version


D4 = (b"0 TCP Command Server 3.0D4 10-25-2024, Load-Save Module 3.0B2 12-04-2020, "
      b"PARobot Module 3.0D4 10-25-2024, IntelliGuide 1.0 05-22-2024\r\n")
D5 = b"0 TCP Command Server 3.0D5 12-09-2025, PARobot Module 3.0D5 12-09-2025\r\n"
UNIT = "test-controller-212"


def fixture(key, reply=D5, **kwargs):
    reader = asyncio.StreamReader()
    writer = Mock(spec_set=["write", "drain", "is_closing"])
    writer.is_closing.return_value = False

    async def respond():
        if isinstance(reply, Exception):
            raise reply
        reader.feed_data(reply)
        reader.feed_eof()

    writer.drain = AsyncMock(side_effect=respond)
    options = dict(model=MODELS[key], unit_id=UNIT, idle=True, normal_tcp=True)
    options.update(kwargs)
    session = Session(reader, writer, **options)
    args = dict(hall_id=key, host_confirmed_hall_id=key, expected_unit_id=UNIT)
    return session, writer, args


class PreciseFlexIdentityTests(unittest.IsolatedAsyncioTestCase):
    async def test_each_host_model_reads_only_one_tcs_version(self):
        self.assertEqual(len(MODELS), 5)
        self.assertEqual(len(set(MODELS.values())), 5)
        for key in MODELS:
            with self.subTest(hall_id=key):
                for frame, expected in ((D4, "3.0D4"), (D5, "3.0D5")):
                    session, writer, args = fixture(key, frame)
                    result = await read_version(session, **args)
                    self.assertEqual(result["hall_id"], key)
                    self.assertEqual(result["tcs_version"], expected)
                    self.assertEqual(result["identity_source"], "host")
                    self.assertIs(result["hardware_verified"], False)
                    self.assertNotIn(UNIT, json.dumps(result))
                    with self.assertRaises(ProtocolError):
                        await read_version(session, **args)
                    writer.write.assert_called_once_with(b"version\n")
                    writer.drain.assert_awaited_once_with()

    async def test_every_mismatched_unit_and_sibling_fails_before_exchange(self):
        for key in MODELS:
            with self.subTest(hall_id=key):
                session, writer, args = fixture(key)
                for bad in ("unknown", "sibling-controller", None):
                    with self.assertRaises(ValueError):
                        await read_version(session, **dict(args, expected_unit_id=bad))
                for other in MODELS:
                    if other != key:
                        with self.assertRaises(ValueError):
                            await read_version(session, **dict(args, host_confirmed_hall_id=other))
                        with self.assertRaises(ValueError):
                            await read_version(session, **dict(args, hall_id=other, host_confirmed_hall_id=other))
                writer.write.assert_not_called()

    async def test_every_model_rejects_bad_status_and_incomplete_frames(self):
        for key in MODELS:
            with self.subTest(hall_id=key):
                for reply in (b"-1 rejected\r\n", D5[2:], D5[:-2], D5[:-2] + b"\n",
                              D5.replace(b"TCP", b"Serial"), D5.replace(b"3.0D5", b"3.0D9"),
                              D5.replace(b"12-09-2025", b"00-99-2000"), D5[:-2] + b", ERROR!\r\n",
                              D5[:-2] + b", " + D5.split(b", ")[1], b"0 " + b"X" * 1024 + b"\r\n"):
                    session, writer, args = fixture(key, reply)
                    with self.assertRaises(ProtocolError):
                        await read_version(session, **args)
                    writer.write.assert_called_once_with(b"version\n")

    async def test_closed_or_timed_out_handle_is_spent(self):
        for key in MODELS:
            with self.subTest(hall_id=key):
                session, writer, args = fixture(key, TimeoutError())
                with self.assertRaises(TransportTimeout):
                    await read_version(session, **args)
                with self.assertRaises(ProtocolError):
                    await read_version(session, **args)
                writer.write.assert_called_once_with(b"version\n")
                session, writer, args = fixture(key)
                writer.is_closing.return_value = True
                with self.assertRaises(ProtocolError):
                    await read_version(session, **args)
                writer.write.assert_not_called()

    async def test_unsupported_preconditions(self):
        key = "brooks-automation-preciseflex-dd-pfdd"
        self.assertEqual(MODELS[key], "PreciseFlex DD6")
        self.assertNotIn("brooks-automation-preciseflex-linear-rail", MODELS)
        for fields in (dict(model="PreciseFlex DD"), dict(model="linear rail"), dict(idle=False),
                       dict(normal_tcp=False), dict(unit_id="N/A"), dict(timeout=float("nan"))):
            with self.assertRaises(ValueError):
                fixture(key, **fields)
