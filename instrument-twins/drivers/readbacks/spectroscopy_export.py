"""Identity fields only from saved diffraction and calorimetry headers."""

import re
from xml.etree import ElementTree

from core import ProtocolError


D8 = "bruker-d8-advance"
VP = "malvern-panalytical-microcal-vp-itc"
ITC = "malvern-panalytical-microcal-itc200"
MODELS = {D8: "D8 ADVANCE", VP: "MicroCal VP-ITC", ITC: "MicroCal iTC200"}
LIMIT = 64 * 1024
_UNIT = {D8: r"[0-9]{6}", VP: r"VPITC[0-9]{2}\.[0-9]{2}\.[0-9]{3}",
         ITC: r"ITC200_[0-9]{2}\.[0-9]{2}\.[0-9]{3}"}


def _require(condition):
    if not condition:
        raise ProtocolError("incomplete, ambiguous or mismatched instrument header")


def _microcal(data, key, serial):
    # The caller supplies only the header, including the first block marker.
    _require(re.fullmatch(rb"[\x20-\x7e\r\n\t]+", data))
    lines = data.replace(b"\r\n", b"\n").removesuffix(b"\n").split(b"\n")
    count, writer = (16, b"VPViewer2000") if key == VP else (17, b"ITC200")
    _require(len(lines) >= count + 3 and lines[0] == b"$ITC" and lines[-1] == b"@0")
    prefix, block = lines[1:-count-1], lines[-count-1:-1]
    # Treat preceding fields and numeric lines as opaque. Disallow extra identity lines.
    _require(prefix[0].startswith(b"$") and any(line.startswith(b"?") for line in prefix))
    _require(all(b"%" not in line and b"\r" not in line and not line.startswith((b"$ITC", b"@"))
                 for line in prefix))
    _require(block[0] == b"% " + serial.encode("ascii"))
    _require(all(re.fullmatch(rb"%[ 0-9,.\-+Ee]+", line) for line in block[1:-1]))
    _require(re.fullmatch(b"% " + writer + rb" Ver: 1\.[0-9]{1,2}\.[0-9]{1,2}", block[-1]))


def _bruker(data, serial):
    # Accept a single UTF-8 metadata member. Never open an archive, link or raw data.
    try:
        text = data.decode("utf-8-sig")
        _require("<!" not in text and "\x00" not in text)
        if text.startswith("<?xml"):
            declaration = text.partition("?>")[0]
            encoding = re.search(r"""encoding\s*=\s*['"]([^'"]+)['"]""", declaration, flags=re.ASCII)
            _require(encoding is None or encoding[1].lower() == "utf-8")
        root = ElementTree.fromstring(text)
    except (UnicodeError, ElementTree.ParseError, ValueError):
        raise ProtocolError("unreadable instrument metadata") from None
    _require(root.tag == "DataContainer")
    fields = ("InstrumentName", "SerialNo", "BootDevType", "DeviceType", "DeviceTypeDesc")
    path = ("DataContainer", "ExperimentInfo", "InstrumentDescription") + fields
    tags = {name.lower(): name for name in path}
    seen = set()
    for node in root.iter():
        local = node.tag.split("}")[-1].lower()
        if local in tags:
            _require(node.tag == tags[local] and local not in seen)
            seen.add(local)
        _require(not any(k.split("}")[-1].lower() in tags for k in node.attrib))
    model = root.find("ExperimentInfo/InstrumentDescription")
    _require(model is not None)
    for name in fields:
        node = model.find(name)
        _require(node is not None and not len(node) and not node.attrib)
    _require(model.findtext("SerialNo") == serial)
    _require(model.findtext("BootDevType") == model.findtext("DeviceType") == "A25")
    _require(model.findtext("DeviceTypeDesc") == "Bruker AXS D8 with DAVINCI Diffractometer")
    _require(re.fullmatch(r"(?:XRD Platform )?D8 Advance", model.findtext("InstrumentName"),
                          flags=re.ASCII | re.IGNORECASE))


def read_identity(data, *, hall_id, host_confirmed_hall_id, expected_serial):
    """Compare a host-confirmed model and independent unit code with archived metadata."""
    if (type(hall_id) is not str or hall_id not in MODELS
            or type(host_confirmed_hall_id) is not str or host_confirmed_hall_id != hall_id):
        raise ValueError("independent catalog model confirmation is required")
    if (type(expected_serial) is not str or not re.fullmatch(_UNIT[hall_id], expected_serial)
            or not re.search("[1-9]", expected_serial[-6:] if hall_id == D8 else expected_serial[-9:])):
        raise ValueError("independent unit identifier is required")
    _require(type(data) is bytes and 0 < len(data) <= LIMIT)
    if hall_id == D8:
        _bruker(data, expected_serial)
    else:
        _microcal(data, hall_id, expected_serial)
    return {"hall_id": hall_id, "identity_source": "host", "serial_match": True,
            "format": "BRML metadata XML" if hall_id == D8 else "MicroCal ITC header",
            "hardware_verified": False}
