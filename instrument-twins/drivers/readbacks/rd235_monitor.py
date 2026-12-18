"""Compare a fictional label on a receive-only mirror of the RD235 side reader."""

import re
from time import monotonic

from core import ProtocolError
from .device_metadata import Route
from ._serial_mirrors import MirrorPair

MODEL = "micronic-rd235"
_SOURCE = ("https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/"
           "pylabrobot/micronic/code_reader/driver.py#L119-L186")


class SideReader:
    """Two receive-only channels on one preselected, isolated diagnostic window."""

    def __init__(self, outgoing_copy, incoming_copy, *, host_confirmed_hall_id,
                 expected_ports, isolated_pair, single_test_window):
        if (type(host_confirmed_hall_id) is not str or host_confirmed_hall_id != MODEL
                or single_test_window is not True):
            raise ValueError("confirm one diagnostic window on the RD235 side reader")
        self._tap = MirrorPair(outgoing_copy, incoming_copy, expected_ports=expected_ports,
                               isolated_pair=isolated_pair, shape=(9600, 7, "E", 1))


def compare_label(reader, *, hall_id, expected_test_label):
    """The host supplies a separate single-use test label, never a real rack record."""
    if (type(reader) is not SideReader or type(hall_id) is not str or hall_id != MODEL
            or type(expected_test_label) is not str or not re.fullmatch("[0-9]{10}", expected_test_label)
            or len(set(expected_test_label)) < 2):
        raise ValueError("need a bound RD235 and a nonconstant ten-digit test label")
    # Observe an existing exchange. Neither stream has to implement write().
    frame = reader._tap.observe(b"<t>\r\n", 11, monotonic)
    if frame != expected_test_label.encode("ascii") + b"\r":
        raise ProtocolError("missing or different RD235 side label")
    return dict(hall_id=MODEL, test_label_match=True, identity_source="host", hardware_verified=False,
                component="side_reader", freshness_verified=False)


ROUTES = {
    MODEL: Route("serial_readback", compare_label,
                 "RD235 side reader only. Passively compare one ten-digit test label. No scan or image acquisition.",
                 _SOURCE, "Confirm the exact reader and isolated mirror pairing, line format, single-use test label "
                 "and correspondence to the observed event independently."),
}
