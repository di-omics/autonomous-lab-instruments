"""Verify a pair of saved AutoSuite Manager files. No Manager or device I/O."""

from hashlib import sha256
import re

from core import ProtocolError
from .device_metadata import Route

MODELS = {
    "chemspeed-technologies-formax": "FORMAX",
    "chemspeed-technologies-flex-isynth": "FLEX iSynth",
    "chemspeed-technologies-swing": "SWING",
}
_SOURCE = "https://pypi.org/project/chemspyd/1.0.0/"
_FILES = ("response.csv", "status.csv")


def _record(blob):
    # chemspyd 1.0.0 splits one literal line on commas. The supported
    # projection is deliberately narrower. No CSV quoting or empty fields.
    if type(blob) is not bytes or not 0 < len(blob) <= 4096:
        raise ProtocolError("expected a bounded AutoSuite record")
    parts = blob.removesuffix(b"\r\n") if blob.endswith(b"\r\n") else blob.removesuffix(b"\n")
    fields = parts.split(b",")
    if not 1 <= len(fields) <= 64 or any(not re.fullmatch(rb"[A-Za-z0-9_.:+-]{1,96}", f) for f in fields):
        raise ProtocolError("ambiguous AutoSuite record")
    return fields


def read_capture(payload, *, hall_id, host_confirmed_hall_id, snapshot_hall_id, expected_digests,
                  expected_idle_marker, independent_pair_confirmed):
    """Compare exact files to an independent, model-bound snapshot manifest."""
    if (type(hall_id) is not str or hall_id not in MODELS
            or type(host_confirmed_hall_id) is not str or hall_id != host_confirmed_hall_id
            or type(snapshot_hall_id) is not str or snapshot_hall_id != hall_id
            or independent_pair_confirmed is not True or type(expected_idle_marker) is not bool):
        raise ValueError("confirm the model, capture pairing and separately observed marker")
    if (type(expected_digests) is not dict or set(expected_digests) != set(_FILES)
            or any(type(v) is not str or not re.fullmatch("[0-9a-f]{64}", v) for v in expected_digests.values())
            or len(set(expected_digests.values())) != 2):
        raise ValueError("supply two distinct, independently pinned SHA-256 digests")
    if type(payload) is not dict or set(payload) != set(_FILES):
        raise ProtocolError("require one response and one status capture")
    response, status = (_record(payload[name]) for name in _FILES)
    if (response[0] not in (b"0", b"1") or (response[0] == b"1") != expected_idle_marker
            or len(status) < 2 or status[-1] != b"end" or b"end" in status[:-1]):
        raise ProtocolError("missing status terminator or unexpected response marker")
    if any(sha256(payload[name]).hexdigest() != expected_digests[name] for name in _FILES):
        raise ProtocolError("captured file mismatch")
    return dict(hall_id=hall_id, identity_source="host_only", hardware_verified=False,
                format="AutoSuite Manager paired files", marker_match=True, snapshot_match=True)


ROUTES = {
    key: Route("captured_result", read_capture,
               f"{label} host mapping only. Compare a saved AutoSuite status and response pair with "
               "independent digests and a response marker. No instrument identity or current state.",
               _SOURCE, "Confirm the exact AutoSuite integration and a same-capture file manifest. "
               "A device identity or fresh session query is still missing.")
    for key, label in MODELS.items()
}
