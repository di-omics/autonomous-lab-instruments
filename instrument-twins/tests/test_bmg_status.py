"""Offline ActiveX contract checks. The dummy GUID is local to this fixture."""

from datetime import datetime, timezone
import unittest
from unittest.mock import Mock

from core import ProtocolError, TransportTimeout
from drivers.readbacks.bmg_status import MODELS, read_status


ID = "bmg-labtech-spectrostar-nano"
GUID = "687a33dd-5948-424c-b3c6-a24ffbebfdec"


def simulated_handle():
    cls = type("SimulatedDispatch", (), {"__module__": "win32com.gen_py.fixture",
                                          "CLSID": "{" + GUID.upper() + "}"})
    handle = cls()
    handle.GetInfoV = Mock(return_value="Ready")
    return handle


def check(handle, key=ID, **changes):
    args = dict(hall_id=key, host_confirmed_hall_id=key, control_name="SPECTROstar Nano",
                expected_interface_id=GUID)
    return read_status(handle, **dict(args, **changes))


class BmgStatusTests(unittest.TestCase):
    def test_status_and_negative_controls_for_every_supported_id(self):
        self.assertEqual(MODELS, {ID: "SPECTROstar Nano"})
        for key in MODELS:
            with self.subTest(hall_id=key):
                for state in ("Ready", "Busy"):
                    handle = simulated_handle()
                    handle.GetInfoV.return_value = " " + state + "\r\n"
                    result = check(handle, key)
                    handle.GetInfoV.assert_called_once_with("Status")
                    self.assertEqual(datetime.fromisoformat(result.pop("host_read_utc")).tzinfo, timezone.utc)
                    self.assertEqual(result, dict(hall_id=key, identity_source="host", status=state,
                                                  hardware_verified=False))
                for changes in ({"host_confirmed_hall_id": "bmg-labtech-pherastar-fsx"},
                                {"control_name": "FLUOstar"}, {"control_name": None}):
                    handle = simulated_handle()
                    with self.assertRaises(ValueError):
                        check(handle, key, **changes)
                    handle.GetInfoV.assert_not_called()
                for bad in (b"Ready", True, 0, "ready", "Idle", "Ready\x00", "Ready\nBusy",
                            "Busy" + " " * 70, "", None, "unknown"):
                    handle = simulated_handle()
                    handle.GetInfoV.return_value = bad
                    with self.assertRaises(ProtocolError):
                        check(handle, key)
                    handle.GetInfoV.assert_called_once_with("Status")
                for cause, expected in ((TimeoutError(), TransportTimeout), (OSError(), ProtocolError)):
                    handle = simulated_handle()
                    handle.GetInfoV.side_effect = cause
                    with self.assertRaises(expected):
                        check(handle, key)
                    handle.GetInfoV.assert_called_once_with("Status")

    def test_reject_siblings_and_unverified_clients_before_call(self):
        handle = simulated_handle()
        for key in ("bmg-labtech-pherastar-fsx", "bmg-labtech-nephelostar-plus", "bmg-labtech-fluostar-omega"):
            with self.assertRaises(ValueError):
                check(handle, key)
        for token in ("00000000-0000-0000-0000-000000000000", GUID[:-1] + "0", "", None, "placeholder"):
            with self.assertRaises(ValueError):
                check(handle, expected_interface_id=token)
        type(handle).__module__ = "other"
        with self.assertRaises(ValueError):
            check(handle)
        handle.GetInfoV.assert_not_called()
