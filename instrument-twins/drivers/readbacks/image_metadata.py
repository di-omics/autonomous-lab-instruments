"""Read a selected image's identity and dimensions from an existing OME-XML export."""

import hashlib
import re
from datetime import datetime
from xml.etree import ElementTree as ET

from ._identifiers import identified
from core import ProtocolError


MODELS = {
    "zeiss-lightsheet-7": "Lightsheet 7",
    "zeiss-lattice-lightsheet-7": "Lattice Lightsheet 7",
}
_NS = "{http://www.openmicroscopy.org/Schemas/OME/2016-06}"
_TIME = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
                   r"(?:\.[0-9]{1,6})?(?:Z|[+-](?:(?:0[0-9]|1[0-3]):[0-5][0-9]|14:00))")


def _one(parent, tag, key=None):
    matches = [node for node in parent.findall(_NS + tag)
               if key is None or node.get("ID") == key]
    if len(matches) != 1:
        raise ProtocolError("missing or ambiguous OME " + tag)
    return matches[0]


def _timestamp(image):
    node = _one(image, "AcquisitionDate")
    value = (node.text or "").strip()
    if len(node) or not _TIME.fullmatch(value):
        raise ProtocolError("an explicit OME acquisition time and offset are required")
    # Python 3.9 fromisoformat accepts only 3 or 6 fractional digits.
    value = re.sub(r"\.([0-9]+)", lambda m: "." + m[1].ljust(6, "0"), value)
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ProtocolError("invalid OME acquisition date") from exc


def read_ome_metadata(payload, *, hall_id, expected_serial, image_id,
                      acquired_from, acquired_through):
    """Require the selected image to link to the specified model, unit and time window.

    Pass UTF-8 XML bytes, a local OME Image ID and two aware datetimes. This
    checks metadata declarations only. No pixel data or instrument is accessed.
    """
    if not isinstance(hall_id, str) or hall_id not in MODELS:
        raise ValueError("unsupported microscope")
    if not identified(expected_serial) or " " in expected_serial:
        raise ValueError("an independent unit serial is required")
    if not isinstance(image_id, str) or not re.fullmatch(r"Image:\S+", image_id):
        raise ValueError("supply the expected local Image ID")
    if (any(not isinstance(t, datetime) or t.utcoffset() is None
            for t in (acquired_from, acquired_through)) or acquired_from > acquired_through):
        raise ValueError("need an ordered, timezone-aware acquisition window")

    if not isinstance(payload, bytes) or not 0 < len(payload) <= 2 * 1024 * 1024:
        raise ProtocolError("supply at most 2 MiB of exported OME-XML bytes")
    try:
        text = payload.decode("utf-8-sig")
        if "\x00" in text or "<!DOCTYPE" in text or "<!ENTITY" in text:
            raise ProtocolError("unsupported XML encoding or declarations")
        root = ET.fromstring(text)
    except (UnicodeDecodeError, ET.ParseError) as exc:
        raise ProtocolError("invalid UTF-8 XML metadata") from exc
    if root.tag != _NS + "OME":
        raise ProtocolError("expected OME 2016-06")
    image = _one(root, "Image", image_id)
    ref = _one(image, "InstrumentRef").get("ID", "")
    if not re.fullmatch(r"Instrument:\S+", ref):
        raise ProtocolError("invalid local OME InstrumentRef")
    scope = _one(_one(root, "Instrument", ref), "Microscope")
    manufacturer = scope.get("Manufacturer", "").strip().casefold()
    model = scope.get("Model", "").strip().casefold()
    expected = MODELS[hall_id].casefold()
    if (manufacturer not in {"zeiss", "carl zeiss", "carl zeiss microscopy gmbh"}
            or model not in {expected, "zeiss " + expected}
            or scope.get("SerialNumber") != expected_serial):
        raise ProtocolError("OME microscope identity does not match the expected unit")

    acquired = _timestamp(image)
    if not acquired_from <= acquired <= acquired_through:
        raise ProtocolError("image outside acquisition window")
    pixels = _one(image, "Pixels")
    order = pixels.get("DimensionOrder", "")
    if order not in {"XYZCT", "XYZTC", "XYCTZ", "XYCZT", "XYTCZ", "XYTZC"}:
        raise ProtocolError("invalid OME dimension order")
    sizes = {}
    for axis in "XYZCT":
        value = pixels.get("Size" + axis, "")
        if not re.fullmatch("[1-9][0-9]{0,9}", value) or int(value) > 2147483647:
            raise ProtocolError("invalid OME Size" + axis)
        sizes[axis] = int(value)
    return {"hall_id": hall_id, "image_id": image_id, "instrument_ref": ref,
            "acquired_at": acquired.isoformat(), "dimension_order": order, "sizes": sizes,
            "metadata_sha256": hashlib.sha256(payload).hexdigest()}
