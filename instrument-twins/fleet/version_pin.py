"""Compare validated readback records with an independent version manifest.

No I/O and no self-enrollment. Matching a version is separate from identifying
a unit, testing its capabilities or authorizing an action.
"""

from dataclasses import dataclass
from datetime import date
import re


_FIELDS = frozenset({
    "firmware", "hardware_version", "firmware_version", "firmware_build", "version_report", "master_firmware", "device_version",
    "automation_api", "api_version", "versions", "tcs_version", "software_version",
    "topspin_version", "type_library_version", "sdk_version", "server_build", "server_version",
})
_PAIRS = frozenset({"device_version+automation_api", "software_version+type_library_version", "firmware+api_version",
                    "software_version+hardware_version", "software_version+firmware", "software_version+api_version"})
_BUNDLES = {"versions": ("unit", "touchscreen", "light_curtain"),
            "firmware_build": ("version", "reported_date")}


def _canonical_date(value):
    try:
        return value == date.fromisoformat(value).isoformat()
    except (TypeError, ValueError):
        return False


def _valid(value):
    if type(value) is int:
        return 0 <= value < 2**32
    return (type(value) is str and 0 < len(value) <= 128 and value.isascii()
            and value.isprintable() and value.strip() == value and any(c.isdigit() for c in value))


@dataclass(frozen=True)
class VersionPin:
    """Version fields agreed outside the readback, in a fixed order."""

    hall_id: str
    field: str
    expected: object

    def __post_init__(self):
        if (type(self.hall_id) is not str or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", self.hall_id)
                or type(self.field) is not str
                or self.field not in _FIELDS | _PAIRS):
            raise ValueError("a model and known version field are required")
        size = 2 if self.field in _PAIRS else None
        if self.field in _BUNDLES:
            size = len(_BUNDLES[self.field])
        if size is None:
            valid = _valid(self.expected)
        else:
            valid = (type(self.expected) is tuple and len(self.expected) == size
                     and all(type(s) is str and _valid(s) for s in self.expected))
        if valid and self.field == "firmware_build":
            valid = _canonical_date(self.expected[1])
        if not valid:
            raise ValueError("missing or ambiguous version pin")

    def compare(self, receipt):
        """Return a narrow reason. Never include the underlying receipt in logs."""
        if type(receipt) is not dict:
            return "no_record"
        if type(receipt.get("hall_id")) is not str or receipt.get("hall_id") != self.hall_id:
            return "wrong_model"
        if type(receipt.get("hardware_verified", False)) is not bool:
            return "malformed_record"
        fields = self.field.split("+")
        if (_FIELDS & receipt.keys()) != set(fields):
            return "field_mismatch"
        if self.field in _BUNDLES:
            parts = _BUNDLES[self.field]
            bundle = receipt[self.field]
            if type(bundle) is not dict or set(bundle) != set(parts):
                return "field_mismatch"
            actual = tuple(bundle[k] for k in parts)
        elif len(fields) == 2:
            actual = tuple(receipt[k] for k in fields)
        else:
            actual = receipt[self.field]
        if type(actual) is not type(self.expected):
            return "type_mismatch"
        if type(actual) is tuple and any(type(x) is not str for x in actual):
            return "type_mismatch"
        return "match" if actual == self.expected else "version_changed"
