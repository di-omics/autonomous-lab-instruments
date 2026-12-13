"""Synthetic reader sessions, including the selector's positive and negative controls."""

import asyncio
import json
import unittest
from unittest.mock import AsyncMock, Mock, PropertyMock, patch

from core import ProtocolError, TransportTimeout
from drivers.readbacks.optics_status import ABS96, L96, MODELS, SOFTMAX, read_l96_status, read_status
from tests.test_softmax_status import SimClient


def fixture(key, fault=False):
    kwargs = {"host_confirmed_hall_id": key}
    if key in SOFTMAX:
        handle = SimClient()
        kwargs.update(reader_token=SOFTMAX[key], host_confirmed_guide="5049094 E", timeout_s=1)
        if fault:
            handle.reply = lambda: handle.CommandCompleted.emit(handle, QueueID=7, StringResult="UNKNOWN")
    elif key == ABS96:
        handle = Mock(spec_set=["is_open", "in_waiting", "timeout", "write_timeout", "write", "read_until"])
        handle.is_open, handle.in_waiting = True, 0
        handle.timeout = handle.write_timeout = 1
        handle.write.return_value = len(b"!SN()\r\n")
        serial = b"TEST-074" if fault else b"TEST-073"
        handle.read_until.return_value = b"!SN()\r\n" + serial + b"\r\n#SN()\r\n"
        kwargs.update(expected_serial="TEST-073", host_confirmed_bare_serial=True)
    elif key == L96:
        cls = type("ByonoyLuminescence96", (), {"__module__": "pylabrobot.byonoy.luminescence_96"})
        handle = cls()
        handle.preferred_pickup_location = None
        handle.get_size_x = lambda: 139.7
        handle.get_size_y = lambda: 97.5
        handle.get_size_z = lambda: 35
        handle.request_api_version = AsyncMock(return_value=True if fault else 12)
    else:
        raise AssertionError("missing fixture")
    return handle, kwargs


