"""Offline PyPalmSens identity simulations on instrument and channel handles."""

import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from core import ProtocolError, TransportTimeout
from drivers.readbacks.palmsens_identity import MODELS, read_identity


SERIAL = "fixture-003"
DEVICE_ID = "fixture host port 3"
MULTI = {"palmsens-multipalmsens4", "palmsens-multiemstat4"}


def fixture(key):
    channel = 2 if key in MULTI else None
    manager = type("InstrumentManager", (), {"__module__": "pypalmsens._instruments.instrument_manager"})()
    manager.instrument = SimpleNamespace(id=DEVICE_ID, channel=-1 if channel is None else channel)
    manager.is_connected = Mock(return_value=True)
    manager.get_instrument_serial = Mock(return_value=SERIAL)
    args = dict(hall_id=key, host_confirmed_hall_id=key, expected_model=MODELS[key].model,
                expected_serial=SERIAL, expected_device_id=DEVICE_ID, expected_channel=channel)
    return manager, args


class PalmSensIdentityTests(unittest.TestCase):
    def test_exact_coverage_and_one_serial_read_per_id(self):
        path = Path(__file__).resolve().parents[1] / "fleet/interfaces/catalog.json"
        inventory = json.loads(path.read_bytes())["instruments"]
        self.assertEqual(len(MODELS), 9)
        self.assertEqual(set(MODELS), {k for k in inventory if k.startswith("palmsens-")})
        for key, q in MODELS.items():
            with self.subTest(hall_id=key):
                self.assertEqual(q.model, inventory[key]["model"])
                self.assertEqual(q.multichannel, key in MULTI)
                handle, args = fixture(key)
                result = read_identity(handle, **args)
                self.assertEqual(result["hall_id"], key)
                self.assertIs(result["serial_match"], True)
                self.assertIs(result["hardware_verified"], False)
                self.assertEqual(result["channel"], args["expected_channel"])
                self.assertNotIn(SERIAL, json.dumps(result))
                self.assertNotIn(DEVICE_ID, json.dumps(result))
                handle.get_instrument_serial.assert_called_once_with()

    def test_wrong_model_device_or_channel_never_reads(self):
        for key in MODELS:
            with self.subTest(hall_id=key):
                handle, args = fixture(key)
                for change in ({"expected_model": "other"}, {"host_confirmed_hall_id": "other"},
                               {"expected_device_id": "other"}, {"expected_serial": "unknown"},
                               {"expected_channel": True}, {"expected_channel": -1},
                               {"expected_channel": None if key in MULTI else 0}):
                    with self.assertRaises(ValueError):
                        read_identity(handle, **dict(args, **change))
                with self.assertRaises(ValueError):
                    read_identity(object(), **args)
                handle.instrument.channel = 3
                with self.assertRaises(ValueError):
                    read_identity(handle, **args)
                handle.get_instrument_serial.assert_not_called()

    def test_reject_mismatch_invalid_serial_and_transport_failure(self):
        for key in MODELS:
            with self.subTest(hall_id=key):
                for bad in ("mismatch", SERIAL + " ", None, 0, True, b"fixture-003",
                            TimeoutError(SERIAL), RuntimeError(SERIAL)):
                    handle, args = fixture(key)
                    if isinstance(bad, Exception):
                        handle.get_instrument_serial.side_effect = bad
                    else:
                        handle.get_instrument_serial.return_value = bad
                    expected = TransportTimeout if isinstance(bad, TimeoutError) else ProtocolError
                    with self.assertRaises(expected) as raised:
                        read_identity(handle, **args)
                    self.assertNotIn(SERIAL, str(raised.exception))
                    handle.get_instrument_serial.assert_called_once_with()

    def test_disconnect_before_or_during_serial_check(self):
        for key in MODELS:
            with self.subTest(hall_id=key):
                handle, args = fixture(key)
                handle.is_connected.return_value = False
                with self.assertRaises(ProtocolError):
                    read_identity(handle, **args)
                handle.get_instrument_serial.assert_not_called()
                handle.is_connected.side_effect = [True, False]
                with self.assertRaises(ProtocolError):
                    read_identity(handle, **args)
                handle.get_instrument_serial.assert_called_once_with()

    def test_replaced_instrument_cannot_supply_a_stale_serial(self):
        for key in MODELS:
            with self.subTest(hall_id=key):
                handle, args = fixture(key)

                def switch():
                    handle.instrument = SimpleNamespace(**vars(handle.instrument))
                    return SERIAL

                handle.get_instrument_serial.side_effect = switch
                with self.assertRaises(ProtocolError):
                    read_identity(handle, **args)
