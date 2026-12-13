"""Offline, conditional model and serial checks on an FCS 3.1 metadata prefix."""

import re

from core import ProtocolError
from ._identifiers import identified
from .fcs_identity import _fields


# These are exact accepted labels, not a guarantee that exports include them.
MODELS = {
    "sony-biotechnology-id7000": ("ID7000",),
    "sony-biotechnology-ma900": ("MA900", "LE-MA900", "LE-MA900FP"),
    "sony-biotechnology-sh800s": ("SH800S",),
    "thermo-fisher-scientific-attune-cytpix": ("Attune CytPix Flow Cytometer",),
}
_LIMIT = 1024 * 1024


def _metadata(data):
    """Slice only the declared primary TEXT and reuse the strict FCS parser."""
    if type(data) is not bytes or len(data) < 58 or data[:10] != b"FCS3.1    ":
        raise ProtocolError("expected the fixed FCS 3.1 header")
    header = data[:58]
    offsets = header[10:18], header[18:26]
    if not all(re.fullmatch(rb" *[0-9]+", value) for value in offsets):
        raise ProtocolError("invalid primary TEXT offsets")
    start, end = map(int, offsets)
    if not (58 <= start <= _LIMIT and start <= end < len(data) and end - start < _LIMIT):
        raise ProtocolError("primary TEXT outside the supported metadata prefix")
    try:
        fields = _fields(header, data[start:end + 1])
    except ProtocolError:
        raise ProtocolError("invalid FCS 3.1 metadata") from None

    # A metadata prefix need not contain data. Still reject declarations
    # that contradict the header or point back into its primary TEXT.
    bounds = fields.get("$BEGINDATA"), fields.get("$ENDDATA")
    if bounds != (None, None):
        if not all(value and re.fullmatch("[0-9]{1,20}", value) for value in bounds):
            raise ProtocolError("invalid segment declarations")
        a, b = map(int, bounds)
        declared = int(header[26:34]), int(header[34:42])
        if ((a, b) != (0, 0) and not end < a <= b) or declared not in ((0, 0), (a, b)):
            raise ProtocolError("conflicting segment declarations")
    return fields


def read_identity(data, *, hall_id, host_confirmed_hall_id, expected_serial):
    """Compare exact model and independent serial. No serial or free text in receipts."""
    if (type(hall_id) is not str or hall_id not in MODELS
            or type(host_confirmed_hall_id) is not str or host_confirmed_hall_id != hall_id):
        raise ValueError("host must confirm the exact supported model")
    if type(expected_serial) is not str or not identified(expected_serial) or " " in expected_serial:
        raise ValueError("supply an independent unit serial")
    fields = _metadata(data)
    if fields.get("$CYT") not in MODELS[hall_id] or fields.get("$CYTSN") != expected_serial:
        raise ProtocolError("missing or mismatched model or serial in FCS metadata")
    return {"hall_id": hall_id, "format": "FCS3.1", "identity_source": "export",
            "serial_match": True, "hardware_verified": False}
