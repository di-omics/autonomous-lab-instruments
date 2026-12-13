import asyncio
import unittest
from unittest.mock import AsyncMock, Mock

from core import ProtocolError, TransportTimeout
from drivers.readbacks.hig_link import HALL_ID, read_link


def fixture(key, fault):
    handle = Mock(spec_set=["get_is_connected"])
    handle.get_is_connected = AsyncMock(return_value=1 if fault else True)
    return handle, {"host_confirmed_hall_id": key}


class ConnectorStatus(unittest.IsolatedAsyncioTestCase):
    async def test_one_read_boolean_preserved(self):
        for state in (False, True):
            h, kw = fixture(HALL_ID, False)
            h.get_is_connected.return_value = state
            result = await read_link(h, **kw)
            h.get_is_connected.assert_awaited_once_with()
            self.assertIs(result["connected"], state)
            self.assertFalse(result["hardware_verified"])
            self.assertEqual(result["identity_source"], "host")

    async def test_other_model_no_call(self):
        h, kw = fixture("hig3", False)
        with self.assertRaises(ValueError):
            await read_link(h, **kw)
        h.get_is_connected.assert_not_called()

    async def test_bad_response_and_exceptions(self):
        for value in (0, 1, None, "False", {}, TimeoutError(), asyncio.TimeoutError(), RuntimeError()):
            h, kw = fixture(HALL_ID, False)
            if isinstance(value, Exception):
                h.get_is_connected.side_effect = value
            else:
                h.get_is_connected.return_value = value
            with self.assertRaises(TransportTimeout if isinstance(value, (TimeoutError, asyncio.TimeoutError)) else ProtocolError):
                await read_link(h, **kw)
            self.assertEqual(h.get_is_connected.call_count, 1)
