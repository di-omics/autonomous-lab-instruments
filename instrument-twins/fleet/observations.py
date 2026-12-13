"""An offline, read-only backend for a single predeclared host observation."""

import csv
import hashlib
import io
import json
import math
import re
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from drivers.readbacks._identifiers import identified


BINDINGS = ("hall_id", "unit_id", "run_id", "step_id", "operation", "unit", "source")
CAPTURE_FIELDS = BINDINGS + ("plan_sha256", "observed_at", "status", "value", "error", "raw_sha256")
PLAN_FIELDS = BINDINGS + ("schema", "manufacturer", "model", "configuration", "value_type",
                          "start", "end", "columns")
SOURCES = ("host_export", "external_observer", "synthetic")


def _unique(pairs):
    data = {}
    for key, value in pairs:
        if key in data:
            raise ValueError(f"duplicate JSON field {key!r}")
        data[key] = value
    return data


def _text(value, name):
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise ValueError(f"{name} must be nonempty text without surrounding whitespace")
    return value


def _decimal(value):
    try:
        exact = Decimal(value)
        number = float(exact)
    except (InvalidOperation, OverflowError, ValueError):
        raise ValueError("invalid numeric reading") from None
    if not math.isfinite(number) or (number == 0 and not exact.is_zero()):
        raise ValueError("reading outside the supported numeric range")
    return number


def _time(value):
    text = _text(value, "timestamp")
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
                        r"(?:\.[0-9]{1,6})?(?:Z|[+-][0-9]{2}:[0-5][0-9])", text):
        raise ValueError("use an ISO timestamp with seconds and a UTC offset")
    # Python 3.9's fromisoformat accepts only 3 or 6 fractional digits.
    text = re.sub(r"\.([0-9]{1,6})", lambda m: "." + m[1].ljust(6, "0"), text)
    try:
        result = datetime.fromisoformat(text[:-1] + "+00:00" if text.endswith("Z") else text)
    except ValueError:
        raise ValueError(f"invalid observation timestamp {text!r}") from None
    return result


def _exact_fields(obj, fields, label):
    if not isinstance(obj, dict) or set(obj) != set(fields):
        raise ValueError(f"{label} requires exactly these fields: " + ", ".join(fields))


def template(entry):
    """A draft needs the unit, its configuration, the operation and the capture window."""
    plan = dict.fromkeys(PLAN_FIELDS, "")
    plan.update(schema="openrsi.observation-plan/1", hall_id=entry["id"],
                manufacturer=entry["manufacturer"], model=entry["model"],
                columns={key: key for key in CAPTURE_FIELDS})
    if entry["interface_status"] == "no_native_interface":
        plan["source"] = "external_observer"
    return plan


def _csv_row(data, columns, delimiter):
    """Read one observation, allowing extra export columns but no ambiguous headings."""
    reader = csv.reader(io.StringIO(data, newline=""), delimiter=delimiter, strict=True)
    header = next(reader, [])
    if not header or any(not name.strip() for name in header) or len(set(header)) != len(header):
        raise ValueError("empty or duplicate export headers")
    row = next(reader, [])
    if len(row) != len(header) or next(reader, None) is not None:
        raise ValueError("expected a single complete export row")
    record = dict(zip(header, row))
    if not set(columns.values()) <= record.keys():
        raise ValueError("missing mapped export column")
    return {key: record[name] for key, name in columns.items()}


def _raw_digest(path):
    digest = hashlib.sha256()
    length = 0
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
            length += len(chunk)
    if length == 0:
        raise ValueError("empty raw artifact")
    return digest.hexdigest()


