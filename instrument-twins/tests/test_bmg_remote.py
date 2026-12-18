"""Synthetic BMG Remote Control handles. No Windows, COM or equipment dependencies."""

from dataclasses import replace
import unittest
from unittest.mock import Mock

from core import ProtocolError, TransportTimeout
from drivers.readbacks.bmg_remote import ROUTES, Selection, compare_remote


MODELS = tuple(ROUTES)
_KEY = "bmg-labtech-pherastar-fsx"


def fixture(key, fault=False):
    cls = type("IBMGRemoteControl", (), {
        "__module__": "win32com.gen_py.A7A3B4FA-10E4-4879-A0EF-7618FF0B2042x0x1x0.IBMGRemoteControl",
        "CLSID": "{9BDB8CCE-8681-435B-BA4A-5F1E5629DFF7}",
        "coclass_clsid": "{A78E3CF5-8712-4945-BC07-0363BF8BEAC2}",
    })
    handle = cls()
    handle._oleobj_ = object()
    handle.GetVersion = Mock(return_value="1.07")
    handle.GetInfoV = Mock(return_value="Busy" if fault else "Ready\r\n")
    label = "DEMO " + key
    return Selection(handle, key, label), dict(host_confirmed_hall_id=key, expected_control=label,
                                              remote_version="1.07", expected_status="Ready")


def read(selection, args):
    return compare_remote(selection, hall_id=_KEY, **args)


class BmgRemoteTests(unittest.TestCase):
    def test_reads_and_scope(self):
        for key in MODELS:
            selection, args = fixture(key)
            result = compare_remote(selection, hall_id=key, **args)
            self.assertEqual(result, dict(hall_id=key, identity_source="host", hardware_verified=False,
                                          software_version="1.07", reported_status="Ready",
                                          type_library_version="1.0"))
            selection.handle.GetVersion.assert_called_once_with()
            selection.handle.GetInfoV.assert_called_once_with("Status")
            selection, args = fixture(key, fault=True)
            result = compare_remote(selection, hall_id=key, **dict(args, expected_status="Busy"))
            self.assertEqual(result["reported_status"], "Busy")
            self.assertNotIn("ready", result)

    def test_wrong_reader_or_control_stops_before_read(self):
        selection, args = fixture(_KEY)
        for other in MODELS:
            if other != _KEY:
                with self.assertRaises(ValueError):
                    read(replace(selection, hall_id=other), args)
        for change in (dict(host_confirmed_hall_id="wrong"), dict(expected_control="another"),
                       dict(remote_version=True), dict(expected_status="Running"), dict(remote_version="")):
            with self.assertRaises(ValueError):
                read(selection, dict(args, **change))
        selection.handle.GetVersion.assert_not_called()
        selection.handle.GetInfoV.assert_not_called()

    def test_foreign_dispatch_and_library(self):
        for name in ("__module__", "CLSID", "coclass_clsid"):
            selection, args = fixture(_KEY)
            setattr(type(selection.handle), name, "Other")
            with self.assertRaises(ValueError):
                read(selection, args)
            selection.handle.GetVersion.assert_not_called()

    def test_unknown_version_never_falls_through_to_status(self):
        for value in (None, True, 1, "1.7", "1.07X", "1.07\x00", "1.08", b"1.07", ("1.07",)):
            selection, args = fixture(_KEY)
            selection.handle.GetVersion.return_value = value
            with self.assertRaises(ProtocolError):
                read(selection, args)
            selection.handle.GetInfoV.assert_not_called()

    def test_changed_session_timeout_empty_or_wrong_status_do_not_retry(self):
        for value in (None, False, "", "Unknown", "ready", "Ready\0", "Busy", "x" * 65):
            selection, args = fixture(_KEY)
            selection.handle.GetInfoV.return_value = value
            with self.assertRaises(ProtocolError):
                read(selection, args)
            selection.handle.GetInfoV.assert_called_once_with("Status")
        selection, args = fixture(_KEY)
        selection.handle.GetInfoV.side_effect = TimeoutError("private")
        with self.assertRaises(TransportTimeout):
            read(selection, args)
        selection.handle.GetInfoV.assert_called_once_with("Status")
        selection, args = fixture(_KEY)

        def changed():
            selection.handle._oleobj_ = object()
            return "1.07"

        selection.handle.GetVersion.side_effect = changed
        with self.assertRaises(ProtocolError):
            read(selection, args)
        selection.handle.GetInfoV.assert_not_called()
