"""Read the model and application from a saved Cary 60 file. No SDK or instrument I/O."""

import re
from struct import unpack_from

from core import ProtocolError


MODELS = {"agilent-cary-60": "Cary 60"}
LIMIT = 8 * 1024 * 1024
_MAGIC = b"\x11Varian UV-VIS-NIR"
_SAMPLE = b"TContinuumStore"
_BASELINE = b"TBaselineStore"
_AUX = {b"TGraphStore", b"TReportStore", b"TDatabaseStore", b"TBaselineInfoStore"}
_APP = re.compile(rb"(Scan|Scanning Kinetics) Version (5\.[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,5})")


def _u32(data, offset, end):
    if offset + 4 > end:
        raise ProtocolError("truncated Cary length")
    return unpack_from("<I", data, offset)[0]


def _metadata(data, header, end, kind):
    if header + 1028 > end or _u32(data, header + 4, end) != 149:
        raise ProtocolError("unsupported Cary store header")
    points = _u32(data, header + 24, end)
    # Skip the whole coordinate array without decoding any sample values.
    pos = header + 1028 + points * 8
    if not points or pos >= end:
        raise ProtocolError("invalid Cary coordinate extent")

    fields = []
    while pos < end:
        size = _u32(data, pos, end)
        # The Scan 5.0 continuum examples end in a 100-byte opaque record.
        # Its size includes the size word, unlike a length-prefixed text.
        if size == 100 and end - pos == 100 and kind == _SAMPLE:
            break
        pos += 4
        if size > 4096 or pos + size > end or len(fields) >= 256:
            raise ProtocolError("invalid Cary metadata extent")
        fields.append(data[pos:pos + size])
        pos += size

    if (len(fields) < 9 or not fields[1].startswith(b"Collection Time:")
            or not fields[2].startswith(b"Operator Name") or fields[4].strip() != b"Parameter List :"):
        raise ProtocolError("unexpected Cary metadata layout")
    app = _APP.fullmatch(fields[3])
    if not app or sum(bool(_APP.fullmatch(f)) for f in fields) != 1:
        raise ProtocolError("unsupported or ambiguous Cary application")
    if fields.count(b"End Method Modifications") != 1:
        raise ProtocolError("incomplete Cary metadata")
    logs = [i for i, f in enumerate(fields) if re.fullmatch(rb"Method Log +:", f)]
    if len(logs) != 1 or not 6 < logs[0] < fields.index(b"End Method Modifications"):
        raise ProtocolError("invalid Cary parameter boundaries")
    # Reject alternative separators on a second declaration, even if the
    # canonical model line is present. Version is a distinct metadata field.
    declared = [f for f in fields[5:] if re.match(rb"^\s*Instrument\b(?!\s+Version\b)", f, re.I)]
    if declared != [b"  Instrument  Cary 60"] or fields[6] != declared[0]:
        raise ProtocolError("Cary model is missing, ambiguous or incompatible")
    return tuple(part.decode("ascii") for part in app.groups())


def read_identity(data: bytes, *, hall_id, host_confirmed_hall_id):
    """Require consistent Cary 60 declarations across every sample and baseline."""
    if (type(hall_id) is not str or hall_id not in MODELS
            or type(host_confirmed_hall_id) is not str or host_confirmed_hall_id != hall_id):
        raise ValueError("confirm the exact supported Cary model")
    if type(data) is not bytes or not 66 < len(data) <= LIMIT or not data.startswith(_MAGIC):
        raise ProtocolError("expected a bounded Cary binary export")
    pos, tail = 62, len(data) - 4
    stores = samples = 0
    application = None
    while pos < tail:
        stores += 1
        length = _u32(data, pos, tail)
        if stores > 512 or not 1 <= length <= 32:
            raise ProtocolError("invalid Cary store count or name length")
        kind = data[pos + 4:pos + 4 + length]
        end = pos + _u32(data, pos + 4 + length, tail)
        header = pos + 8 + length
        if not header < end <= tail:
            raise ProtocolError("invalid Cary store extent")
        if kind in (_SAMPLE, _BASELINE):
            current = _metadata(data, header, end, kind)
            if application is not None and application != current:
                raise ProtocolError("conflicting Cary software metadata")
            application = current
            samples += int(kind == _SAMPLE)
        elif kind not in _AUX:
            raise ProtocolError("unknown Cary store type")
        pos = end
    if pos != tail or not samples:
        raise ProtocolError("incomplete Cary store chain")
    return {"hall_id": hall_id, "model": MODELS[hall_id], "application": application[0],
            "software_version": application[1], "identity_source": "export", "hardware_verified": False}
