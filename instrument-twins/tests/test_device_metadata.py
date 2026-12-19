"""Offline checks for the metadata-only adapters. No vendor imports or connections."""

from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock

from core import ProtocolError, TransportTimeout
from drivers.readbacks import binding_for
from drivers.readbacks.device_metadata import OPTIMELT, REGLO, ROUTES, STRIP, USBSession


MODELS = tuple(ROUTES)
SERIAL = "00001"
IDENTITY = b"Stanford_Research_Systems,MPA100,s/n00001,ver010\r"
DEVICE_ID = "abcd1234abcd1234"
PRIVATE = "private-device-details"
SerialTimeout = type("SerialTimeoutException", (OSError,), {"__module__": "serial.serialutil"})
CloudTimeout = type("YoLinkTimeoutError", (Exception,), {"__module__": "yolink.exception"})
Strip = type("YoLinkMultiOutlet", (), {"__module__": "yolink.devices.multi_outlet"})


def usb(key, reply):
    port = SimpleNamespace(is_open=True, timeout=1, write_timeout=1, in_waiting=0,
                           write=Mock(side_effect=len), read_until=Mock(return_value=reply))
    return USBSession(port, host_confirmed_hall_id=key), port


def fixture(key, fault=False):
    if key == OPTIMELT:
        reply = IDENTITY.replace(b"00001", b"00002") if fault else IDENTITY
        return usb(key, reply)[0], {"expected_serial": SERIAL}
    if key == REGLO:
        return usb(key, b"011x\r\n" if fault else b"0114\r\n")[0], {}
    if key != STRIP:
        raise KeyError(key)
    handle = Strip()
    handle.id, handle.type, handle.model_name = DEVICE_ID, "MultiOutlet", "YS6801-UC"
    data = {"newVersion": {"versionCode": "0900"}}
    if not fault:
        data["version"] = "0102"
    handle.call_device = AsyncMock(return_value=SimpleNamespace(
        code="000000", method="MultiOutlet.getVersion", data=data))
    return handle, {"host_confirmed_hall_id": key, "expected_device_id": DEVICE_ID}


class SerialMetadata(unittest.TestCase):
    def test_fixed_queries_redacted_receipts_and_one_use_sessions(self):
        for key, reply, request, end, version in (
                (OPTIMELT, IDENTITY, b"*IDN?\n", b"\r", "010"),
                (REGLO, b"0114\r\n", b"0(\r", b"\r\n", "0114")):
            with self.subTest(key=key):
                session, port = usb(key, reply)
                args = {"expected_serial": SERIAL} if key == OPTIMELT else {}
                read = binding_for(key).operation
                receipt = read(session, **args)
                self.assertEqual(receipt["firmware"], version)
                self.assertIs(receipt["hardware_verified"], False)
                if key == OPTIMELT:
                    self.assertIs(receipt["serial_match"], True)
                    self.assertNotIn(SERIAL, str(receipt))
                else:
                    self.assertEqual(receipt["identity_source"], "host")
                    self.assertNotIn("serial_match", receipt)
                with self.assertRaises(ProtocolError):
                    read(session, **args)
                port.write.assert_called_once_with(request)
                port.read_until.assert_called_once()
                self.assertEqual(port.read_until.call_args.args, (end,))
                self.assertLessEqual(port.read_until.call_args.kwargs["size"], 64)

    def test_wrong_connection_and_invalid_label_do_not_write(self):
        with self.assertRaises(ValueError):
            USBSession(None, host_confirmed_hall_id=STRIP)
        session, port = usb(OPTIMELT, IDENTITY)
        with self.assertRaises(ValueError):
            binding_for(REGLO).operation(session)
        for serial in ("00000", "1", "00001 ", "unknown", 1, None):
            with self.subTest(serial=serial), self.assertRaises(ValueError):
                binding_for(OPTIMELT).operation(session, expected_serial=serial)
        port.write.assert_not_called()

    def test_port_preconditions(self):
        for field, value in (("in_waiting", 1), ("is_open", False), ("timeout", None),
                             ("write_timeout", float("inf")), ("timeout", True), ("timeout", 0)):
            session, port = usb(REGLO, b"0114\r\n")
            setattr(port, field, value)
            with self.subTest(field=field, value=value), self.assertRaises(ProtocolError):
                binding_for(REGLO).operation(session)
            port.write.assert_not_called()

    def test_reject_mismatches_truncation_extra_bytes_and_wrong_framing(self):
        for key, replies in (
                (OPTIMELT, (IDENTITY.replace(b"MPA100", b"MPA101"), IDENTITY[:-1],
                            IDENTITY.replace(b"00001", b"10001"), IDENTITY + b"\n")),
                (REGLO, (b"011\r\n", b"0114\r", b"0114\n", b"0114\r\n0114\r\n",
                         b"011\xff\r\n", b"0" * 65, None))):
            for reply in replies:
                session, port = usb(key, reply)
                args = {"expected_serial": SERIAL} if key == OPTIMELT else {}
                with self.subTest(key=key, reply=reply), self.assertRaises(ProtocolError):
                    binding_for(key).operation(session, **args)
                port.write.assert_called_once()

    def test_pending_second_reply_and_short_write(self):
        session, port = usb(REGLO, b"0114\r\n")

        def read(*args, **kwargs):
            port.in_waiting = 6
            return b"0114\r\n"

        port.read_until.side_effect = read
        with self.assertRaises(ProtocolError):
            binding_for(REGLO).operation(session)
        session, port = usb(REGLO, b"0114\r\n")
        port.write.side_effect = lambda data: len(data) - 1
        with self.assertRaises(ProtocolError):
            binding_for(REGLO).operation(session)
        port.read_until.assert_not_called()

    def test_timeout_and_redacted_transport_failure_spend_session(self):
        for failure, error in ((SerialTimeout, TransportTimeout), (TimeoutError, TransportTimeout),
                               (None, TransportTimeout), (OSError, ProtocolError)):
            session, port = usb(REGLO, b"")
            if failure:
                method = port.write if failure is SerialTimeout else port.read_until
                method.side_effect = failure(PRIVATE)
            with self.subTest(failure=failure), self.assertRaises(error) as caught:
                binding_for(REGLO).operation(session)
            self.assertNotIn(PRIVATE, str(caught.exception))
            with self.assertRaises(ProtocolError):
                binding_for(REGLO).operation(session)
            port.write.assert_called_once()


