"""Check a TA Instruments TRIOS JSON identity section offline. See the scope note."""

import json
import re
from datetime import datetime, timezone

from ._identifiers import identified
from core import ProtocolError

# Model labels from the vendor's TRIOS release notes. Type is an open string
# in the JSON schema. Only DSC2500 has a confirmed exact export spelling here.
MODELS = {
    f"ta-instruments-discovery-{family.lower()}-{number}": f"Discovery {family} {number}"
    for family, numbers in (("DSC", (25, 250, 2500)), ("HR", (10, 20, 30)), ("TGA", (55, 550, 5500)))
    for number in numbers
}
SCHEMA = "https://software.tainstruments.com/schemas/TRIOSJSONExportSchema"
MAX_BYTES = 8 * 1024 * 1024


def _object(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ProtocolError("duplicate JSON key")
        out[key] = value
    return out


def _invalid_number(value):
    raise ProtocolError("nonstandard JSON number")


def _start(value, earliest, latest):
    # The vendor's example contains seven fractional digits. Compare in fractional
    # seconds exactly at the upper bound rather than rounding a later run down.
    match = re.fullmatch(r"([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2})(?:\.([0-9]+))?Z",
                         value if isinstance(value, str) else "")
    if not match or len(match[2] or "") > 9:
        raise ProtocolError("TRIOS StartTime must be UTC with up to nine fractional digits")
    digits = (match[2] or "").ljust(9, "0")
    try:
        start = datetime.fromisoformat(match[1]).replace(
            tzinfo=timezone.utc, microsecond=int(digits[:6]))
    except ValueError as exc:
        raise ProtocolError("invalid TRIOS calendar time") from exc
    if not earliest <= start <= latest or (start == latest and int(digits[6:])):
        raise ProtocolError("TRIOS run outside the expected time window")
    return value


def read_identity(payload, *, hall_id, expected_serial, earliest, latest):
    """Check one configuration in a local JSON export or its redacted projection.

    The caller supplies the Hall model, independent serial and inclusive time
    window. No instrument call, sample analysis or full schema validation occurs.
    """
    if not isinstance(hall_id, str) or hall_id not in MODELS:
        raise ProtocolError("unsupported TRIOS model")
    if not identified(expected_serial):
        raise ProtocolError("an independent serial number is required")
    if any(not isinstance(t, datetime) or t.utcoffset() is None for t in (earliest, latest)) or earliest > latest:
        raise ProtocolError("expected two ordered timezone-aware bounds")
    if not isinstance(payload, bytes) or not 0 < len(payload) <= MAX_BYTES:
        raise ProtocolError("supply 1 byte to 8 MiB of UTF-8 TRIOS JSON metadata")
    try:
        obj = json.loads(payload.decode("utf-8-sig"), object_pairs_hook=_object,
                         parse_constant=_invalid_number)
        if obj["Schema"]["Url"] != SCHEMA:
            raise ProtocolError("unexpected TRIOS schema identifier")
        configs = obj["Procedure"]["Configuration"]["InstrumentConfigurations"]
        if not isinstance(configs, list) or len(configs) != 1 or not isinstance(configs[0], dict):
            raise ProtocolError("expected exactly one instrument configuration")
        exported = configs[0]["Type"]
        if configs[0]["SerialNumber"] != expected_serial:
            raise ProtocolError("TRIOS unit mismatch")
        start = _start(obj["StartTime"], earliest, latest)
    except (TypeError, KeyError, ValueError, RecursionError) as exc:
        raise ProtocolError("missing or malformed TRIOS identity metadata") from exc
    label = MODELS[hall_id]
    # Require the whole literal model. Do not match by serial prefix, editable
    # Name, partial number, family or an undocumented Type abbreviation.
    observed = exported == "DSC2500" and label == "Discovery DSC 2500"
    if not observed and exported not in (label, label.removeprefix("Discovery ")):
        raise ProtocolError("unsupported or mismatched TRIOS instrument Type")
    return {"hall_id": hall_id, "started_utc": start, "scope": "trios_export_identity",
            "type_match": "vendor_example" if observed else "literal_model_label"}
