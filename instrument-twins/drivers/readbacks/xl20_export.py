"""Compare one redacted, saved XL20 result row with an independent event ticket."""
from datetime import datetime
from hashlib import sha256
import re

from core import ProtocolError
from .device_metadata import Route
from ._identifiers import identified

MODEL = "spt-labtech-biomicrolab-xl20"
MODELS = (MODEL,)
SOURCE = ("https://github.com/helixyte/TheLMA/blob/ac330a0005da4fea2f1387da9ff9938611ad1481/"
          "thelma/tools/parsers/tubehandler.py#L14-L32")


def _label(value):
    return (type(value) is str and identified(value)
            and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", value) and value.strip("0"))


def _place(value):
    return (type(value) is tuple and len(value) == 2 and all(type(f) is str for f in value)
            and re.fullmatch(r"0[0-9]{7}", value[0]) and value[0].strip("0")
            and re.fullmatch(r"[A-Z]{1,2}(?:0?[1-9]|[1-9][0-9])", value[1]))


def compare_record(raw, *, hall_id, host_confirmed_hall_id, snapshot_hall_id,
                   expected_job, expected_step, expected_local_time, expected_from, expected_to,
                   expected_label, expected_digest):
    """Check identity and consistency only. Never accept a worklist as an output report."""
    if (any(type(k) is not str or k != MODEL for k in (hall_id, host_confirmed_hall_id, snapshot_hall_id))
            or not _label(expected_job) or not _label(expected_label)
            or type(expected_step) is not str or not re.fullmatch(r"[0-9]{1,12}", expected_step)
            or type(expected_local_time) is not datetime or expected_local_time.tzinfo is not None
            or expected_local_time.microsecond or expected_local_time.fold or not 2000 <= expected_local_time.year <= 2068
            or not _place(expected_from) or not _place(expected_to) or expected_from[0] == expected_to[0]
            or type(expected_digest) is not str or not re.fullmatch(r"[a-f0-9]{64}", expected_digest)):
        raise ValueError("need one fully specified, independently timestamped XL20 export reference")
    if type(raw) is not bytes or not 1 <= len(raw) <= 512 or sha256(raw).hexdigest() != expected_digest:
        raise ProtocolError("XL20 capture differs from the reference")
    row = raw.removesuffix(b"\r\n") if raw.endswith(b"\r\n") else raw.removesuffix(b"\n")
    if not re.fullmatch(rb"[ -~]+", row) or b'"' in row:
        raise ProtocolError("ambiguous XL20 output line")
    fields = row.decode("ascii").split(",")
    reference = (expected_job, expected_step, expected_local_time.strftime("%m/%d/%y"),
                 expected_local_time.strftime("%H:%M:%S"), *expected_from, *expected_to,
                 expected_label, expected_label)
    if len(fields) != 13 or tuple(fields[:10]) != reference or any(fields[10:]):
        raise ProtocolError("incomplete, conflicting or unredacted XL20 record")
    return dict(hall_id=MODEL, identity_source="host_only", hardware_verified=False,
                format="XL20 redacted CSV", snapshot_match=True, label_match=True)


ROUTES = {
    MODEL: Route("captured_result", compare_record,
                 "Compare a single saved XL20 output row with an independent ticket. "
                 "Checks labels, job, step, location, timestamp and digest. No controller query.",
                 SOURCE, "Confirm the installed export dialect and redaction, with unit and timestamp "
                 "from an independent log. Instrument identity and physical location remain unverified."),
}
