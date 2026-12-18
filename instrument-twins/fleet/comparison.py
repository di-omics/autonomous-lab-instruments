"""Catalog-bound, offline comparisons. No network, hardware, or raw identifier output."""
import csv
from dataclasses import dataclass
from decimal import Decimal
from functools import lru_cache
import json
from pathlib import Path
import re
from types import MappingProxyType

from drivers.readbacks._identifiers import identified
from .observations import _unique
from .version_pin import VersionPin

TABLE = Path(__file__).with_name("interfaces") / "comparison_fields.tsv"
_LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9_. +()/-]{0,95}")
_DECIMAL = re.compile(r"[+-]?[0-9]{1,18}(?:\.[0-9]{1,18})?(?:[eE][+-]?[0-9]{1,2})?")
_VERSION = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+ |/-]{0,95}")
_PARTS = {"versions": ("unit", "touchscreen", "light_curtain"),
          "firmware_build": ("version", "reported_date")}


def _number(v):
    if type(v) is not str or not _DECIMAL.fullmatch(v):
        raise ValueError("expected a bounded decimal")
    return Decimal(v)


def _integer(v):
    if type(v) is not str or not re.fullmatch("-?(?:0|[1-9][0-9]{0,17})", v):
        raise ValueError("expected a canonical integer")
    return int(v)


def _version(value):
    if not identified(value) or not _VERSION.fullmatch(value) or not any(c.isdigit() for c in value):
        raise ValueError("expected a revision token")
    return value


def _object(raw, names):
    result = json.loads(raw, object_pairs_hook=_unique)
    if type(result) is not dict or set(result) != set(names):
        raise ValueError("incomplete or ambiguous version fields")
    return tuple(_version(result[key]) for key in names)


@dataclass(frozen=True)
class Field:
    hall_id: str
    operation: str
    unit: str
    encoding: str
    projection: str
    scope: str

    def canonical(self, value, *, predicted=False):
        """Reject partial and ambiguous records before evaluating agreement."""
        if not identified(value):
            raise ValueError("missing or invalid observation")
        kind = self.encoding
        if kind in ("flag", "match"):
            if value not in ("true", "false") or (predicted and kind == "match" and value != "true"):
                raise ValueError("expected a boolean comparison")
            return value == "true"
        if kind == "number":
            return _number(value)
        if kind == "integer":
            return _integer(value)
        if kind in ("revision", "revision_integer", "revisions"):
            if kind == "revisions":
                names = _PARTS.get(self.operation, tuple(self.operation.split("+")))
                result = _object(value, names)
            elif kind == "revision_integer":
                result = _integer(value)
            else:
                result = _version(value)
            return VersionPin(self.hall_id, self.operation, result).expected
        if kind == "label" and _LABEL.fullmatch(value):
            return value
        if kind in ("six_numbers", "codes", "wavelengths"):
            items = json.loads(value, parse_float=Decimal, parse_int=Decimal)
            if (type(items) is not list or not 1 <= len(items) <= 32
                    or any(type(x) is not Decimal or not x.is_finite() for x in items)):
                raise ValueError("expected numeric list")
            if kind == "six_numbers":
                if len(items) != 6:
                    raise ValueError("incomplete vector")
                return tuple(_number(str(x)) for x in items)
            if any(not re.fullmatch(r"[0-9]{1,8}", str(x)) for x in items):
                raise ValueError("expected unsigned code list")
            return tuple(int(x) for x in items)
        raise ValueError("unsupported field or token")

    def project(self, receipt, *, reference_serial=None):
        """Extract the named prediction from one local synthetic receipt, without logging it."""
        if (type(receipt) is not dict or receipt.get("hall_id") != self.hall_id
                or receipt.get("hardware_verified", False) is not False):
            raise ValueError("wrong receipt")
        field = self.projection
        if self.encoding == "revisions":
            if field in _PARTS:
                item = receipt[field]
            else:
                item = {k: receipt[k] for k in field.split("+")}
        else:
            item = receipt
            for name in field.split("."):
                if type(item) is not dict:
                    raise ValueError("invalid projection")
                item = item[name]
        if self.operation == "serial_match" and field in ("observation", "serial"):
            if not identified(reference_serial) or not identified(item):
                raise ValueError("need independent identity evidence")
            item = item == reference_serial
        if self.operation == "display_temperature" and receipt["observation"].get("unit") != self.unit:
            raise ValueError("different display scale")
        if self.encoding in ("flag", "match") and type(item) is not bool:
            raise ValueError("expected a boolean receipt field")
        if self.encoding in ("label", "revision") and type(item) is not str:
            raise ValueError("expected a text receipt field")
        if self.encoding in ("integer", "revision_integer") and type(item) is not int:
            raise ValueError("expected an integer receipt field")
        if self.encoding == "number" and type(item) not in (int, float):
            raise ValueError("expected a numeric receipt field")
        result = item if type(item) is str else json.dumps(item, allow_nan=False, sort_keys=True,
                                                          separators=(",", ":"))
        expected = self.canonical(result, predicted=True)
        if self.encoding.startswith("revision") and VersionPin(
                self.hall_id, self.operation, expected).compare(receipt) != "match":
            raise ValueError("conflicting version fields")
        return result


@lru_cache(maxsize=1)
def profiles():
    with TABLE.open(encoding="utf-8", newline="") as stream:
        entries = list(csv.reader(stream, delimiter="\t", strict=True))
    if not entries or entries[0] != list(Field.__annotations__):
        raise ValueError("invalid comparison index")
    fields = {}
    for row in entries[1:]:
        if len(row) != len(entries[0]) or any(not identified(s) for s in row):
            raise ValueError("incomplete comparison rule")
        rule = Field(*row)
        if rule.hall_id in fields:
            raise ValueError("duplicate comparison profile")
        fields[rule.hall_id] = rule
    return MappingProxyType(fields)


def binding(registry, key):
    """No profile for a file-only route, a scheduler, or a stand-in class."""
    field = profiles()[key]
    if registry.describe(key)["coverage"] != "device_facing":
        raise ValueError("no primary readback")
    return field
