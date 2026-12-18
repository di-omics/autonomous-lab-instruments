"""A conditional descriptor match on an existing, independently identified SevenExcellence."""
import re

from core import ProtocolError
from ._identifiers import identified
from ._usb_descriptors import bound
from .device_metadata import Route
from .sevenexcellence import HALL_ID

SOURCE = ("https://github.com/JeroenvO/mt-sevenexcellence-python/blob/"
          "75684d2cf82beec66f4e71cdbad3628114f2c201/db_mt7.py#L1-L3")


def read_meter(device, *, hall_id, host_confirmed_hall_id, expected_bus, expected_address,
               expected_serial, expected_language, expected_release, descriptor_profile_confirmed):
    """Compare a host-pinned USB release and serial using two standard IN descriptors."""
    if (type(hall_id) is not str or hall_id != HALL_ID
            or type(host_confirmed_hall_id) is not str or host_confirmed_hall_id != HALL_ID
            or descriptor_profile_confirmed is not True
            or type(expected_language) is not int or not 1 <= expected_language < 65535
            or type(expected_release) is not str or not re.fullmatch("[0-9]{4}", expected_release)
            or expected_release == "0000" or type(expected_serial) is not str
            or not identified(expected_serial) or len(expected_serial) > 126 or not expected_serial.strip("0")):
        raise ValueError("confirm model, descriptor support, language, unit serial and USB release independently")

    with bound(device, expected_bus, expected_address, (0x0EB8, 0xEA02)) as descriptor:
        index = getattr(device, "iSerialNumber", None)
        version = int(expected_release, 16)  # Four packed BCD digits in bcdDevice.
        if (type(index) is not int or not 1 <= index <= 255 or type(getattr(device, "bcdDevice", None)) is not int
                or device.bcdDevice != version):
            raise ValueError("unconfirmed USB revision or no serial descriptor")
        raw = descriptor()
        if (int.from_bytes(raw[12:14], "little") != version or raw[16] != index or raw[17] == 0
                or raw[7] not in (8, 16, 32, 64) or raw[16] in (raw[14], raw[15])
                or device.iSerialNumber != index or device.bcdDevice != version):
            raise ProtocolError("different USB release or serial reference")
        serial = descriptor(index, expected_language)
        if (serial[2:] != expected_serial.encode("utf-16-le") or device.iSerialNumber != index
                or device.bcdDevice != version):
            raise ProtocolError("meter descriptor mismatch")
        return dict(hall_id=HALL_ID, hardware_verified=False, identity_source="host_and_usb",
                    serial_match=True, device_version=expected_release, version_kind="usb_bcdDevice")


ROUTES = {
    HALL_ID: Route("sdk_readback", read_meter,
                   "Conditional SevenExcellence USB serial and descriptor revision. Host confirms S470, "
                   "family USB IDs and availability of a unit-matched serial string. No measurement.",
                   SOURCE, "Verify this unit exposes the reviewed USB IDs, release, language and serial "
                   "independently. The USB release is distinct from instrument firmware."),
}
