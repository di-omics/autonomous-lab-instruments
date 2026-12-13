"""Conditional provenance check for existing Sartorius Octet FRD XML exports."""

import re
from uuid import UUID
from xml.parsers import expat

from core import ProtocolError
from ._identifiers import identified


MODELS = {"sartorius-octet-" + suffix.lower(): "Octet " + suffix
          for suffix in ("R2", "R4", "R8", "R8e", "RH16", "RH96")}
LIMIT = 4 * 1024 * 1024
_FIELDS = {"InstrumentType", "InstrumentSerial", "RunID", "RTDVersion"}
_INFO = ["ExperimentResults", "ExperimentInfo"]


def _reject(*args):
    raise ProtocolError("unsupported FRD XML structure")


def _identity(data):
    """Parse well-formed XML while retaining just four direct scalar metadata values."""
    if type(data) is not bytes or not 1 <= len(data) <= LIMIT or b"\x00" in data:
        raise ProtocolError("expected a bounded UTF-8 FRD document")
    stack, values = [], {}
    count = 0
    seen = False

    def start(name, attrs):
        nonlocal count, seen
        count += 1
        if count > 50000 or len(stack) >= 32 or ":" in name or "|" in name:
            _reject()
        if not stack and name != _INFO[0] or stack and stack[-1] in _FIELDS:
            _reject()
        if name == _INFO[1]:
            if stack != _INFO[:1] or seen:
                _reject()
            seen = True
        if name in _FIELDS:
            if stack != _INFO or name in values or attrs:
                _reject()
            values[name] = ""
        stack.append(name)

    def text(value):
        if stack and stack[-1] in _FIELDS:
            key = stack[-1]
            if len(values[key]) + len(value) > 128:
                _reject()
            values[key] += value

    parser = expat.ParserCreate(encoding="UTF-8", namespace_separator="|")
    parser.StartDoctypeDeclHandler = _reject
    parser.StartNamespaceDeclHandler = _reject
    parser.ProcessingInstructionHandler = _reject
    parser.CommentHandler = _reject
    parser.StartElementHandler = start
    parser.EndElementHandler = lambda name: stack.pop()
    parser.CharacterDataHandler = text
    try:
        parser.Parse(data, True)
    except (expat.ExpatError, LookupError, ValueError):
        raise ProtocolError("invalid FRD document") from None
    if values.keys() != _FIELDS or not re.fullmatch(r"[0-9]{1,3}\.[0-9]{1,3}", values["RTDVersion"]):
        raise ProtocolError("missing or malformed FRD identity header")
    return values


def read_identity(data: bytes, *, hall_id, host_confirmed_hall_id, expected_type,
                  expected_serial, expected_run_id):
    """Require the host to supply its exact instrument type token and independent record."""
    if (type(hall_id) is not str or hall_id not in MODELS or type(host_confirmed_hall_id) is not str
            or host_confirmed_hall_id != hall_id):
        raise ValueError("confirm the exact Octet model")
    model = MODELS[hall_id]
    if (not identified(expected_type) or expected_type not in (model, model.replace(" ", ""))
            or not identified(expected_serial) or not expected_serial.strip("0- ")):
        raise ValueError("supply the reference Octet type label and serial")
    if (type(expected_run_id) is not str or
            not re.fullmatch(r"[0-9A-Fa-f]{8}(?:-[0-9A-Fa-f]{4}){3}-[0-9A-Fa-f]{12}", expected_run_id)
            or UUID(expected_run_id).int in (0, (1 << 128) - 1)):
        raise ValueError("supply an independent run UUID")

    values = _identity(data)
    if (values["InstrumentType"] != expected_type or values["InstrumentSerial"] != expected_serial
            or values["RunID"] != expected_run_id):
        raise ProtocolError("FRD identity differs from the host record")
    return {"hall_id": hall_id, "identity_source": "host_and_export", "hardware_verified": False,
            "format": "Octet FRD XML", "rtd_version": values["RTDVersion"], "type_match": True,
            "serial_match": True, "run_id_match": True}
