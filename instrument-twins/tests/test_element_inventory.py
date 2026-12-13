import json
import unittest
from unittest.mock import Mock

from core import ProtocolError, TransportTimeout
from drivers.readbacks import element_inventory as target


def pair(key):
    def record(model):
        return json.dumps({"instrument": {"model": model, "serialNumber": "SYN-002",
                                          "name": "private", "status": "INSTRUMENT_STATUS_UNSPECIFIED"}}).encode()
    return (record(target.MODELS[key]), record(next(v for k, v in target.MODELS.items() if k != key)),
            {"expected_serial": "SYN-002"})


class ElementInventory(unittest.TestCase):
    def test_read_only_inventory(self):
        for key in target.MODELS:
            good, bad, kw = pair(key)
            get = Mock(return_value=good)
            flags = dict(hall_id=key, host_confirmed_hall_id=key, **kw)
            result = target.from_inventory(get, **flags)
            get.assert_called_once_with("/v1/instruments/SYN-002")
            self.assertIs(result["hardware_verified"], False)
            self.assertEqual(result["model"], target.MODELS[key])
            self.assertNotIn("private", json.dumps(result))
            self.assertNotIn(kw["expected_serial"], json.dumps(result))
            for failed in (bad, good.replace(b'"name"', b'"serial_number"'),
                           good.replace(b'"name"', b'"Model"'), good.replace(b"SYN-002", b"SYN-003"), b'[]', b'{"instruments":[]}',
                           b'{"instrument":{},"instrument":{}}', b'{"instrument":null}', b"x"*32769,
                           b'{"instrument":{"model":NaN}}', b"\xff", b'{"error":1,'+good[1:]):
                with self.assertRaises(ProtocolError):
                    target.read_identity(failed, **flags)

    def test_identity_before_transport(self):
        get = Mock()
        key = next(iter(target.MODELS))
        for host, serial in [("wrong", "SYN-002"), (key, "unknown"), (key, "../other"),
                             (key, "abc?token"), (key, None), (key, "abc\n")]:
            with self.assertRaises(ValueError):
                target.from_inventory(get, hall_id=key, host_confirmed_hall_id=host, expected_serial=serial)
        get.assert_not_called()

    def test_exceptions_are_redacted(self):
        key = next(iter(target.MODELS))
        for failure, expected in [(TimeoutError, TransportTimeout), (RuntimeError, ProtocolError)]:
            get = Mock(side_effect=failure("private"))
            with self.assertRaises(expected) as cm:
                target.from_inventory(get, hall_id=key, host_confirmed_hall_id=key, expected_serial="SYN-002")
            self.assertNotIn("private", str(cm.exception))
            self.assertEqual(get.call_count, 1)
