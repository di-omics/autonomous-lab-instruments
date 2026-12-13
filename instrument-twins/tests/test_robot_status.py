"""Offline SDK record fixtures for three limited readbacks."""

import json
import unittest
from enum import Enum
from unittest.mock import Mock

from core import ProtocolError
from drivers.readbacks.robot_status import FR3, HAND_E, MODELS, RAIL, read_status

_FR = "pylibfranka._pylibfranka"
_RQ = "robotiq_grippers._core"
_PF = "pylabrobot.brooks.precise_flex.driver."
_SERIAL = "SYNTHETIC-CTRL-261"
_ROBOT_MODE = Enum("RobotMode", ["Idle", "UserStopped", "Unknown"], module=_FR)
_LINK = Enum("ConnectionState", ["Disconnected", "Connecting", "Operational", "Faulted"],
             start=0, module=_RQ)


def _record(module, class_name, **fields):
    record = type(class_name, (), {"__module__": module})()
    vars(record).update(fields)
    return record


def fixture(key, fault=False):
    kw = {"host_confirmed_hall_id": key}
    if key == FR3:
        stamp = _record(_FR, "Duration", to_sec=Mock(return_value=8.5 if fault else 7.5))
        handle = _record(_FR, "RobotState", robot_mode=_ROBOT_MODE.Idle, time=stamp)
        kw["expected_state_time_s"] = 7.5
    elif key == HAND_E:
        reply = "Operational" if fault else _LINK.Operational
        handle = _record(_RQ, "Gripper", connection_state=Mock(return_value=reply))
    elif key == RAIL:
        rail = _record(_PF + "features.rail", "PreciseFlexRailConfiguration")
        config = _record(_PF + "configuration", "PreciseFlexConfiguration", has_rail=True,
                         controller_serial="wrong" if fault else _SERIAL, rail=rail)
        feature = _record(_PF + "features.rail", "PreciseFlexRail", configuration=rail)
        handle = _record(_PF + "master", "PreciseFlexDriver", configuration=config, rail=feature)
        kw["expected_controller_serial"] = _SERIAL
    else:
        raise ValueError("missing fixture")
    return handle, kw


class RobotStatus(unittest.TestCase):
    def test_receipts_and_faults(self):
        for key in MODELS:
            with self.subTest(key=key):
                h, kw = fixture(key)
                receipt = read_status(h, hall_id=key, **kw)
                self.assertEqual(receipt["hall_id"], key)
                self.assertEqual(receipt["identity_source"], "host")
                self.assertIs(receipt["hardware_verified"], False)
                self.assertIs(receipt["freshness_verified"], False)
                self.assertNotIn(_SERIAL, json.dumps(receipt))
                bad, kw = fixture(key, True)
                with self.assertRaises(ProtocolError):
                    read_status(bad, hall_id=key, **kw)
                with self.assertRaises(ProtocolError):
                    read_status(object(), hall_id=key, **kw)

    def test_model_confirmation_precedes_read(self):
        h, _ = fixture(HAND_E)
        for selected, host in ((HAND_E, RAIL), ("unknown", "unknown"), (None, None)):
            with self.assertRaises(ValueError):
                read_status(h, hall_id=selected, host_confirmed_hall_id=host)
        with self.assertRaises(ValueError):
            read_status(h, hall_id=HAND_E, host_confirmed_hall_id=HAND_E,
                        expected_controller_serial=_SERIAL)
        h.connection_state.assert_not_called()

    def test_link_preserves_disconnection_and_fault(self):
        for state in _LINK:
            h, kw = fixture(HAND_E)
            h.connection_state.return_value = state
            self.assertEqual(read_status(h, hall_id=HAND_E, **kw)["connection_state"], state.name)
            h.connection_state.assert_called_once_with()
        h.connection_state.return_value = _record(_RQ, "ConnectionState", name="Operational", value=1)
        with self.assertRaises(ProtocolError):
            read_status(h, hall_id=HAND_E, **kw)
        h.connection_state.side_effect = RuntimeError(_SERIAL)
        with self.assertRaises(ProtocolError) as cm:
            read_status(h, hall_id=HAND_E, **kw)
        self.assertNotIn(_SERIAL, str(cm.exception))

    def test_snapshot_time_and_mode(self):
        h, kw = fixture(FR3)
        for invalid in (float("nan"), float("inf"), -1.0, None, True):
            with self.assertRaises(ValueError):
                read_status(h, hall_id=FR3, host_confirmed_hall_id=FR3, expected_state_time_s=invalid)
        h.time.to_sec.assert_not_called()
        h.robot_mode = _ROBOT_MODE.UserStopped
        self.assertEqual(read_status(h, hall_id=FR3, **kw)["robot_mode"], "UserStopped")
        h.time.to_sec.assert_called_once_with()
        for unknown in ("Idle", _ROBOT_MODE.Unknown, None):
            h.robot_mode = unknown
            with self.assertRaises(ProtocolError):
                read_status(h, hall_id=FR3, **kw)

    def test_zero_serial_placeholders(self):
        for serial in ("0", "000000", "0000-0000"):
            h, kw = fixture(RAIL)
            h.configuration.controller_serial = serial
            kw["expected_controller_serial"] = serial
            with self.assertRaises(ValueError):
                read_status(h, hall_id=RAIL, **kw)

    def test_rail_requires_consistent_cache_and_serial(self):
        h, kw = fixture(RAIL)
        for missing in (None, "", "unknown"):
            h.configuration.controller_serial = missing
            with self.assertRaises(ValueError):
                read_status(h, hall_id=RAIL, host_confirmed_hall_id=RAIL, expected_controller_serial=missing)
        other, _ = fixture(RAIL)
        for mutate in (("rail", None), ("configuration", None), ("rail", other.rail)):
            h, kw = fixture(RAIL)
            setattr(h, *mutate)
            with self.assertRaises(ProtocolError):
                read_status(h, hall_id=RAIL, **kw)
        h, kw = fixture(RAIL)
        h.configuration.has_rail = 1
        with self.assertRaises(ProtocolError):
            read_status(h, hall_id=RAIL, **kw)
