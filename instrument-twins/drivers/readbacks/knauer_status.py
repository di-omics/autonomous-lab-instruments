"""One AS 6.1L Flowchem status comparison using a pinned gateway."""

import re

from ._host_json import read_status_word
from ._identifiers import identified
from .device_metadata import Route
from core import ProtocolError

AS61 = "knauer-azura-as-6-1l"
_SOURCE = ("https://github.com/automatedchemistry/flowchem/blob/"
           "17f2bdea0b5e09456ceb006c3551dac5c3956c1e/src/flowchem/devices/knauer/"
           "knauer_autosampler_component.py#L197-L204")
_STATES = frozenset({"IDLE", "NEEDLE_RUNNING"})


def compare_status(client, *, hall_id, host_confirmed_hall_id, root, device_name, expected_status):
    """Compare with a separate observation. Never treat a returned string as permission to act."""
    if (type(hall_id) is not str or hall_id != AS61 or type(host_confirmed_hall_id) is not str
            or host_confirmed_hall_id != AS61 or type(device_name) is not str or not identified(device_name)
            or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,62}", device_name)
            or type(expected_status) is not str or expected_status not in _STATES):
        raise ValueError("confirm AS 6.1L, the Flowchem alias and the independent reference status")
    observed = read_status_word(client, root, device_name + "/gantry3D/status")
    if observed != expected_status:
        raise ProtocolError("unrecognized or mismatched Flowchem status")
    return dict(hall_id=AS61, identity_source="host", hardware_verified=False,
                reported_state=observed, status_match=True)


ROUTES = {
    AS61: Route("sdk_readback", compare_status,
                "KNAUER AS 6.1L only. Compare one Flowchem status word through a host-confirmed gateway.",
                _SOURCE, "Verify model, alias, installed server version, status vocabulary and independent display."),
}