class StripMetadata(unittest.IsolatedAsyncioTestCase):
    async def test_only_installed_version_and_no_device_id(self):
        handle, args = fixture(STRIP)
        receipt = await binding_for(STRIP).operation(handle, **args)
        handle.call_device.assert_awaited_once()
        request, = handle.call_device.await_args.args
        self.assertEqual((request.method, request.params), ("getVersion", {}))
        self.assertEqual(receipt["firmware"], "0102")
        self.assertIs(receipt["hardware_verified"], False)
        self.assertNotIn(DEVICE_ID, str(receipt))
        self.assertNotIn("0900", str(receipt))

    async def test_wrong_device_identity_stops_before_call(self):
        for field, value in (("type", "Outlet"), ("model_name", "YS6802-UC"),
                             ("model_name", "YS6801"), ("id", "ab" * 8),
                             ("expected_device_id", "0" * 16), ("expected_device_id", "unknown"),
                             ("host_confirmed_hall_id", REGLO)):
            handle, args = fixture(STRIP)
            if field in args:
                args[field] = value
                if field == "expected_device_id":
                    handle.id = value
            else:
                setattr(handle, field, value)
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                await binding_for(STRIP).operation(handle, **args)
            handle.call_device.assert_not_awaited()

    async def test_no_update_fallback_or_ambiguous_reply(self):
        for changes in ({"method": "MultiOutlet.getState"}, {"code": "000201"},
                        {"data": None}, {"data": {"newVersion": {"versionCode": "0900"}}},
                        {"data": {"version": 1}}, {"data": {"version": DEVICE_ID}},
                        {"data": {"version": "a1\n"}}, {"data": {"version": "unknown"}},
                        {"data": {"version": "0102", "deviceId": "ab" * 8}},
                        {"data": {"version": "0102", "modelName": "YS6802-UC"}}):
            handle, args = fixture(STRIP)
            vars(handle.call_device.return_value).update(changes)
            with self.subTest(changes=changes), self.assertRaises(ProtocolError):
                await binding_for(STRIP).operation(handle, **args)
            handle.call_device.assert_awaited_once()

    async def test_recheck_handle_after_await(self):
        handle, args = fixture(STRIP)

        async def switched(request):
            handle.id = "ab" * 8
            return handle.call_device.return_value

        handle.call_device.side_effect = switched
        with self.assertRaises(ProtocolError):
            await binding_for(STRIP).operation(handle, **args)
        handle.call_device.assert_awaited_once()

    async def test_sdk_errors_are_redacted_without_adapter_retry(self):
        for failure, error in ((TimeoutError, TransportTimeout), (CloudTimeout, TransportTimeout),
                               (RuntimeError, ProtocolError)):
            handle, args = fixture(STRIP)
            handle.call_device.side_effect = failure(PRIVATE)
            with self.subTest(failure=failure), self.assertRaises(error) as caught:
                await binding_for(STRIP).operation(handle, **args)
            self.assertNotIn(PRIVATE, str(caught.exception))
            handle.call_device.assert_awaited_once()