class ObservationBackend:
    """Read a normalized capture, bound to a specific unit and operation before the visit."""

    def __init__(self, entry, plan_bytes, *, pin):
        self.sha256 = hashlib.sha256(plan_bytes).hexdigest()
        if pin != self.sha256:
            raise ValueError("the plan differs from the supplied SHA-256")
        plan = json.loads(plan_bytes.decode("utf-8-sig"), object_pairs_hook=_unique)
        _exact_fields(plan, PLAN_FIELDS, "plan")
        for key in PLAN_FIELDS:
            if key != "columns":
                _text(plan[key], key)
        for key in ("unit_id", "run_id", "step_id"):
            if not identified(plan[key]):
                raise ValueError(f"supply a real identifier for {key}")
        for key, value in (("schema", "openrsi.observation-plan/1"), ("hall_id", entry["id"]),
                           ("manufacturer", entry["manufacturer"]), ("model", entry["model"])):
            if plan[key] != value:
                raise ValueError(f"plan {key} does not match the selected backend")
        if plan["source"] not in SOURCES:
            raise ValueError("unknown capture source")
        if entry["interface_status"] == "no_native_interface" and plan["source"] == "host_export":
            raise ValueError("this fixture requires an external observation")
        if plan["value_type"] not in ("number", "text"):
            raise ValueError("value_type must be number or text")
        _exact_fields(plan["columns"], CAPTURE_FIELDS, "columns")
        names = [_text(v, "column") for v in plan["columns"].values()]
        if len(names) != len(set(names)):
            raise ValueError("each field needs a distinct column")
        self._start, self._end = _time(plan["start"]), _time(plan["end"])
        if self._start >= self._end:
            raise ValueError("the observation window must have positive duration")
        self._plan = plan

    def capture_template(self):
        """Use canonical names in JSON and the mapped headers in CSV or TSV."""
        record = {key: self._plan[key] for key in BINDINGS}
        record.update(plan_sha256=self.sha256, observed_at="", status="", value=None, error="", raw_sha256="")
        return record

    def read(self, capture, *, raw=None):
        """Return a receipt. A failed observation stays a failure and has no reading."""
        path = Path(capture)
        return self.read_payload(path.read_bytes(), suffix=path.suffix.lower(), raw=raw)

    def read_payload(self, payload, *, suffix, raw=None):
        """Use the file reader's validation path on already captured bytes."""
        if type(payload) is not bytes:
            raise ValueError("capture must contain bytes")
        text = payload.decode("utf-8-sig")
        if suffix == ".json":
            record = json.loads(text, object_pairs_hook=_unique, parse_float=_decimal)
            _exact_fields(record, CAPTURE_FIELDS, "capture")
        elif suffix in (".csv", ".tsv"):
            delimiter = "," if suffix == ".csv" else "\t"
            record = _csv_row(text, self._plan["columns"], delimiter)
        else:
            raise ValueError("use a JSON, CSV or TSV capture")

        for key in BINDINGS:
            if record[key] != self._plan[key]:
                raise ValueError(f"capture {key} differs from the plan")
        if record["plan_sha256"] != self.sha256:
            raise ValueError("capture belongs to a different plan")
        if not self._start <= _time(record["observed_at"]) <= self._end:
            raise ValueError("capture outside the planned time window")
        if record["status"] == "failed":
            _text(record["error"], "error")
            if record["value"] not in (None, ""):
                raise ValueError("a failed capture cannot include a reading")
            record["value"] = None
        elif record["status"] == "observed":
            if record["error"] != "":
                raise ValueError("observed captures must have an empty error field")
            value = record["value"]
            if self._plan["value_type"] == "number":
                if suffix != ".json":
                    if not re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[Ee][+-]?[0-9]+)?", value):
                        raise ValueError("invalid numeric export")
                    value = int(value) if re.fullmatch(r"[+-]?[0-9]+", value) else _decimal(value)
                if type(value) not in (int, float) or (type(value) is float and not math.isfinite(value)):
                    raise ValueError("expected a finite numeric reading")
                record["value"] = value
            else:
                _text(value, "value")
        else:
            raise ValueError("status must be observed or failed")

        capture_sha = hashlib.sha256(payload).hexdigest()
        if record["source"] == "synthetic" and raw is None:
            if record["raw_sha256"] != "":
                raise ValueError("supply the referenced raw artifact")
        else:
            if raw is None:
                raise ValueError("attach the original raw artifact for this observation")
            digest = _raw_digest(Path(raw))
            if digest in (capture_sha, self.sha256) or digest != record["raw_sha256"]:
                raise ValueError("raw artifact mismatch or duplicate input")
        return dict(record, schema="openrsi.observation/1", capture_sha256=capture_sha,
                    configuration=self._plan["configuration"], raw_digest_matched=raw is not None,
                    raw_content_verified=False, hardware_verified=False)
