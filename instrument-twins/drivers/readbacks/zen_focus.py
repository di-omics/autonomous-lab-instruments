"""Compare a single reported focus coordinate on a host-selected ZEN bridge."""

from math import isfinite

from core import ProtocolError, TransportTimeout
from .device_metadata import Route

HALL = "zeiss-lattice-lightsheet-7"
SOURCE = "https://github.com/zeiss-microscopy/OAD/blob/425157f60a68ef756a44fd950e3bfb16811309ab/Scripts/Hardware_and_Acquisition/lls7/LLS7_VolumeStacking_v2.6.3.py#L373"


def _valid(value):
    # Require a finite native numeric scalar in the exact representation held by the host.
    return ((type(value) is int and abs(value) < 2**53)
            or (type(value) is float and isfinite(value)))


def read_focus(zen, *, hall_id, host_confirmed_hall_id, expected_position, exclusive_session):
    """Compare one native position with a simultaneous, independently supplied display reading."""
    if (type(hall_id) is not str or hall_id != HALL or type(host_confirmed_hall_id) is not str
            or host_confirmed_hall_id != HALL or exclusive_session is not True or not _valid(expected_position)):
        raise ValueError("confirm Lattice Lightsheet 7, exclusive ZEN session and native position")
    try:
        value = zen.Devices.Focus.ActualPosition
    except (TimeoutError, TransportTimeout):
        raise TransportTimeout("ZEN focus read timed out") from None
    except Exception:
        raise ProtocolError("ZEN focus report unavailable") from None
    if not _valid(value) or type(value) is not type(expected_position) or value != expected_position:
        raise ProtocolError("unconfirmed ZEN focus coordinate")
    return dict(hall_id=HALL, identity_source="host", position_match=True,
                hardware_verified=False, freshness_verified=False)


ROUTES = {
    HALL: Route("sdk_readback", read_focus,
                "Lattice Lightsheet 7 only. Compare the reported ZEN OAD focus position with a host reference.",
                SOURCE, "Verify LLS7 identity, installed ZEN bridge, display precision, native units and freshness."),
}
