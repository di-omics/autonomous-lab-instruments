"""Fictional SimpliAmp controller metadata. No live sessions, initialization or discovery."""
import asyncio
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock

from core import ProtocolError, TransportTimeout
from drivers.readbacks import simpliamp_metadata as m

MODELS = m.ROUTES
PEER = ("sim.invalid", 12345)


def _fake(qual):
    module, _, name = qual.rpartition(".")
    return type(name, (), {"__module__": "pylabrobot." + module})()


def fixture(key, fault=False):
    h = _fake(m.BACKEND)
    h.bid = "31"  # Illustrative fixture code, never prescribed for a site.
    h.io = _fake("io.socket.Socket")
    h.io._reader = asyncio.StreamReader() if _event_loop() else SimpleNamespace(
        _waiter=None, _buffer=bytearray(), at_eof=lambda: False, exception=lambda: None)
    h.io._writer = SimpleNamespace(get_extra_info=Mock(return_value=PEER), is_closing=lambda: False)
    h.send_command = AsyncMock(return_value="OK TBC:BID? 12\n" if fault else "OK TBC:BID? 31\n")
    return h, dict(host_confirmed_hall_id=key, expected_block="31", exclusive_session=True,
                   profile_confirmed=True)


def _event_loop():
    try:
        return asyncio.get_running_loop()
    except RuntimeError:
        return None


def read(device, **kw):
    return m.compare_block(device, hall_id=m.MODEL, **kw)


class Controller(unittest.IsolatedAsyncioTestCase):
    async def test_bound_callback(self):
        for code in ("12", "31"):
            h, kw = fixture(m.MODEL)
            h.bid = kw["expected_block"] = code
            h.send_command.return_value = "OK TBC:BID? " + code + "\r\n"
            receipt = await read(h, **kw)
            self.assertTrue(receipt["block_reference_match"])
            self.assertIs(receipt["unit_verified"], False)
            self.assertIs(receipt["hardware_verified"], False)
            self.assertNotIn(PEER[0], str(receipt))
            h.send_command.assert_awaited_once_with({"cmd": "TBC:BID?"}, response_timeout=1, read_once=True)

    async def test_wrong_profile_held_before_query(self):
        h, kw = fixture(m.MODEL)
        for change in (dict(host_confirmed_hall_id="thermo-fisher-scientific-proflex-pcr-system"),
                       dict(expected_block="12"), dict(expected_block=31), dict(expected_block="13"),
                       dict(profile_confirmed=1), dict(exclusive_session=False)):
            with self.assertRaises(ValueError):
                await read(h, **dict(kw, **change))
        h.io._reader.feed_data(b"prior")
        with self.assertRaises(ValueError):
            await read(h, **kw)
        h.send_command.assert_not_called()

    async def test_one_reply_only(self):
        for value in ("OK TBC:BID? 31", "OK OTHER 31\n", "ERRor TBC:BID? 31\n",
                      "OK TBC:BID? 12\n", "OK TBC:BID? 31\nOK TBC:BID? 31\n",
                      "OK TBC:BID? 31 extra\n", "", b"OK TBC:BID? 31\n"):
            h, kw = fixture(m.MODEL)
            h.send_command.return_value = value
            with self.assertRaises(ProtocolError):
                await read(h, **kw)
            h.send_command.assert_awaited_once()
        for kind, expected in ((TimeoutError, TransportTimeout), (RuntimeError, ProtocolError)):
            h, kw = fixture(m.MODEL)
            h.send_command.side_effect = kind("private")
            with self.assertRaises(expected) as caught:
                await read(h, **kw)
            self.assertNotIn("private", str(caught.exception))
            h.send_command.assert_awaited_once()

    async def test_no_reconnect_or_redirection(self):
        for change in ("close", "reply", "peer", "connection", "block"):
            h, kw = fixture(m.MODEL)

            async def switch(*args, **kwargs):
                if change == "peer":
                    h.io._writer.get_extra_info.return_value = ("other.invalid", 54321)
                elif change == "connection":
                    h.io = fixture(m.MODEL)[0].io
                elif change == "close":
                    h.io._reader.feed_eof()
                elif change == "reply":
                    h.io._reader.feed_data(b"extra")
                else:
                    h.bid = "12"
                return "OK TBC:BID? 31\n"

            h.send_command.side_effect = switch
            with self.assertRaises(ProtocolError):
                await read(h, **kw)
            h.send_command.assert_awaited_once()
