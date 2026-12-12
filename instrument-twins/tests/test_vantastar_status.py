"""Synthetic SDK contract checks, with an optional pinned, transport-free simulator test."""

import asyncio
from datetime import datetime, timezone
import hashlib
import inspect
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import ProtocolError, TransportTimeout
from drivers.readbacks.vantastar_status import HALL_ID, read_status


ARGS = dict(hall_id=HALL_ID, host_confirmed_hall_id=HALL_ID)
MODULE = "pylabrobot.bmg_labtech.vantastar.driver."
FLAGS = dict(busy=True, plate_detected=False, drawer_open=False, motors_enabled=True,
             reader_cover_open=False, device_stopped=True)


def fixture(simulation=False):
    module, name = ("simulator", "VANTAstarSimulationDriver") if simulation else ("master", "VANTAstarDriver")
    handle = type(name, (), {"__module__": MODULE + module})()
    status = type("VANTAstarStatus", (), {"__module__": MODULE + "master"})()
    vars(status).update(FLAGS, busy_command="not returned", temperatures=(1, 2, 3))
    handle.io = None
    handle.request_status = AsyncMock(return_value=status)
    return handle


class VantastarTests(unittest.IsolatedAsyncioTestCase):
    async def test_read_exactly_once_and_preserve_flags_without_claiming_readiness(self):
        for mode in (False, True):
            handle = fixture(mode)
            result = await read_status(handle, **ARGS, simulation=mode)
            handle.request_status.assert_awaited_once_with(retries=1)
            self.assertEqual(datetime.fromisoformat(result.pop("host_read_utc")).tzinfo, timezone.utc)
            self.assertEqual(result, dict(hall_id=HALL_ID, readback="request_status", flags=FLAGS,
                                          hardware_verified=False, simulation=mode,
                                          identity_source="simulator" if mode else "host"))

    async def test_reject_misbound_handles_before_read(self):
        for changes in ({"hall_id": "another"}, {"host_confirmed_hall_id": None},
                        {"simulation": True}, {"simulation": 0}):
            handle = fixture()
            with self.assertRaises(ValueError):
                await read_status(handle, **dict(ARGS, **changes))
            handle.request_status.assert_not_awaited()
        sim = fixture(True)
        with self.assertRaises(ValueError):
            await read_status(sim, **ARGS)
        sim.io = object()
        with self.assertRaises(ValueError):
            await read_status(sim, **ARGS, simulation=True)
        sim.request_status.assert_not_awaited()
        other = SimpleNamespace(request_status=AsyncMock())
        with self.assertRaises(ValueError):
            await read_status(other, **ARGS)
        other.request_status.assert_not_awaited()

    async def test_bad_payloads_do_not_become_false_flags(self):
        for key in FLAGS:
            for bad in (1, 0, None, "false"):
                handle = fixture()
                setattr(handle.request_status.return_value, key, bad)
                with self.assertRaises(ProtocolError):
                    await read_status(handle, **ARGS)
        handle = fixture()
        del handle.request_status.return_value.busy
        with self.assertRaises(ProtocolError):
            await read_status(handle, **ARGS)
        handle.request_status.return_value = SimpleNamespace(**FLAGS)
        with self.assertRaises(ProtocolError):
            await read_status(handle, **ARGS)

    async def test_failure_without_retry_and_cancellation(self):
        for cause, expected in ((TimeoutError, TransportTimeout), (asyncio.TimeoutError, TransportTimeout),
                                (ValueError, ProtocolError), (asyncio.CancelledError, asyncio.CancelledError)):
            handle = fixture()
            handle.request_status.side_effect = cause()
            with self.assertRaises(expected):
                await read_status(handle, **ARGS)
            handle.request_status.assert_awaited_once_with(retries=1)


def pinned_simulator(source):
    """Run only on explicit request against the exact, clean checkout in the notes."""
    source = Path(source).resolve()

    def git(*args):
        return subprocess.check_output(["git", "-C", str(source), *args], text=True).strip()

    if (git("rev-parse", "HEAD") != "757081535b9897dc0de94cd946c90e6ee9ab6d18"
            or git("status", "--porcelain", "--", "pylabrobot")):
        raise ValueError("provide a clean pinned PyLabRobot checkout")
    sys.path.insert(0, str(source))
    from pylabrobot.bmg_labtech.vantastar.device import RECORDING_VANTASTAR
    from pylabrobot.bmg_labtech.vantastar.driver.master import VANTAstarDriver
    from pylabrobot.bmg_labtech.vantastar.driver.simulator import VANTAstarSimulationDriver

    for cls in (VANTAstarDriver, VANTAstarSimulationDriver):
        Path(inspect.getfile(cls)).resolve().relative_to(source)
        inspect.signature(cls.request_status).bind(None, retries=1)
    config = Path(RECORDING_VANTASTAR).resolve()
    config.relative_to(source)
    if hashlib.sha256(config.read_bytes()).hexdigest() != "d5392fbaf3e3ea1b5c0aaadbe534f3832bdc97b1b0ef85647436b356eae078ec":
        raise ValueError("unexpected simulator configuration")
    handle = VANTAstarSimulationDriver(str(config))
    if handle.io is not None or handle.initialized:
        raise ValueError("expected an uninitialized simulator with no transport")
    record = asyncio.run(read_status(handle, **ARGS, simulation=True))
    if (record["flags"] != dict.fromkeys(FLAGS, False) or record["hardware_verified"]
            or not record["simulation"] or handle.io is not None or handle.initialized):
        raise AssertionError("unexpected pinned simulator result")
    print("Verified both signatures and six synthetic flags on the pinned transport-free simulator.")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--pylabrobot":
        pinned_simulator(sys.argv[2])
    else:
        unittest.main()
