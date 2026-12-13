"""Check a metadata-only projection from an existing ZS Xplorer parser JSON tree."""

import json
import re

from core import ProtocolError


MODEL = "malvern-panalytical-zetasizer-ultra"
MODELS = (MODEL,)
PREFIX = "urn:Com.Malvern.RecordParameter:DataStructures.MeasurementData:"
ROOT = PREFIX + "SizeMeasurementResult"
WRAPPER = PREFIX + "MeasurementResult.ActualInstrumentSettings"
ACTUAL = PREFIX + "ActualInstrumentSettings"
SERIAL = PREFIX + "ActualInstrumentSettings.InstrumentSerialNumber"
FIRMWARE = PREFIX + "ActualInstrumentSettings.FirmwareVersionNumber"
SOFTWARE = PREFIX + "Result.SoftwareVersion"
LIMIT = 64 * 1024
MAX_RECORDS = 32


def _require(ok):
    if not ok:
        raise ProtocolError("incomplete, incompatible or ambiguous ZS Xplorer metadata")


def _unique(pairs):
    result = dict(pairs)
    _require(len(result) == len(pairs))
    return result


def _reject(_):
    raise ProtocolError("unexpected numeric metadata")


def _integer(text):
    _require(text == "3")
    return 3


def _branch(node, urn, expected):
    _require(type(node) is dict and set(node) == {"urn", "children"} and node["urn"] == urn)
    children = node["children"]
    _require(type(children) is list and len(children) == len(expected))
    _require(all(type(c) is dict and c.get("urn") in expected for c in children))
    by_urn = _unique([(c["urn"], c) for c in children])
    return [by_urn[key] for key in expected]


def _leaf(node):
    _require(set(node) == {"urn", "value"} and type(node["value"]) is str)
    return node["value"]


def _records(data):
    # Reject native databases and oversized or deeply nested documents before
    # decoding. A valid projection contains only flat text and short JSON trees.
    _require(type(data) is bytes and 0 < len(data) <= LIMIT and data.lstrip().startswith(b"{"))
    _require(data.count(b"{") <= 1 + 7 * MAX_RECORDS and data.count(b"[") <= 1 + 3 * MAX_RECORDS)
    _require(data.count(b",") <= 1 + 12 * MAX_RECORDS)
    obj = json.loads(data.decode("utf-8"), object_pairs_hook=_unique,
                     parse_constant=_reject, parse_float=_reject, parse_int=_integer)
    _require(type(obj) is dict and set(obj) == {"schemaVersion", "records"} and obj["schemaVersion"] == 3)
    records = obj["records"]
    _require(type(records) is list and 0 < len(records) <= MAX_RECORDS)
    for record in records:
        _require(type(record) is dict and set(record) == {"parameters"})
        wrapper, software = _branch(record["parameters"], ROOT, (WRAPPER, SOFTWARE))
        actual, = _branch(wrapper, WRAPPER, (ACTUAL,))
        serial, firmware = _branch(actual, ACTUAL, (SERIAL, FIRMWARE))
        yield _leaf(serial), _leaf(firmware), _leaf(software)


def read_identity(data, *, hall_id, host_confirmed_hall_id, expected_serial):
    """Check a host-attested Ultra against an independent label, without device I/O."""
    if (type(hall_id) is not str or type(host_confirmed_hall_id) is not str
            or hall_id != MODEL or host_confirmed_hall_id != MODEL):
        raise ValueError("confirm the exact instrument model independently")
    if (type(expected_serial) is not str or not re.fullmatch("[0-9]{9}", expected_serial)
            or len(set(expected_serial)) < 2):
        raise ValueError("require a nine-digit label serial including leading zeros")
    try:
        records = list(_records(data))
        for serial, firmware, software in records:
            _require(serial == expected_serial)
            for v in (firmware, software):
                _require(re.fullmatch(r"[0-9]{1,4}(?:\.[0-9]{1,5}){2,3}", v))
        _require(len(set(records)) == 1)
    except (KeyError, TypeError, ValueError, RecursionError, OverflowError):
        raise ProtocolError("invalid ZS Xplorer metadata") from None
    return {"hall_id": MODEL, "format": "zmes-parser-json",
            "identity_source": "host", "serial_match": True, "hardware_verified": False,
            "firmware_version": records[0][1], "software_version": records[0][2]}
