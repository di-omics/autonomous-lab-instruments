"""Synthetic cache and reply checks with no connected equipment."""

import unittest
from unittest.mock import Mock, PropertyMock

from core import ProtocolError
from drivers.readbacks.rail_identity import MODELS, read_identity


KEY = "ufactory-xarm-linear-track-linear-motor"


def fixture(key, fault):
    if key != KEY:
        raise ValueError("unknown fixture")
    handle = Mock(spec_set=["connected", "linear_motor_status", "get_linear_motor_status",
                            "get_linear_motor_sn", "checkset_modbus_baud"])
    handle.connected = True
    handle.linear_motor_status = {"status": 0 if fault else 1, "extra": "private"}
    return handle, {"host_confirmed_hall_id": key, "prior_status_reply": (0, 1)}


class RailIdentityChecks(unittest.TestCase):
    def test_receipt_and_no_methods(self):
        self.assertEqual(tuple(MODELS), (KEY,))
        for word in (0, 1, 2, 65535):
            handle, args = fixture(KEY, False)
            args["prior_status_reply"] = (0, word)
            handle.linear_motor_status["status"] = word
            receipt = read_identity(handle, hall_id=KEY, **args)
            self.assertEqual(receipt, {"hall_id": KEY, "readback": "linear_motor_status",
                                       "identity_source": "host", "source": "sdk_cache",
                                       "cached_status": word, "freshness_verified": False,
                                       "hardware_verified": False})
            self.assertEqual(handle.mock_calls, [])

    def test_host_and_prior_receipt_fail_before_cache(self):
        for key, host in ((KEY, "ufactory-xarm-7"), ("unknown", "unknown"), (KEY, None)):
            with self.assertRaises(ValueError):
                read_identity(None, hall_id=key, host_confirmed_hall_id=host, prior_status_reply=(0, 1))
        for reply in (None, [], (0,), (False, 1), (-1, 1), (0, True), (0, -1),
                      (0, 65536), (0, 1.0), (0, 1, 2), [0, 1]):
            with self.assertRaises(ValueError):
                read_identity(None, hall_id=KEY, host_confirmed_hall_id=KEY, prior_status_reply=reply)

    def test_disconnected_and_bad_cache(self):
        for connected in (False, None, 1, "true"):
            handle, args = fixture(KEY, False)
            handle.connected = connected
            cache = PropertyMock(side_effect=RuntimeError("must not be accessed"))
            type(handle).linear_motor_status = cache
            with self.assertRaises(ProtocolError):
                read_identity(handle, hall_id=KEY, **args)
            cache.assert_not_called()
        for cached in (None, [], {}, {"status": True}, {"status": -1}, {"status": 65536},
                       {"status": 1.0}, {"status": "1"}, {"status": 0}):
            handle, args = fixture(KEY, False)
            handle.linear_motor_status = cached
            with self.assertRaises(ProtocolError):
                read_identity(handle, hall_id=KEY, **args)
            self.assertEqual(handle.mock_calls, [])

    def test_failed_property_no_retry_or_private_exception(self):
        handle, args = fixture(KEY, False)
        cache = PropertyMock(side_effect=RuntimeError("private"))
        type(handle).linear_motor_status = cache
        with self.assertRaises(ProtocolError) as raised:
            read_identity(handle, hall_id=KEY, **args)
        self.assertNotIn("private", str(raised.exception))
        cache.assert_called_once_with()
        self.assertEqual(handle.mock_calls, [])
