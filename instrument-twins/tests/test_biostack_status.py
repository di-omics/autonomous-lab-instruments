"""A synthetic early-bound COM proxy. No COM import, dispatch, setup or homing."""

import unittest
from unittest.mock import Mock

from core import ProtocolError, TransportTimeout
from drivers.readbacks.biostack_status import STACK, ROUTES, read_status


MODELS = tuple(ROUTES)
_GUID = "10000000-1111-2222-3333-000000000001"
_LIBRARY = "39011A82-721D-11D6-89DA-00A0C9BB7AE8"
_GEN = "win32com.gen_py." + _LIBRARY + "x0x1x0"


def fixture(key, fault=False):
    proxy = type("Dispatch", (), {"__module__": _GEN, "CLSID": "{" + _GUID + "}"})()
    proxy.GetSystemStatus = Mock(return_value=0 if fault else 1)
    return proxy, dict(host_confirmed_hall_id=key, expected_interface_id=_GUID)


def status(handle, args):
    return read_status(handle, hall_id=STACK, **args)


class StackerChecks(unittest.TestCase):
    def test_status_is_host_scoped(self):
        for module in (_GEN, _GEN + ".IStack"):
            proxy, args = fixture(STACK)
            type(proxy).__module__ = module
            receipt = status(proxy, args)
            self.assertFalse(receipt["hardware_verified"])
            self.assertEqual(receipt["reported_system_status"], 1)
            self.assertEqual(receipt["identity_source"], "host")
            proxy.GetSystemStatus.assert_called_once_with()

    def test_preflight_rejects_version_and_interface_changes(self):
        for module in (_GEN + "0", _GEN[:-1] + "1", "win32com.client.dynamic", _GEN.replace("x0x1x0", "x0x2x0")):
            proxy, args = fixture(STACK)
            type(proxy).__module__ = module
            with self.assertRaises(ValueError):
                status(proxy, args)
            proxy.GetSystemStatus.assert_not_called()
        for change in (dict(host_confirmed_hall_id="agilent-biospa-8"),
                       dict(expected_interface_id=_GUID[:-1] + "2"), dict(expected_interface_id=_LIBRARY),
                       dict(expected_interface_id=None)):
            proxy, args = fixture(STACK)
            with self.assertRaises(ValueError):
                status(proxy, dict(args, **change))
            proxy.GetSystemStatus.assert_not_called()

    def test_bad_responses_do_not_trigger_recovery_or_retry(self):
        for response in (True, "1", 1.0, None, -1, 0, 2, (1,), OSError(), TimeoutError()):
            proxy, args = fixture(STACK)
            if isinstance(response, Exception):
                proxy.GetSystemStatus.side_effect = response
            else:
                proxy.GetSystemStatus.return_value = response
            with self.assertRaises(TransportTimeout if isinstance(response, TimeoutError) else ProtocolError):
                status(proxy, args)
            proxy.GetSystemStatus.assert_called_once_with()

    def test_changed_binding_discards_success(self):
        proxy, args = fixture(STACK)

        def swap():
            type(proxy).CLSID = _GUID[:-1] + "2"
            return 1

        proxy.GetSystemStatus.side_effect = swap
        with self.assertRaises(ProtocolError):
            status(proxy, args)
        proxy.GetSystemStatus.assert_called_once_with()
