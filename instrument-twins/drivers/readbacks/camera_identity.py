"""Read-only camera identity via caller-owned SDK handles. See notes/camera_identity.md."""

from datetime import datetime, timezone
import re

from core import ProtocolError


# The hall's ace 2 entry is a family. Only these reviewed models are in scope.
ACE2_MODELS = frozenset((
    "a2A1920-160umBAS", "a2A1920-160umPRO",
    "a2A1920-160ucBAS", "a2A1920-160ucPRO",
))


def _expected(serial):
    # Site inventory tokens are strings. Never drop leading zeros or strip whitespace.
    if not isinstance(serial, str) or not re.fullmatch(r"[0-9]{1,32}", serial):
        raise ValueError("expected a numeric serial string from the camera label")


def _record(hall_id, model, serial, expected_serial, firmware):
    if not isinstance(serial, str) or serial != expected_serial:
        raise ProtocolError("camera serial does not match the selected unit")
    if (not isinstance(firmware, str) or not 1 <= len(firmware) <= 128
            or not firmware.isascii() or not firmware.isprintable()
            or firmware.strip() != firmware or not any(c.isdigit() for c in firmware)):
        raise ProtocolError("unusable camera firmware identifier")
    return {"hall_id": hall_id, "model": model, "serial": serial, "firmware": firmware,
            "host_read_utc": datetime.now(timezone.utc).isoformat()}


def read_basler_ace2(camera, *, expected_model, expected_serial):
    """Read identity nodes on an already open pypylon InstantCamera."""
    _expected(expected_serial)
    if not isinstance(expected_model, str) or expected_model not in ACE2_MODELS:
        raise ValueError("expected a reviewed ace 2 SKU")
    try:
        if camera.IsOpen() is not True or camera.IsCameraDeviceRemoved() is not False:
            raise ProtocolError("Basler camera unavailable")
        vendor = camera.DeviceVendorName.Value
        model = camera.DeviceModelName.Value
        serial = camera.DeviceSerialNumber.Value
        firmware = camera.DeviceFirmwareVersion.Value
        if camera.IsCameraDeviceRemoved() is not False or camera.IsOpen() is not True:
            raise ProtocolError("Basler camera lost during identity read")
    except ProtocolError:
        raise
    except Exception as exc:
        raise ProtocolError("Basler identity read failed") from exc
    if vendor != "Basler" or model != expected_model:
        raise ProtocolError("wrong Basler vendor or model")
    return _record("basler-ace-2", model, serial, expected_serial, firmware)


def read_realsense_d435i(device, *, camera_info, expected_serial):
    """Read a pyrealsense2 device with its pyrealsense2.camera_info enum."""
    _expected(expected_serial)
    try:
        fields = (camera_info.name, camera_info.product_id, camera_info.serial_number,
                  camera_info.firmware_version)
        if not all(device.supports(field) is True for field in fields):
            raise ProtocolError("incomplete RealSense identity support")
        name, pid, serial, firmware = (device.get_info(field) for field in fields)
    except ProtocolError:
        raise
    except Exception as exc:
        raise ProtocolError("RealSense identity read failed") from exc
    # Filtered variants can share the PID, so require both the name and PID.
    if (not isinstance(name, str) or name not in ("RealSense D435I", "Intel RealSense D435I")
            or not isinstance(pid, str) or pid.upper() != "0B3A"):
        raise ProtocolError("expected RealSense D435i name and product ID")
    return {**_record("intel-realsense-d435i", name, serial, expected_serial, firmware),
            "product_id": pid.upper()}
