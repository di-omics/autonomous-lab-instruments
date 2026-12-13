"""Compare UFACTORY linear motor cache metadata with a prior host receipt.

No connection, active SDK getters, cache refresh, or settings access. Hardware
identity is host-attested. A matching cache cannot establish current state.
"""

from core import ProtocolError


MODELS = ("ufactory-xarm-linear-track-linear-motor",)


def _status_word(value):
    return type(value) is int and 0 <= value <= 65535


def read_identity(handle, *, hall_id, host_confirmed_hall_id, prior_status_reply):
    """Check the host's existing xarm.x3.XArm cache without invoking a method."""
    if (type(hall_id) is not str or hall_id not in MODELS
            or type(host_confirmed_hall_id) is not str or host_confirmed_hall_id != hall_id):
        raise ValueError("host must confirm the exact supported accessory")
    if (type(prior_status_reply) is not tuple or len(prior_status_reply) != 2
            or type(prior_status_reply[0]) is not int or prior_status_reply[0] != 0
            or not _status_word(prior_status_reply[1])):
        raise ValueError("supply the prior successful host status record")
    try:
        connected = handle.connected
        if connected is True:
            cached = handle.linear_motor_status
    except Exception:
        raise ProtocolError("linear motor SDK cache unavailable") from None
    if connected is not True:
        raise ProtocolError("existing SDK connection not confirmed")
    if type(cached) is not dict:
        raise ProtocolError("invalid linear motor cache")
    word = cached.get("status")
    if not _status_word(word) or word != prior_status_reply[1]:
        raise ProtocolError("invalid or inconsistent cached linear motor status")
    return {"hall_id": hall_id, "readback": "linear_motor_status", "identity_source": "host",
            "source": "sdk_cache", "cached_status": word, "freshness_verified": False,
            "hardware_verified": False}
