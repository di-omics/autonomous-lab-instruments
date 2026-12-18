"""Injected synthetic revisions through the registered status readers. No device access."""
import unittest

from core import ProtocolError
from drivers.readbacks import controller_identity as c, host_monitor as h, sdk_inventory as sdk
from fleet.backends import BackendRegistry
from tests import test_controller_identity as ctrl, test_host_monitor as monitor, test_sdk_inventory as inv
from tests.test_device_bindings import invoke


# Fixture values only. Each change is one component of a controller version.
PAIRS = {
    c.LC: ("1.2.3.4", "1.2.3.5"),
    c.FLEX: ("1.01.0", "1.01.1"),
    c.SF10: ("1.8", "1.9"),
    c.PSD4: ("SIM1.2", "SIM1.3"),
    sdk.DUO: ("1.2.3", "1.2.4"),
    h.SQUID: ("1.5", "1.6"),
}


def scenario(key, reported, expected):
    module = {h.SQUID: monitor, sdk.DUO: inv}.get(key, ctrl)
    handle, args = module.fixture(key)
    args.update(expected_firmware=expected)
    if key == c.LC:
        handle.info.firmware_version = reported
    elif key == c.FLEX:
        handle.version = expected
        handle._connection.command.return_value = ("VER KingFisherFlex " + reported + " SIM-402",)
    elif key == c.PSD4:
        ctrl.psd_frame(handle, reported)
    elif key == c.SF10:
        handle.read_until.return_value = ("SF10 v" + reported + "\r").encode("ascii")
    elif key == sdk.DUO:
        handle.get_firmware_version.return_value = reported
    else:
        handle.firmware_version = tuple(map(int, reported.split(".")))
    return handle, args


class VersionDrift(unittest.IsolatedAsyncioTestCase):
    async def test_version_pin_is_independent_of_report(self):
        registry = BackendRegistry()
        for key, (start, patch) in PAIRS.items():
            route = registry.readback(key)
            for expected, seen in ((start, start), (start, patch), (patch, patch), (patch, start)):
                with self.subTest(key=key, expected=expected, reported=seen):
                    handle, args = scenario(key, seen, expected)
                    if expected != seen:
                        with self.assertRaises(ProtocolError):
                            await invoke(route, key, handle, args)
                    else:
                        result = await invoke(route, key, handle, args)
                        self.assertIs(result["hardware_verified"], False)
                        self.assertEqual(result["firmware"], expected)
