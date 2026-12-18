"""One fixed CFX Maestro status read on an exclusive, already registered .NET client.

No registration, connection changes, polling loop, instrument control or retries.
Only the host may associate the observed base and block with a Hall entry.
"""

import re
from xml.etree import ElementTree as ET

from core import ProtocolError, TransportTimeout
from ._identifiers import identified
from .device_metadata import Route

_MODELS = {"bio-rad-cfx-opus-384": "CFX Opus 384", "bio-rad-cfx384-touch": "CFX384 Touch"}
_SATELLITE = "bio-rad-s1000"
_NS = "http://schemas.bio-rad.com/LSG/GXD/CfxComSchema.xsd"
_PREFIX = "{" + _NS + "}"
_PARTS = ("PXA270", "FX2", "HC12", "LID")
_STATES = frozenset({"Idle", "Paused", "Running", "Infinite Hold", "Synchronizing", "Calibrating",
                     "Lid Open", "Initializing", "Waiting Manual Start", "Processing", "Preserving", "Local Run"})
_HEADER = {"CFXManagerVersion", "User", "RegistrationID", "BlockArray"}
_BODY = {"SerialNumber", "Status", "Step", "Steps", "Cycle", "Cycles", "SampleVolume",
         "LidTemperature", "BlockTemperature", "EstimatedRemainingRunTime", "NickName",
         "Description", "Rows", "Columns", "Letter", "Dual", "RealTime", "Manufacturer",
         "Simulated", "RipFolder", "MotorizedLidPosition", "BlockID", "ShippingScrewInstalled",
         "SerialNumbers", "FirmwareVersions"}
_SOURCE = "https://www.bio-rad.com/sites/default/files/2021-12/10000132623.pdf#page=29"


def _token(value):
    return (type(value) is str and identified(value) and value.strip("0.-{}")
            and re.fullmatch(r"[a-zA-Z0-9_.{}-]+", value))


def _version(value):
    return bool(_token(value) and len(value) <= 24 and any(c.isdigit() for c in value))


def _open(client):
    try:
        return (isinstance(client, type) and client.__module__ == "BioRad.Example_Client"
                and client.__name__ == "CFXManagerClient" and client.IsConnected() is True
                and callable(client.SendServiceRequest))
    except Exception:
        return False


def _fields(node, allowed):
    if node.attrib or (node.text or "").strip():
        raise ValueError
    out = {}
    for child in node:
        name = child.tag[len(_PREFIX):]
        if (not child.tag.startswith(_PREFIX) or name not in allowed or name in out
                or (child.tail or "").strip() or child.attrib):
            raise ValueError
        out[name] = child
    return out


def _scalar(items, name):
    child = items[name]
    if len(child) or child.attrib or not child.text:
        raise ValueError
    return child.text


def _status(raw, registration_id, software, base, block, firmware, companion):
    # S1000 requires exactly one host-confirmed companion. A standalone CFX
    # session must have exactly one block. Never select a unit by array order.
    if type(raw) is not str or not 0 < len(raw) <= 65536 or "<!" in raw or "\x00" in raw:
        raise ValueError
    root = ET.fromstring(raw)
    if root.tag != _PREFIX + "Blocks":
        raise ValueError
    for node in root.iter():
        if not node.tag.startswith(_PREFIX) or node.tag == _PREFIX + "ErrorArray":
            raise ValueError
    blocks = root.findall(_PREFIX + "BlockArray")
    if len(blocks) != (2 if companion else 1):
        raise ValueError
    for child in blocks:
        if (child.tail or "").strip():
            raise ValueError
        root.remove(child)
    reply = _fields(root, _HEADER - {"BlockArray"})
    if (_scalar(reply, "RegistrationID") != registration_id
            or _scalar(reply, "CFXManagerVersion") != software):
        raise ValueError
    units = [_fields(b, _BODY) for b in blocks]
    # Validate the whole registered pair, even if the first unit matches.
    if companion:
        extra_base, extra_block, extra_version = companion
        by_id = {_scalar(row, "SerialNumber"): row for row in units}
        if set(by_id) != {base, extra_base}:
            raise ValueError
        _block_status(by_id[extra_base], extra_base, extra_block, extra_version, realtime=True)
        return _block_status(by_id[base], base, block, firmware, realtime=False)
    return _block_status(units[0], base, block, firmware, realtime=True)


