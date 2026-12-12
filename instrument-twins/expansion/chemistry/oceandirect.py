"""One OceanDirect spectrum from an existing SDK device handle.

The caller owns device selection, configuration, trigger mode and lifetime.
Method names follow Ocean Optics' OceanDirect High Speed Averaging technical
note (rev 2.2, pp. 13-16). The output retains native pixel order.
"""

import math
from numbers import Real


def read_pixel_spectrum(device, *, expected_serial, expected_pixels):
    """Acquire one formatted pixel array for the operator's identified unit.

    The installed OceanDirect Python SDK supplies the already opened device.
    An SDK or transport exception propagates to the caller without a retry.
    """
    if not isinstance(expected_serial, str) or not expected_serial.strip():
        raise ValueError("Provide the instrument serial number")
    if type(expected_pixels) is not int or expected_pixels <= 0:
        raise ValueError("Provide the expected pixel count for this configuration")
    serial = device.get_serial_number()
    if serial != expected_serial:
        raise ValueError("Device serial number does not match the requested instrument")
    values = device.get_formatted_spectrum()
    if values is None or len(values) != expected_pixels:
        raise ValueError("Incomplete or unexpected pixel count in spectrum")
    intensities = []
    for value in values:
        if isinstance(value, bool) or not isinstance(value, Real) or not math.isfinite(value):
            raise ValueError("Non-numeric or non-finite spectrum intensity")
        intensities.append(float(value))
    return {"serial_number": serial, "intensity_by_pixel": intensities}
