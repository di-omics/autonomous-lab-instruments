"""In-memory DataPaq server replies. No network or scanner required."""

import asyncio
import json
import unittest
from unittest.mock import AsyncMock, Mock

from core import ProtocolError, TransportTimeout
from drivers.readbacks.ziath_identity import MODELS, Session, read_identity


CUBE = "ziath-datapaq-cube"
EXPRESS = "ziath-datapaq-express-dp5-express"
MIRAGE = "ziath-datapaq-mirage-dp5-mirage"
VARIANTS = (
    (CUBE, "DataPaq Cube v1", b"CUBE"),
    (CUBE, "DataPaq Cube v2", b"CUBE_V2"),
    (EXPRESS, "DataPaq Express", b"CAMERA"),
    (MIRAGE, "DataPaq Mirage", b"MIRAGE"),
)
UNIT = "test-scanner-225"
QUERY = b"GET_CONNECTED_SCANNERS\r\n"


def good_reply(token):
    return b"|" + token + b"|\r\nOK\r\n"


def simulate(key, model, reply, **kwargs):
    reader = asyncio.StreamReader()
    writer = Mock(spec_set=["write", "drain", "is_closing"])
    writer.is_closing.return_value = False

    async def respond():
        if isinstance(reply, Exception):
            raise reply
        reader.feed_data(reply)
        reader.feed_eof()

    writer.drain = AsyncMock(side_effect=respond)
    options = dict(unit_id=UNIT, idle=True, datapaq_version="3.18")
    options.update(kwargs)
    handle = Session(reader, writer, model=model, **options)
    args = dict(hall_id=key, host_confirmed_hall_id=key, expected_unit_id=UNIT)
    return handle, writer, args


def fixture(key, fault=False):
    _, model, token = next(variant for variant in VARIANTS if variant[0] == key)
    handle, _, args = simulate(key, model, good_reply(b"NONE" if fault else token))
    return handle, args


class ZiathIdentityTests(unittest.IsolatedAsyncioTestCase):
    async def test_exact_singleton_for_each_variant(self):
        self.assertEqual(set(MODELS), {CUBE, EXPRESS, MIRAGE})
        for key, model, token in VARIANTS:
            with self.subTest(hall_id=key, model=model):
                handle, writer, args = simulate(key, model, good_reply(token))
                result = await read_identity(handle, **args)
                self.assertEqual(result["hall_id"], key)
                self.assertEqual(result["scanner_type"], token.decode("ascii"))
                self.assertEqual(result["identity_source"], "host")
                self.assertIs(result["hardware_verified"], False)
                self.assertNotIn(UNIT, json.dumps(result))
                with self.assertRaises(ProtocolError):
                    await read_identity(handle, **args)
                writer.write.assert_called_once_with(QUERY)
                writer.drain.assert_awaited_once_with()

    async def test_mismatched_host_fails_before_exchange(self):
        for key, model, token in VARIANTS:
            with self.subTest(hall_id=key, model=model):
                handle, writer, args = simulate(key, model, good_reply(token))
                for other in set(MODELS) - {key}:
                    with self.assertRaises(ValueError):
                        await read_identity(handle, **dict(args, host_confirmed_hall_id=other))
                    with self.assertRaises(ValueError):
                        await read_identity(handle, hall_id=other, host_confirmed_hall_id=other,
                                            expected_unit_id=UNIT)
                for unit in (None, "sibling-unit", "unknown"):
                    with self.assertRaises(ValueError):
                        await read_identity(handle, **dict(args, expected_unit_id=unit))
                writer.write.assert_not_called()

    async def test_wrong_or_ambiguous_type_and_invalid_frames(self):
        for key, model, token in VARIANTS:
            valid = good_reply(token)
            invalid = [good_reply(other) for _, _, other in VARIANTS if other != token]
            invalid.extend([
                good_reply(b"NONE"), good_reply(b""), good_reply(token.lower()),
                good_reply(token + b"|" + token), good_reply(b"DEEP_FOCUS|" + token),
                good_reply(token + b"|NONE"), good_reply(token + b"\x00"), good_reply(b"\xff"),
                b"ERR33\r\nNo scanner list\r\n", b"", b"OK\r\n",
                valid[1:], valid[:-4], valid[:-4] + b"ERR33\r\n", valid[:-2],
                valid.replace(b"\r\n", b"\n"), valid[:-4] + b"extra\r\nOK\r\n",
            ])
            for reply in invalid:
                with self.subTest(hall_id=key, model=model, reply=reply):
                    handle, writer, args = simulate(key, model, reply)
                    with self.assertRaises(ProtocolError):
                        await read_identity(handle, **args)
                    with self.assertRaises(ProtocolError):
                        await read_identity(handle, **args)
                    writer.write.assert_called_once_with(QUERY)

    async def test_transport_failures_and_closed_stream(self):
        for key, model, token in VARIANTS:
            with self.subTest(hall_id=key, model=model):
                handle, writer, args = simulate(key, model, TimeoutError())
                with self.assertRaises(TransportTimeout):
                    await read_identity(handle, **args)
                with self.assertRaises(ProtocolError):
                    await read_identity(handle, **args)
                writer.write.assert_called_once_with(QUERY)
                handle, writer, args = simulate(key, model, good_reply(token))
                writer.is_closing.return_value = True
                with self.assertRaises(ProtocolError):
                    await read_identity(handle, **args)
                writer.write.assert_not_called()

    async def test_unconfirmed_variants_and_preconditions(self):
        for model in ("DataPaq Cube", "DataPaq Express 2", "DP5 Express", "CAMERA", "Unknown"):
            with self.assertRaises(ValueError):
                simulate(EXPRESS, model, b"")
        for kwargs in (dict(idle=False), dict(datapaq_version="3.14"), dict(unit_id="0000"),
                       dict(unit_id="N/A"), dict(timeout=float("nan")), dict(timeout=True)):
            with self.assertRaises(ValueError):
                simulate(MIRAGE, "DataPaq Mirage", b"", **kwargs)
