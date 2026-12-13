"""Inspect TIFF identity tags only. No pixel data, scanner access or sample metadata."""

import re
from struct import unpack_from

from core import ProtocolError

TYPHOON = "cytiva-amersham-typhoon"
IBRIGHT = "thermo-fisher-scientific-ibright-fl1500"
MODELS = {TYPHOON: "Amersham Typhoon", IBRIGHT: "iBright"}
LIMIT = 64 * 1024 * 1024


def _directory(data):
    if type(data) is not bytes or not 14 <= len(data) <= LIMIT or data[:4] not in (b"II*\0", b"MM\0*"):
        raise ProtocolError("expected a bounded classic TIFF")
    order = "<" if data[:2] == b"II" else ">"
    start = unpack_from(order + "I", data, 4)[0]
    if not 8 <= start <= len(data) - 6:
        raise ProtocolError("invalid TIFF directory position")
    count = unpack_from(order + "H", data, start)[0]
    end = start + 2 + count * 12
    if not 1 <= count <= 256 or end + 4 > len(data) or data[end:end+4] != bytes(4):
        raise ProtocolError("expected one complete TIFF directory")
    fields = {}
    extents = [(start, end + 4)]
    for offset in range(start + 2, end, 12):
        tag, kind, length, pointer = unpack_from(order + "HHII", data, offset)
        width = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 7: 1}.get(kind)
        if tag in fields or not width or not length:
            raise ProtocolError("unsupported or duplicate TIFF field")
        size = width * length
        at = offset + 8 if size <= 4 else pointer
        if size > 4:
            if at < 8 or at + size > len(data):
                raise ProtocolError("invalid TIFF field extent")
            extents.append((at, at + size))
        fields[tag] = (kind, length, at)
    return fields, order, extents


def read_identity(data: bytes, *, hall_id, host_confirmed_hall_id):
    """iBright requires independent host confirmation of the FL1500 variant."""
    if (type(hall_id) is not str or hall_id not in MODELS
            or type(host_confirmed_hall_id) is not str or host_confirmed_hall_id != hall_id):
        raise ValueError("confirm the exact imager model")
    fields, order, extents = _directory(data)

    def numbers(tag):
        kind, length, at = fields.get(tag, (None, 0, 0))
        if kind not in (3, 4) or not 1 <= length <= 4096:
            raise ProtocolError("invalid TIFF integer field")
        return unpack_from(order + str(length) + ("H" if kind == 3 else "I"), data, at)

    def one(tag):
        values = numbers(tag)
        if len(values) != 1 or not values[0]:
            raise ProtocolError("expected a positive scalar TIFF tag")
        return values[0]

    def text(tag):
        kind, length, at = fields.get(tag, (None, 0, 0))
        if kind != 2 or not 2 <= length <= 256 or data[at + length - 1] != 0:
            raise ProtocolError("expected a terminated TIFF identity tag")
        return data[at:at + length - 1]

    width, height, bits = one(256), one(257), one(258)
    if bits not in (8, 16) or one(277) != 1:
        raise ProtocolError("unsupported TIFF layout")
    if 262 in fields and numbers(262) not in ((0,), (1,)):
        raise ProtocolError("expected grayscale TIFF photometric interpretation")
    starts, sizes = numbers(273), numbers(279)
    if len(starts) != len(sizes) or len(starts) != (height - 1) // one(278) + 1:
        raise ProtocolError("inconsistent TIFF strip count")
    if any(pos < 8 or not size or pos + size > len(data) for pos, size in zip(starts, sizes)):
        raise ProtocolError("invalid TIFF strip extent")
    # No strip may alias the directory, a tag payload or another strip.
    extents.extend((pos, pos + size) for pos, size in zip(starts, sizes))
    extents.sort()
    if any(b > c for (_, b), (c, _) in zip(extents, extents[1:])):
        raise ProtocolError("overlapping TIFF storage")
    if one(259) == 1 and sum(sizes) != width * height * (bits // 8):
        raise ProtocolError("inconsistent TIFF storage")
    software = text(305)
    if hall_id == TYPHOON:
        if (text(272).lower() != b"amersham typhoon" or one(33445) not in (2, 128)
                or not re.fullmatch(rb"amersham typhoon scanner control software \d+(\.\d+){3}", software.lower())):
            raise ProtocolError("expected Amersham Typhoon scanner metadata")
    elif software != b"iBright(TM) Imager" or 272 in fields or 33445 in fields:
        raise ProtocolError("expected the reviewed iBright family layout")
    return {"hall_id": hall_id, "family": MODELS[hall_id], "hardware_verified": False,
            "identity_source": "host" if hall_id == IBRIGHT else "export",
            "model_in_export": hall_id == TYPHOON}
