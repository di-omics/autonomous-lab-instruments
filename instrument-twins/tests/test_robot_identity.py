"""Synthetic device identities and failures. No vendor libraries or hardware."""
import asyncio
from datetime import datetime
import unittest
from unittest.mock import AsyncMock, Mock

from core import ProtocolError, TransportTimeout
from drivers.readbacks.robot_identity import MODELS, read_identity


SERIAL = "02345000001"
XARM = {
    "ufactory-lite-6": "6,9",
    "ufactory-ufactory-850": "6,12",
    "ufactory-xarm-5": "5,5",
    "ufactory-xarm-6": "6,6",
    "ufactory-xarm-7": "7,7",
}
PF400 = "brooks-automation-preciseflex-400"
PF3400 = "brooks-automation-preciseflex-3400"
UR5E = "universal-robots-ur5e"
ALL = set(XARM) | {PF400, PF3400, UR5E}


def _fake(model, *, invalid=False, timeout=False):
    if model in XARM:
        mock = type("XArmAPI", (), {"__module__": "xarm.wrapper.xarm_api"})()
        mock.connected = True
        prefix = "6,8" if invalid else XARM[model]
        mock.get_version = Mock(return_value=(0, f"{prefix},{SERIAL},HOST123,v1.12.3"))
        mock.get_robot_sn = Mock(return_value=(0, SERIAL))
        entry = mock.get_version
    elif model == PF400:
        mock = type("PreciseFlexDriver", (), {
            "__module__": "pylabrobot.brooks.precise_flex.driver.master"})()
        mock.request_robot_type = AsyncMock(return_value=10 if invalid else 12)
        mock.request_controller_serial = AsyncMock(return_value=SERIAL)
        mock.request_gpl_version = AsyncMock(return_value="GPL 5.1D4, Apr 25 2025, Release, ECM")
        entry = mock.request_robot_type
    elif model == PF3400:
        mock = type("PreciseFlex3400Backend", (), {
            "__module__": "pylabrobot.legacy.arms.precise_flex.pf_3400"})()
        mock.get_version = AsyncMock(return_value="unknown" if invalid else "TCP Command Server 3.0D4")
        entry = mock.get_version
    elif model == UR5E:
        mock = type("Dashboard", (), {})()
        mock.isConnected = Mock(return_value=True)
        mock.getRobotModel = Mock(return_value="UR5" if invalid else "UR5e")
        mock.getSerialNumber = Mock(return_value=SERIAL)
        entry = mock.getRobotModel
    else:
        raise ValueError(model)
    if timeout:
        entry.side_effect = TimeoutError()
    return mock


def _read(key, h, **changes):
    kwargs = dict(hall_id=key, host_confirmed_hall_id=key,
                  expected_serial=None if key == PF3400 else SERIAL)
    kwargs.update(changes)
    return asyncio.run(read_identity(h, **kwargs))


def iter_checks():
    """One receipt per completed scenario. Failures raise before yielding."""
    test = unittest.TestCase()
    test.assertEqual(set(MODELS), ALL)
    for key in sorted(ALL):
        record = _read(key, _fake(key))
        test.assertEqual(record["hall_id"], key)
        test.assertEqual(record["model"], MODELS[key].model)
        test.assertIsNotNone(datetime.fromisoformat(record["host_read_utc"]).tzinfo)
        test.assertNotIn(SERIAL, str(record))
        test.assertNotIn("HOST123", str(record))
        if key in XARM:
            test.assertEqual(record["firmware"], "v1.12.3")
        elif key == PF400:
            test.assertEqual(record["gpl_version"], "5.1D4")
        elif key == PF3400:
            test.assertEqual(record["tcs_version"], "3.0D4")
            test.assertEqual(record["identity_source"], "host")
        elif key == UR5E:
            test.assertEqual(record["identity_source"], "dashboard_model_and_serial_match")
        yield key, "matched"
        with test.assertRaises(ProtocolError):
            _read(key, _fake(key, invalid=True))
        yield key, "rejected"
        with test.assertRaises(TransportTimeout):
            _read(key, _fake(key, timeout=True))
        yield key, "error"


class IdentityTests(unittest.TestCase):
    def test_all_inventory_routes(self):
        self.assertEqual(len(list(iter_checks())), len(ALL) * 3)

    def test_bind_before_io(self):
        for key in ALL:
            with self.assertRaises(ValueError):
                _read(key, None, host_confirmed_hall_id="other")
            for bad in (["100"] if key == PF3400 else ["unknown", "000000", None, "", 1234]):
                with self.assertRaises(ValueError):
                    _read(key, _fake(key), expected_serial=bad)
            with self.assertRaises(ValueError):
                _read(key, None)
        with self.assertRaises(ValueError):
            _read("not-registered", None)

    def test_wrong_label(self):
        for key in ALL - {PF3400}:
            with self.assertRaises(ProtocolError):
                _read(key, _fake(key), expected_serial="99999999999")

    def test_cached_version_or_wrong_unit(self):
        key = "ufactory-xarm-6"
        for bad in [(1, ""), (False, "6,6,02345000001,C,v1.2.3"), (0, ""),
                    (0, "v1.2.3"), (0, "6,6,02345000001,C,v1.2.3\n"),
                    (0, "6,9,02345000001,C,v1.2.3"), (0, None), (0,), None]:
            mock = _fake(key)
            mock.get_version.return_value = bad
            with self.assertRaises(ProtocolError):
                _read(key, mock)
            mock.get_robot_sn.assert_not_called()
        for bad in [(1, SERIAL), (0, "2345000001"), (0, None)]:
            mock = _fake(key)
            mock.get_robot_sn.return_value = bad
            with self.assertRaises(ProtocolError):
                _read(key, mock)

    def test_legacy_and_controller_versions_are_distinct(self):
        old = _fake(PF3400)
        old.get_version.return_value = "v1.0.0"
        self.assertEqual(_read(PF3400, old)["tcs_version"], "v1.0.0")
        for bad in ("TCP Command Server 3.0D4", "GPL ?", "GPL 2.3\n", None):
            new = _fake(PF400)
            new.request_gpl_version.return_value = bad
            with self.assertRaises(ProtocolError):
                _read(PF400, new)

    def test_ur_binding_and_disconnect(self):
        mock = _fake(UR5E)
        del mock.getSerialNumber
        with self.assertRaises(ValueError):
            _read(UR5E, mock)
        mock.isConnected.assert_not_called()
        mock = _fake(UR5E)
        mock.isConnected.side_effect = [True, False]
        with self.assertRaises(ProtocolError):
            _read(UR5E, mock)
