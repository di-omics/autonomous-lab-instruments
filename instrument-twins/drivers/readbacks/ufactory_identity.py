"""One serial comparison via a host-owned UFACTORY XArmAPI connection."""

from datetime import datetime, timezone
import re
from typing import NamedTuple

from core import ProtocolError, TransportTimeout
from ._identifiers import identified


class Model(NamedTuple):
    axes: int
    device_type: int
    prefix: str


# Restricted to these reviewed SDK variants and serial formats.
MODELS = {
    "ufactory-lite-6": Model(6, 9, "LI"),
    "ufactory-ufactory-850": Model(6, 12, "FX"),
    "ufactory-xarm-5": Model(5, 5, "XF"),
    "ufactory-xarm-6": Model(6, 6, "XI"),
    "ufactory-xarm-7": Model(7, 7, "XS"),
}


def _check_handle(handle, model):
    if handle.connected is not True:
        raise ProtocolError("UFACTORY SDK handle is disconnected")
    axes, variant = handle.axis, handle.device_type
    if (type(axes) is not int or type(variant) is not int
            or (axes, variant) != (model.axes, model.device_type)):
        raise ProtocolError("wrong or unreviewed UFACTORY axis count or type")


def read_identity(handle, *, hall_id, host_confirmed_hall_id, expected_serial):
    """Verify one arm against the operator's label and return no serial data."""
    if not isinstance(hall_id, str) or hall_id not in MODELS or host_confirmed_hall_id != hall_id:
        raise ValueError("operator must confirm a supported UFACTORY arm")
    model = MODELS[hall_id]
    if (not identified(expected_serial)
            or not re.fullmatch(model.prefix + r"[A-Z0-9]{12}", expected_serial)
            or not re.search("[1-9]", expected_serial[2:])
            or len(set(expected_serial[2:])) == 1):
        raise ValueError("supply a supported model-specific arm serial from the label")
    try:
        _check_handle(handle, model)
        reply = handle.get_robot_sn()
        _check_handle(handle, model)
    except ProtocolError:
        raise
    except TimeoutError as exc:
        raise TransportTimeout("UFACTORY serial request timed out") from exc
    except Exception as exc:
        raise ProtocolError("UFACTORY serial request failed") from exc
    # The SDK can return a cached serial together with a nonzero error code.
    if (type(reply) is not tuple or len(reply) != 2
            or type(reply[0]) is not int or reply[0] != 0):
        raise ProtocolError("invalid UFACTORY serial reply or SDK error")
    if type(reply[1]) is not str or reply[1] != expected_serial:
        raise ProtocolError("UFACTORY arm serial mismatch")
    return {"hall_id": hall_id, "readback": "get_robot_sn", "axis": model.axes,
            "device_type": model.device_type, "identity_source": "serial_match",
            "serial_match": True, "hardware_verified": False,
            "host_read_utc": datetime.now(timezone.utc).isoformat()}