class OpticalReaders(unittest.IsolatedAsyncioTestCase):
    async def test_no_private_metadata_in_preflight_errors(self):
        for key, prop in ((ABS96, "is_open"), (ABS96, "timeout"), (ABS96, "write_timeout"),
                          (L96, "preferred_pickup_location")):
            handle, kwargs = fixture(key)
            broken = PropertyMock(side_effect=RuntimeError("private-host-detail"))
            with patch.object(type(handle), prop, broken, create=True), self.assertRaises(ValueError) as error:
                if key == ABS96:
                    read_status(handle, hall_id=key, **kwargs)
                else:
                    await read_l96_status(handle, hall_id=key, **kwargs)
            self.assertNotIn("private", str(error.exception))
            (handle.write if key == ABS96 else handle.request_api_version).assert_not_called()

    async def test_full_registry_contract(self):
        self.assertEqual(len(MODELS), 4)
        for key in MODELS:
            for fault in (False, True):
                handle, kwargs = fixture(key, fault)
                with self.subTest(key=key, fault=fault):
                    if key == L96:
                        if fault:
                            with self.assertRaises(ProtocolError):
                                await read_l96_status(handle, hall_id=key, **kwargs)
                            continue
                        record = await read_l96_status(handle, hall_id=key, **kwargs)
                        self.assertEqual(record["api_version"], 12)
                        handle.request_api_version.assert_awaited_once_with()
                    else:
                        if fault:
                            with self.assertRaises(ProtocolError):
                                read_status(handle, hall_id=key, **kwargs)
                            continue
                        record = read_status(handle, hall_id=key, **kwargs)
                    self.assertEqual(record["hall_id"], key)
                    self.assertIs(record["hardware_verified"], False)
                    self.assertEqual(record["identity_source"], "host")

    def test_case_sensitive_reader_and_revision_before_query(self):
        self.assertEqual(SOFTMAX, {"molecular-devices-spectramax-abs-plus": "AbsPlus",
                                   "molecular-devices-spectramax-id3": "SpectraMax iD3"})
        for key in SOFTMAX:
            handle, kw = fixture(key)
            for arg in (dict(host_confirmed_hall_id=L96), dict(reader_token=kw["reader_token"].swapcase()),
                        dict(host_confirmed_guide="5049094 D"), dict(reader_token="SPECTRAmax ABSPlus"),
                        dict(timeout_s=True), dict(timeout_s=float("nan"))):
                with self.assertRaises(ValueError):
                    read_status(handle, hall_id=key, **dict(kw, **arg))
            handle.cls.FullName = "Other"
            with self.assertRaises(ValueError):
                read_status(handle, hall_id=key, **kw)
            self.assertEqual(handle.calls, 0)

    def test_status_events_are_correlated(self):
        for key in SOFTMAX:
            handle, kw = fixture(key)

            def reply():
                handle.CommandCompleted.emit(handle, QueueID=1, StringResult="IDLE")
                handle.CommandCompleted.emit(handle, QueueID=7, StringResult="OFFLINE")

            handle.reply = reply
            result = read_status(handle, hall_id=key, **kw)
            self.assertEqual((result["command_id"], result["status"]), (7, "OFFLINE"))

            def failed():
                handle.ErrorReport.emit(handle, QueueID=7, Error="private")
                reply()

            handle.reply = failed
            with self.assertRaises(ProtocolError) as exc:
                read_status(handle, hall_id=key, **kw)
            self.assertNotIn("private", str(exc.exception))
            self.assertEqual(handle.calls, 2)
            self.assertFalse(handle.ErrorReport.handlers or handle.CommandCompleted.handlers)

    def test_manual_only_bounded_serial_comparison(self):
        line, kw = fixture(ABS96)
        receipt = read_status(line, hall_id=ABS96, **kw)
        self.assertTrue(receipt["serial_match"])
        self.assertNotIn(kw["expected_serial"], json.dumps(receipt))
        line.write.assert_called_once_with(b"!SN()\r\n")
        line.read_until.assert_called_once_with(b"#SN()\r\n", size=len(line.read_until.return_value))

    def test_serial_rejections_before_any_write(self):
        for arg in (dict(host_confirmed_hall_id=ABS96+"-automate"), dict(host_confirmed_bare_serial=1),
                    dict(expected_serial="unknown"), dict(expected_serial="000"), dict(expected_serial="abc\n")):
            line, kw = fixture(ABS96)
            with self.assertRaises(ValueError):
                read_status(line, hall_id=ABS96, **dict(kw, **arg))
            line.write.assert_not_called()
        for property_name, bad in (("is_open", False), ("timeout", None), ("write_timeout", 0), ("in_waiting", 1)):
            line, kw = fixture(ABS96)
            setattr(line, property_name, bad)
            with self.assertRaises((ValueError, ProtocolError)):
                read_status(line, hall_id=ABS96, **kw)
            line.write.assert_not_called()

    def test_serial_partial_stale_and_missing_reply(self):
        for reply in (b"", b"!SN()\r\nTEST-073\r\n", b"TEST-073\r\n#SN()\r\n", b"!SN()\r\nERROR\r\n#SN()\r\n"):
            line, kw = fixture(ABS96)
            line.read_until.return_value = reply
            with self.assertRaises(ProtocolError):
                read_status(line, hall_id=ABS96, **kw)
        line, kw = fixture(ABS96)
        line.write.return_value = 1
        with self.assertRaises(ProtocolError):
            read_status(line, hall_id=ABS96, **kw)
        line.read_until.assert_not_called()
        line, kw = fixture(ABS96)
        line.read_until.side_effect = TimeoutError("private")
        with self.assertRaises(TransportTimeout):
            read_status(line, hall_id=ABS96, **kw)
        self.assertEqual(line.write.call_count, 1)

    async def test_l96_excludes_automate_and_unverified_versions(self):
        for field, value in (("preferred_pickup_location", object()), ("get_size_z", lambda: 41.7)):
            handle, kw = fixture(L96)
            setattr(handle, field, value)
            with self.assertRaises(ValueError):
                await read_l96_status(handle, hall_id=L96, **kw)
            handle.request_api_version.assert_not_called()
        handle, kw = fixture(L96)
        with self.assertRaises(ValueError):
            await read_l96_status(handle, hall_id=L96+"-automate", **kw)
        handle.request_api_version.assert_not_called()
        for value in (0, -1, 2**32-1, "2", 1.5, None):
            handle.request_api_version.return_value = value
            with self.assertRaises(ProtocolError):
                await read_l96_status(handle, hall_id=L96, **kw)
        handle.request_api_version.side_effect = asyncio.TimeoutError("private")
        with self.assertRaises(TransportTimeout):
            await read_l96_status(handle, hall_id=L96, **kw)
