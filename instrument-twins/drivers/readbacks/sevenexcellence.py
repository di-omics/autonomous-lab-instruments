"""Decode one previously captured SevenExcellence result. No USB or network I/O."""

import hashlib
import re
from datetime import datetime
from xml.etree import ElementTree as ET

from core import ProtocolError


HALL_ID = "mettler-toledo-sevenexcellence-s470"
_GROUPS = {"MeasType1": ("ph", "ResultPh"), "MeasType2": ("orp", "ResultPh"),
           "MeasType3": ("conductivity", "ResultCnd")}
_NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]{1,3})?")


def _one(parent, name):
    matches = parent.findall(name)
    if len(matches) != 1:
        raise ProtocolError(f"missing or ambiguous SevenExcellence {name}")
    return matches[0]


def _field(parent, name):
    node = _one(parent, name)
    if len(node) or not node.text or not node.text.strip():
        raise ProtocolError(f"expected a single SevenExcellence {name} value")
    return node.text.strip()


def _numeric_text(parent, name):
    # Preserve the meter's decimal representation without float rounding.
    value = _field(parent, name)
    if len(value) > 64 or not _NUMBER.fullmatch(value):
        raise ProtocolError(f"invalid SevenExcellence {name}")
    return value


def read_result(payload, *, hall_id, host_confirmed_hall_id, expected_group, expected_local_time):
    """Check one complete XML capture against a host's group ID and local clock entry."""
    if hall_id != HALL_ID or host_confirmed_hall_id != HALL_ID:
        raise ValueError("the operator must confirm the S470 and its compatible export")
    if (not isinstance(expected_group, str) or len(expected_group) > 128
            or not re.fullmatch(r"MeasType[123](?::[!-~]+)?", expected_group)):
        raise ValueError("supply the complete expected SevenExcellence measurement group")
    if (not isinstance(expected_local_time, datetime) or expected_local_time.tzinfo is not None
            or expected_local_time.microsecond or expected_local_time.fold):
        raise ValueError("supply an unambiguous local clock reading at whole-second precision")
    if not isinstance(payload, bytes) or not 0 < len(payload) <= 65536:
        raise ProtocolError("expected one XML capture of at most 64 KiB")
    try:
        text = payload.decode("utf-8-sig")
        if "\x00" in text or "<!DOCTYPE" in text or "<!ENTITY" in text:
            raise ProtocolError("unsupported XML declarations or encoding")
        root = ET.fromstring(text)
    except (UnicodeDecodeError, ET.ParseError) as exc:
        raise ProtocolError("invalid SevenExcellence XML capture") from exc

    if any(node.tag == "EndOfMethod" or node.tag.startswith("{") for node in root.iter()):
        raise ProtocolError("unsupported namespace or end-of-method record")
    message = _one(root, "ResultMessage")
    if len(list(root.iter("ResultMessage"))) != 1 or _field(message, "groupid") != expected_group:
        raise ProtocolError("ambiguous result message or unexpected measurement group")
    quantity, tag = _GROUPS[expected_group.partition(":")[0]]
    result = _one(message, "result")
    if len(result) != 1 or result[0].tag != tag:
        raise ProtocolError("unexpected or ambiguous SevenExcellence measurement type")
    reading = result[0]
    timestamp = _field(reading, "timeStamp")
    if timestamp != expected_local_time.isoformat(sep=" "):
        raise ProtocolError("measurement time differs from the host record")
    return {
        "hall_id": hall_id, "identity_source": "host", "hardware_verified": False,
        "captured_sha256": hashlib.sha256(payload).hexdigest(), "local_time": timestamp,
        "quantity": quantity, "result_value": _numeric_text(reading, "resultValue"),
        "raw_value": _numeric_text(reading, "rawValue"),
        "raw_temperature": _numeric_text(reading, "rawTemperature"),
    }