def _block_status(unit, base, block, firmware, *, realtime):
    serials = _fields(unit["SerialNumbers"], {"Base", "Block", "Shuttle", "OpticalHead"})
    versions = _fields(unit["FirmwareVersions"], set(_PARTS))
    state = _scalar(unit, "Status")
    if (_scalar(unit, "SerialNumber") != base or _scalar(serials, "Base") != base
            or _scalar(serials, "Block") != block
            or (_scalar(unit, "Rows"), _scalar(unit, "Columns")) != ("16", "24")
            or _scalar(unit, "RealTime") != ("true" if realtime else "false")
            or _scalar(unit, "Dual") != "false"
            or _scalar(unit, "Simulated") != "false" or state not in _STATES
            or tuple(_scalar(versions, part) for part in _PARTS) != firmware):
        raise ValueError
    return state


def read_status(client, *, hall_id, host_confirmed_hall_id, exclusive_session, registration_id,
                expected_software, expected_base, expected_block, expected_firmware,
                companion=None):
    """Compare the CFX base, block and four component revisions. Return no serials or session ID."""
    if type(hall_id) is str and hall_id == _SATELLITE:
        if (type(companion) is not tuple or len(companion) != 3
                or not all(_token(v) for v in (*companion[:2], expected_base, expected_block))
                or len({companion[0], companion[1], expected_base, expected_block}) != 4
                or type(companion[2]) is not tuple or len(companion[2]) != len(_PARTS)
                or not all(_version(v) for v in companion[2])):
            raise ValueError("confirm both S1000 and companion labels and revisions")
    elif type(hall_id) is not str or hall_id not in _MODELS or companion is not None:
        raise ValueError("require an approved single CFX system")
    if (type(host_confirmed_hall_id) is not str
            or hall_id != host_confirmed_hall_id or exclusive_session is not True
            or not all(_token(s) for s in (registration_id, expected_base, expected_block))
            or expected_base == expected_block or not _version(expected_software)
            or type(expected_firmware) is not tuple or len(expected_firmware) != len(_PARTS)
            or not all(_version(v) for v in expected_firmware) or not _open(client)):
        raise ValueError("confirm the exclusive Maestro session, model, unit pair and versions")
    # Only this parameterless status query. The registration token cannot contain markup.
    request = (f'<Message xmlns="{_NS}"><RegistrationID>{registration_id}</RegistrationID>'
               '<QueryBlocks /></Message>')
    try:
        response = client.SendServiceRequest(request)
        state = _status(response, registration_id, expected_software, expected_base, expected_block,
                        expected_firmware, companion)
        if not _open(client):
            raise ValueError
    except (TransportTimeout, TimeoutError):
        raise TransportTimeout("CFX status timeout") from None
    except Exception:
        raise ProtocolError("CFX status unavailable or outside the pinned unit profile") from None
    return dict(hall_id=hall_id, hardware_verified=False, identity_source="host_and_reply",
                serial_pair_match=True, status=state, software_version=expected_software,
                firmware="|".join(expected_firmware))


ROUTES = {
    key: Route("sdk_readback", read_status,
               f"{label}. Compare one host-mapped Maestro base, block, status and software and firmware pins.",
               _SOURCE, "Check the installed Maestro schema and client. Verify base and block serials, "
               "384 geometry, host mapping, software and all four firmware fields independently.")
    for key, label in _MODELS.items()
}

ROUTES[_SATELLITE] = Route(
    "sdk_readback", read_status,
    "S1000 reported status only. Require a host-mapped non-real-time 384 block and one approved "
    "C1000 Touch companion with a real-time 384 block in the same CFX Maestro response.",
    _SOURCE, "Confirm the installed Suite supports this two-block projection. Verify the physical topology, "
    "both pairings and component versions independently. No standalone S1000 support.")
