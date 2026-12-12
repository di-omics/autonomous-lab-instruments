"""Offline camera SDK contracts. No SDK imports, discovery, streaming or device writes."""

from datetime import datetime, timezone
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call

from core import ProtocolError
from drivers.readbacks.camera_identity import read_basler_ace2, read_realsense_d435i


SKU = "a2A1920-160umPRO"
SERIAL = "00123456"
INFO = SimpleNamespace(name=object(), product_id=object(), serial_number=object(),
                       firmware_version=object())


def basler():
    c = Mock(spec_set=["IsOpen", "IsCameraDeviceRemoved", "DeviceVendorName",
                       "DeviceModelName", "DeviceSerialNumber", "DeviceFirmwareVersion"])
    c.IsOpen.return_value = True
    c.IsCameraDeviceRemoved.return_value = False
    c.DeviceVendorName.Value = "Basler"
    c.DeviceModelName.Value = SKU
    c.DeviceSerialNumber.Value = SERIAL
    c.DeviceFirmwareVersion.Value = "1.2.3"
    return c


def intel():
    d = Mock(spec_set=["supports", "get_info"])
    d.supports.return_value = True
    d.get_info.side_effect = {INFO.name: "RealSense D435I", INFO.product_id: "0B3A",
                              INFO.serial_number: SERIAL, INFO.firmware_version: "5.15.1.1"}.__getitem__
    return d


def read_basler(c, model=SKU, serial=SERIAL):
    return read_basler_ace2(c, expected_model=model, expected_serial=serial)


def read_intel(d, serial=SERIAL):
    return read_realsense_d435i(d, camera_info=INFO, expected_serial=serial)


class CameraMetadataTests(unittest.TestCase):
    def test_basler_exact_skus(self):
        for sku in ("a2A1920-160umBAS", SKU, "a2A1920-160ucBAS", "a2A1920-160ucPRO"):
            c = basler()
            c.DeviceModelName.Value = sku
            record = read_basler(c, sku)
            self.assertEqual(datetime.fromisoformat(record.pop("host_read_utc")).tzinfo, timezone.utc)
            self.assertEqual(record, {"hall_id": "basler-ace-2", "model": sku,
                                      "serial": SERIAL, "firmware": "1.2.3"})
            self.assertEqual(c.mock_calls, [call.IsOpen(), call.IsCameraDeviceRemoved(),
                                            call.IsCameraDeviceRemoved(), call.IsOpen()])

    def test_family_name_and_unreviewed_variant_rejected_even_if_they_match(self):
        for sku in ("ace 2", "a2A1920-160um", "a2A1920-160umPROx", None):
            c = basler()
            c.DeviceModelName.Value = sku
            with self.assertRaises(ValueError):
                read_basler(c, sku)
            self.assertEqual(c.mock_calls, [])

    def test_bad_inventory_fails_before_sdk_read(self):
        for serial in ("", None, 123456, "００１２３４５６", "00123456\n", "1" * 33):
            c, d = basler(), intel()
            with self.assertRaises(ValueError):
                read_basler(c, serial=serial)
            with self.assertRaises(ValueError):
                read_intel(d, serial=serial)
            self.assertEqual(c.mock_calls + d.mock_calls, [])

    def test_basler_blocks_missing_or_mismatched_data(self):
        for node, value in (("DeviceVendorName", "other"), ("DeviceModelName", "a2A1920-160umBAS"),
                            ("DeviceSerialNumber", "123456"), ("DeviceSerialNumber", None),
                            ("DeviceFirmwareVersion", ""), ("DeviceFirmwareVersion", "01\x00")):
            c = basler()
            getattr(c, node).Value = value
            with self.assertRaises(ProtocolError):
                read_basler(c)

    def test_basler_closed_removed_and_sdk_exceptions(self):
        for node, values in (("IsOpen", [False]), ("IsCameraDeviceRemoved", [True]),
                             ("IsCameraDeviceRemoved", [False, True]), ("IsOpen", [True, False]),
                             ("IsOpen", [RuntimeError("disconnected")])):
            c = basler()
            getattr(c, node).side_effect = values
            with self.assertRaises(ProtocolError):
                read_basler(c)

    def test_realsense_name_and_pid(self):
        for name in ("RealSense D435I", "Intel RealSense D435I"):
            d = intel()
            d.get_info.side_effect = [name, "0b3a", SERIAL, "5.15.1.1"]
            record = read_intel(d)
            self.assertEqual(datetime.fromisoformat(record.pop("host_read_utc")).tzinfo, timezone.utc)
            self.assertEqual(record, {"hall_id": "intel-realsense-d435i", "model": name,
                                      "product_id": "0B3A", "serial": SERIAL, "firmware": "5.15.1.1"})

    def test_realsense_check_support_before_reads(self):
        d = intel()
        read_intel(d)
        self.assertEqual(d.mock_calls, [call.supports(v) for v in vars(INFO).values()]
                         + [call.get_info(v) for v in vars(INFO).values()])
        for missing in vars(INFO).values():
            d = intel()
            d.supports.side_effect = lambda v: v is not missing
            with self.assertRaises(ProtocolError):
                read_intel(d)
            d.get_info.assert_not_called()

    def test_realsense_wrong_serial_sibling_or_invalid_firmware(self):
        for index, value in ((0, "RealSense D435"), (0, "RealSense D435IF"),
                             (1, "0B07"), (1, 0x0b3a), (1, "0B3A\n"), (2, "123456"),
                             (3, None), (3, "unknown"), (3, "5.15\n")):
            args = ["RealSense D435I", "0B3A", SERIAL, "5.15.1.1"]
            args[index] = value
            d = intel()
            d.get_info.side_effect = args
            with self.assertRaises(ProtocolError):
                read_intel(d)

    def test_never_reuses_the_previous_identity(self):
        d = intel()
        read_intel(d)
        d.get_info.side_effect = RuntimeError("unplugged")
        with self.assertRaises(ProtocolError):
            read_intel(d)
