"""Fake ZEN property tree. No ZEN, microscope, motor or image access."""
from types import SimpleNamespace
import unittest
from unittest.mock import PropertyMock

from core import ProtocolError, TransportTimeout
from drivers.readbacks import zen_focus as zen
from fleet.backends import BackendRegistry

MODELS = (zen.HALL,)


def fixture(key, fault=False):
    if key not in MODELS:
        raise KeyError(key)
    focus = SimpleNamespace(ActualPosition=3.5 if fault else -3.5)
    return SimpleNamespace(Devices=SimpleNamespace(Focus=focus)), dict(
        host_confirmed_hall_id=key, expected_position=-3.5, exclusive_session=True)


class Focus(unittest.TestCase):
    def test_single_property_read(self):
        client, opts = fixture(zen.HALL)
        prop = PropertyMock(return_value=-3.5)
        client.Devices.Focus = type("Focus", (), {"ActualPosition": prop, "__slots__": ()})()
        result = BackendRegistry().readback(zen.HALL).operation(client, **opts)
        self.assertEqual(result, dict(hall_id=zen.HALL, identity_source="host", position_match=True,
                                      hardware_verified=False, freshness_verified=False))
        prop.assert_called_once_with()

    def test_bad_host_binding_makes_no_read(self):
        client, opts = fixture(zen.HALL)
        prop = PropertyMock(return_value=-3.5)
        client.Devices.Focus = type("Focus", (), {"ActualPosition": prop})()
        for bad in (dict(host_confirmed_hall_id="zeiss-lightsheet-7"), dict(exclusive_session=1),
                    dict(expected_position=False), dict(expected_position=float("nan")),
                    dict(expected_position="0"), dict(expected_position=2**53)):
            with self.assertRaises(ValueError):
                zen.read_focus(client, hall_id=zen.HALL, **dict(opts, **bad))
        prop.assert_not_called()

    def test_malformed_coordinate_or_sdk_error_fails_closed(self):
        client, opts = fixture(zen.HALL)
        opts.update(hall_id=zen.HALL, expected_position=1.0)
        for raw in (1, True, "1.0", None, float("nan"), float("inf"), 1.0001):
            client.Devices.Focus.ActualPosition = raw
            with self.assertRaises(ProtocolError):
                zen.read_focus(client, **opts)
        for error in (RuntimeError("private"), TimeoutError("private")):
            prop = PropertyMock(side_effect=error)
            client.Devices.Focus = type("Focus", (), {"ActualPosition": prop})()
            with self.assertRaises(TransportTimeout if isinstance(error, TimeoutError) else ProtocolError) as caught:
                zen.read_focus(client, **opts)
            self.assertNotIn("private", str(caught.exception))
            prop.assert_called_once_with()

    def test_other_microscope_keeps_only_export(self):
        registry = BackendRegistry()
        key = "zeiss-lightsheet-7"
        self.assertEqual(registry.describe(key)["coverage"], "data_only")
        self.assertIs(registry.readback(key), registry.export(key))
        self.assertIsNot(registry.readback(zen.HALL), registry.export(zen.HALL))
