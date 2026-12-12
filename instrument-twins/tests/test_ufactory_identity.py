"""Offline SDK fixtures. No vendor module, robot or network required."""

from datetime import datetime, timezone
import json
import unittest
from unittest.mock import Mock, call

from core import ProtocolError, TransportTimeout
from drivers.readbacks.ufactory_identity import MODELS, read_identity


# Independent expected tuples for the five reviewed variants.
FIXTURES = {
    "ufactory-lite-6": (6, 9, "LI130000000001"),
    "ufactory-ufactory-850": (6, 12, "FX130000000002"),
    "ufactory-xarm-5": (5, 5, "XF130000000003"),
    "ufactory-xarm-6": (6, 6, "XI130000000004"),
    "ufactory-xarm-7": (7, 7, "XS130000000005"),
}


def simulated(key):
    axis, kind, serial = FIXTURES[key]
    arm = Mock(spec_set=["axis", "device_type", "connected", "get_robot_sn"])
    arm.connected = True
    arm.axis, arm.device_type = axis, kind
    arm.get_robot_sn.return_value = (0, serial)
    return arm, dict(hall_id=key, host_confirmed_hall_id=key, expected_serial=serial)


class UfactoryIdentityTests(unittest.TestCase):
    def test_all_variants_one_read_and_redacted_result(self):
        self.assertEqual(set(FIXTURES), set(MODELS))
        for key, (axis, kind, serial) in FIXTURES.items():
            with self.subTest(key=key):
                arm, args = simulated(key)
                result = read_identity(arm, **args)
                self.assertEqual(arm.method_calls, [call.get_robot_sn()])
                self.assertEqual((result["hall_id"], result["axis"], result["device_type"]),
                                 (key, axis, kind))
                self.assertIs(result["serial_match"], True)
                self.assertIs(result["hardware_verified"], False)
                self.assertNotIn(serial, json.dumps(result))
                self.assertEqual(datetime.fromisoformat(result["host_read_utc"]).tzinfo, timezone.utc)

    def test_every_model_rejects_mismatched_unit_and_nonzero_with_cached_serial(self):
        for key, (_, _, serial) in FIXTURES.items():
            for reply in ((0, serial[:-1] + "9"), (2, serial), (-1, serial)):
                with self.subTest(key=key, reply=reply):
                    arm, args = simulated(key)
                    arm.get_robot_sn.return_value = reply
                    with self.assertRaises(ProtocolError):
                        read_identity(arm, **args)
                    self.assertEqual(arm.method_calls, [call.get_robot_sn()])

    def test_preflight_rejects_sibling_variants_and_label_errors_before_query(self):
        for key, (_, _, serial) in FIXTURES.items():
            arm, args = simulated(key)
            for other, (_, _, wrong) in FIXTURES.items():
                if key == other:
                    continue
                with self.subTest(key=key, other=other):
                    with self.assertRaises(ValueError):
                        read_identity(arm, **dict(args, host_confirmed_hall_id=other))
                    with self.assertRaises(ValueError):
                        read_identity(arm, **dict(args, expected_serial=wrong))
                    sibling, _ = simulated(other)
                    with self.assertRaises(ProtocolError):
                        read_identity(sibling, **args)
                    sibling.get_robot_sn.assert_not_called()
            for bad in ("N/A", None, "", "unknown", serial + " ", serial[:2] + "0"*12,
                        serial[:2] + "X"*12, serial[:2] + "9"*12, "CS130000000005"):
                with self.subTest(key=key, bad=bad), self.assertRaises(ValueError):
                    read_identity(arm, **dict(args, expected_serial=bad))
            arm.get_robot_sn.assert_not_called()

    def test_malformed_or_incomplete_sdk_response(self):
        key = "ufactory-lite-6"
        serial = FIXTURES[key][2]
        for reply in ((False, serial), (0.0, serial), [0, serial], None, (0, serial.encode()),
                      (0, serial, "extra"), (0,), (0, "UNKNOWN"), (0, None)):
            with self.subTest(reply=reply):
                arm, args = simulated(key)
                arm.get_robot_sn.return_value = reply
                with self.assertRaises(ProtocolError):
                    read_identity(arm, **args)

    def test_errors_and_changed_handle_are_not_retried(self):
        for key in FIXTURES:
            for error, expected in [(TimeoutError(), TransportTimeout), (OSError(), ProtocolError)]:
                arm, args = simulated(key)
                arm.get_robot_sn.side_effect = error
                with self.subTest(key=key, error=error), self.assertRaises(expected):
                    read_identity(arm, **args)
                arm.get_robot_sn.assert_called_once_with()
            for attr, value in (("connected", False), ("axis", 0), ("device_type", -1)):
                arm, args = simulated(key)
                setattr(arm, attr, value)
                with self.assertRaises(ProtocolError):
                    read_identity(arm, **args)
                arm.get_robot_sn.assert_not_called()
                arm, args = simulated(key)

                def changed():
                    setattr(arm, attr, value)
                    return 0, args["expected_serial"]

                arm.get_robot_sn.side_effect = changed
                with self.assertRaises(ProtocolError):
                    read_identity(arm, **args)
                arm.get_robot_sn.assert_called_once_with()

    def test_linear_track_cannot_be_inferred_from_the_attached_arm(self):
        arm, args = simulated("ufactory-xarm-6")
        track = "ufactory-xarm-linear-track-linear-motor"
        with self.assertRaises(ValueError):
            read_identity(arm, **dict(args, hall_id=track, host_confirmed_hall_id=track))
        arm.get_robot_sn.assert_not_called()
