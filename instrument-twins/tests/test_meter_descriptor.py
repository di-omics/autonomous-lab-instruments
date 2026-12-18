"""Synthetic USB metadata, including an optional real PyUSB class backed by memory."""

from array import array
from threading import RLock
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call

from core import ProtocolError, TransportTimeout
from drivers.readbacks.meter_descriptor import HALL_ID as ID, read_meter

MODELS = (ID,)
REV = "0102"
NEW = "0110"
SERIAL = "SIM-UNIT-42"


def _reply(version, fault):
    device = array("B", bytes.fromhex("12 01 00 02 00 00 00 40 b8 0e 02 ea 02 01 01 02 03 01"))
    device[12:14] = array("B", int(version, 16).to_bytes(2, "little"))
    text = (SERIAL if not fault else "SIM-UNIT-43").encode("utf-16-le")
    return [device, array("B", [len(text) + 2, 3]) + array("B", text)]


def fixture(key, fault=False, *, observed=REV, pinned=REV):
    device = type("Device", (), {"__module__": "usb.core"})()
    device.idVendor, device.idProduct = 0x0EB8, 0xEA02
    device.bus, device.address = 4, 7
    device.iSerialNumber = 3
    device.bcdDevice = int(observed, 16)
    device._ctx = SimpleNamespace(handle=object(), lock=RLock())
    device.ctrl_transfer = Mock(side_effect=_reply(observed, fault))
    return device, dict(host_confirmed_hall_id=key, expected_bus=4, expected_address=7,
                        expected_serial=SERIAL, expected_language=0x0409, expected_release=pinned,
                        descriptor_profile_confirmed=True)


def check(handle, kw):
    return read_meter(handle, hall_id=ID, **kw)


class Meter(unittest.TestCase):
    def test_both_descriptors_are_required(self):
        for version in (REV, NEW):
            h, kw = fixture(ID, observed=version, pinned=version)
            receipt = check(h, kw)
            self.assertIs(receipt["hardware_verified"], False)
            self.assertIs(receipt["serial_match"], True)
            self.assertEqual(receipt["device_version"], version)
            self.assertNotIn(SERIAL, repr(receipt))
            self.assertEqual(h.ctrl_transfer.call_args_list, [
                call(0x80, 6, 0x0100, 0, 18, timeout=1000),
                call(0x80, 6, 0x0303, 0x0409, 255, timeout=1000)])
        h, kw = fixture(ID, fault=True)
        with self.assertRaises(ProtocolError):
            check(h, kw)

    def test_uncertain_binding_never_reads(self):
        for name, value in (("expected_serial", "unknown"), ("descriptor_profile_confirmed", 1),
                            ("host_confirmed_hall_id", "other"), ("expected_release", "010A"),
                            ("expected_release", "0000"), ("expected_release", NEW),
                            ("expected_language", 0), ("expected_language", True),
                            ("expected_address", 8), ("expected_bus", False)):
            h, kw = fixture(ID)
            with self.assertRaises(ValueError):
                check(h, dict(kw, **{name: value}))
            h.ctrl_transfer.assert_not_called()
        for name, value in (("iSerialNumber", 0), ("idVendor", 10), ("idProduct", 10),
                            ("bus", 4.0), ("bcdDevice", None)):
            h, kw = fixture(ID)
            setattr(h, name, value)
            with self.assertRaises(ValueError):
                check(h, kw)
            h.ctrl_transfer.assert_not_called()
        for ctx in (SimpleNamespace(handle=None, lock=RLock()),
                    SimpleNamespace(handle=object(), lock=Mock(acquire=Mock(return_value=False)))):
            h, kw = fixture(ID)
            h._ctx = ctx
            with self.assertRaises(ValueError):
                check(h, kw)
            h.ctrl_transfer.assert_not_called()

    def test_malformed_or_cross_unit(self):
        for stage, index, value in ((0, 0, 14), (0, 1, 3), (0, 7, 0), (0, 8, 0),
                                    (0, 10, 0), (0, 12, 0x10), (0, 16, 0),
                                    (0, 14, 3), (0, 17, 0), (1, 0, 2), (1, 1, 1), (1, 3, 1)):
            h, kw = fixture(ID)
            replies = _reply(REV, False)
            replies[stage][index] = value
            h.ctrl_transfer.side_effect = replies
            with self.assertRaises(ProtocolError):
                check(h, kw)
            self.assertEqual(h.ctrl_transfer.call_count, stage + 1)

    def test_disconnect_fails_once_and_releases_original_lock(self):
        for stage in range(2):
            for mode in ("session", "lock", "timeout", "error"):
                h, kw = fixture(ID)
                lock = h._ctx.lock = Mock(acquire=Mock(return_value=True))
                replies = _reply(REV, False)

                def receive(*a, **k):
                    if h.ctrl_transfer.call_count == stage + 1:
                        if mode == "session":
                            h._ctx.handle = None
                        elif mode == "lock":
                            h._ctx.lock = RLock()
                        elif mode == "timeout":
                            raise TimeoutError(SERIAL)
                        else:
                            raise RuntimeError(SERIAL)
                    return replies.pop(0)

                h.ctrl_transfer.side_effect = receive
                with self.assertRaises(TransportTimeout if mode == "timeout" else ProtocolError) as caught:
                    check(h, kw)
                self.assertNotIn(SERIAL, str(caught.exception))
                self.assertEqual(h.ctrl_transfer.call_count, stage + 1)
                lock.release.assert_called_once_with()

    def test_pyusb_in_memory(self):
        try:
            import usb.core
        except ImportError:
            self.skipTest("optional PyUSB dependency")
        for fault in (False, True):
            dummy, kw = fixture(ID)
            meta = SimpleNamespace(bLength=18, bDescriptorType=1, bcdUSB=512,
                                   bDeviceClass=0, bDeviceSubClass=0, bDeviceProtocol=0, bMaxPacketSize0=64,
                                   idVendor=dummy.idVendor, idProduct=dummy.idProduct, bcdDevice=dummy.bcdDevice,
                                   iManufacturer=1, iProduct=2, iSerialNumber=3, bNumConfigurations=1,
                                   bus=4, address=7, port_number=1, port_numbers=(1,), speed=2)
            replies = _reply(REV, fault)
            seen = []

            def metadata(session, request_type, request, selector, lang, buf, timeout):
                seen.append((request_type, request, selector, lang, len(buf), timeout))
                raw = replies.pop(0)
                buf[:len(raw)] = raw
                return len(raw)

            transport = Mock(spec_set=["get_device_descriptor", "ctrl_transfer", "close_device"])
            transport.get_device_descriptor.return_value = meta
            transport.ctrl_transfer.side_effect = metadata
            device = usb.core.Device(object(), transport)
            device._ctx.handle = object()
            try:
                if fault:
                    with self.assertRaises(ProtocolError):
                        check(device, kw)
                else:
                    self.assertIs(check(device, kw)["serial_match"], True)
                self.assertEqual(seen, [(128, 6, 256, 0, 18, 1000), (128, 6, 771, 1033, 255, 1000)])
            finally:
                device._ctx.handle = None
