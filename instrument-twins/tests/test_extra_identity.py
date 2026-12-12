"""No lab software. The source gate is simulated only for the SDK doubles."""
import asyncio
from collections import Counter
import json
import unittest
from unittest.mock import patch

from core import ProtocolError, TransportTimeout
from drivers.readbacks import extra_identity
from drivers.readbacks.extra_identity import read_identity


async def _run():
    check = unittest.TestCase()
    seen = []
    for key, q in extra_identity.MODELS.items():
        serial = q.method == "request_serial_numbers"
        calls = []

        async def stub(handle):
            calls.append(1)
            if isinstance(handle.reply, Exception):
                raise handle.reply
            return handle.reply

        module, _, name = q.cls.rpartition(".")
        handle = type(name, (), {"__module__": module, q.method: stub})()
        args = dict(hall_id=key, host_confirmed_hall_id=key)
        if serial:
            args["expected_serial"] = "AB-12345"
        with check.assertRaises(ValueError):
            await read_identity(handle, **dict(args, host_confirmed_hall_id="wrong"))
        with check.assertRaises(ValueError):
            await read_identity(handle, **args)
        check.assertEqual(calls, [])
        seen.append((key, "rejected"))

        with patch.object(extra_identity, "_source_digest", return_value=q.source_sha256):
            handle.reply = {"chassis": "AB-12345", "left": "L-12345"} if serial else "v1.23"
            result = await read_identity(handle, **args)
            check.assertEqual(result["hall_id"], key)
            check.assertFalse(result["hardware_verified"])
            check.assertNotIn("12345", json.dumps({k: v for k, v in result.items() if k != "host_read_utc"}))
            if serial:
                check.assertIs(result["cached_chassis_match"], True)
            else:
                check.assertEqual(result["firmware"], "v1.23")
            seen.append((key, "matched"))
            handle.reply = {"chassis": "B-3"} if serial else "1.23\ncontrol"
            with check.assertRaises(ProtocolError):
                await read_identity(handle, **args)
            seen.append((key, "rejected"))
            handle.reply = TimeoutError()
            with check.assertRaises(TransportTimeout):
                await read_identity(handle, **args)
            seen.append((key, "error"))
            check.assertEqual(len(calls), 3)
    return seen


def iter_checks():
    yield from asyncio.run(_run())


class ReviewedSnapshotChecks(unittest.TestCase):
    def test_synthetic_sdk_contracts(self):
        self.assertEqual(Counter(event for key, event in iter_checks()),
                         {"matched": 3, "rejected": 6, "error": 3})
