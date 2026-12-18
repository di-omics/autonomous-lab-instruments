"""Synthetic late replies and version pairs. No Windows library or hardware."""
import unittest
from unittest.mock import Mock

from core import ProtocolError, TransportTimeout
from drivers.readbacks.centrifuge_version import KEY, read_versions

MODELS = (KEY,)
INTERFACE = "52d31000-f000-4000-a000-000000000021"
CLASS = "52d31000-f000-4000-a000-000000000022"
ORIGINAL = ("8.0.0", "72.1")
OTHER = ("8.0.0", "72.2")


def fixture(key, fault=False, observed=ORIGINAL, pinned=ORIGINAL):
    cls = type("Fixture", (), {"__module__": "win32com.gen_py.test",
                              "CLSID": INTERFACE, "coclass_clsid": CLASS})
    handle = cls()
    handle._oleobj_ = object()
    handle.GetActiveXVersion = Mock(return_value=observed[0])
    handle.GetHardwareVersion = Mock(return_value="" if fault else observed[1])
    params = dict(host_confirmed_hall_id=key, interface_id=INTERFACE, class_id=CLASS,
                  expected_activex=pinned[0], expected_hardware=pinned[1], initialized_profile=True)
    return handle, params


class AgilentVersion(unittest.TestCase):
    def test_distinct_components(self):
        for version in (ORIGINAL, OTHER):
            h, args = fixture(KEY, observed=version, pinned=version)
            value = read_versions(h, hall_id=KEY, **args)
            self.assertEqual(value, dict(hall_id=KEY, software_version=version[0], hardware_version=version[1],
                                         hardware_verified=False, identity_source="host"))
            h.GetActiveXVersion.assert_called_once_with()
            h.GetHardwareVersion.assert_called_once_with()

    def test_bad_session_never_probed(self):
        for patch in (dict(host_confirmed_hall_id="agilent-vspin"), dict(initialized_profile=1),
                      dict(interface_id=CLASS), dict(class_id=INTERFACE), dict(class_id="bad"),
                      dict(expected_activex="0.0"), dict(expected_hardware="unknown"), dict(expected_hardware=True)):
            handle, args = fixture(KEY)
            with self.assertRaises(ValueError):
                read_versions(handle, hall_id=KEY, **dict(args, **patch))
            handle.GetActiveXVersion.assert_not_called()
            handle.GetHardwareVersion.assert_not_called()

    def test_abort_on_client_drift_or_rebinding(self):
        for bad in (None, True, "8.0", "8.0.0 ", "8.0.1", "0.0", "error 8.0.0", "8.0.0\x00"):
            h, args = fixture(KEY)
            h.GetActiveXVersion.return_value = bad
            with self.assertRaises(ProtocolError):
                read_versions(h, hall_id=KEY, **args)
            h.GetHardwareVersion.assert_not_called()
        h, args = fixture(KEY)

        def changed():
            h._oleobj_ = object()
            return ORIGINAL[0]

        h.GetActiveXVersion.side_effect = changed
        with self.assertRaises(ProtocolError):
            read_versions(h, hall_id=KEY, **args)
        h.GetHardwareVersion.assert_not_called()

    def test_replaced_interface_late_reply_and_unsupported_method(self):
        h, args = fixture(KEY)

        def changed():
            type(h).CLSID = CLASS
            return ORIGINAL[1]

        h.GetHardwareVersion.side_effect = changed
        with self.assertRaises(ProtocolError):
            read_versions(h, hall_id=KEY, **args)
        for error, code in ((TimeoutError, TransportTimeout), (RuntimeError, ProtocolError),
                            (AttributeError, ProtocolError)):
            h, args = fixture(KEY)
            h.GetHardwareVersion.side_effect = error("hidden-host-detail")
            h.GetHardwareXVersion = Mock()
            with self.assertRaises(code) as cm:
                read_versions(h, hall_id=KEY, **args)
            self.assertNotIn("hidden-host-detail", str(cm.exception))
            h.GetHardwareVersion.assert_called_once_with()
            h.GetHardwareXVersion.assert_not_called()
