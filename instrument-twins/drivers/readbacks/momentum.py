"""A host-mapped Momentum inventory read. No controller, discovery or device commands."""

import csv
from dataclasses import dataclass
from pathlib import Path
import re
from uuid import UUID
from types import MappingProxyType

from core import ProtocolError
from ._host_json import read_array, read_object
from ._identifiers import identified

SOURCE = "https://apps.thermofisher.com/apps/lahr/LA_Online_Help_Resource/en-us/Content/Topics/Drivers/"
TABLE = Path(__file__).resolve().parents[2] / "fleet/interfaces/momentum.tsv"
PROFILE = "7.3.0"
# Exact names of selected metadata fields. A gateway must scope this to the one
# independently selected installation. Never forward an inventory in the result.
_FIELDS = {"Id", "Name", "Mode", "State", "OnlineState", "Active", "Available", "DockState",
           "Present", "IsSimulated", "IsInstrument", "Priority", "FirmwareVersion", "SoftwareVersion",
           "ModelDescription", "SerialNumber", "ConnectionMode", "Type", "IsWasteInstrument"}


def _valid(value):
    if type(value) is not str or not identified(value):
        return False
    token = re.sub("[^a-z0-9]", "", value.casefold())
    return token not in {"", "none", "null", "na", "unknown", "notavailable", "unavailable",
                         "unset", "notset", "undefined", "notapplicable", "notreported",
                         "noserialnumber", "tbd", "missing"} and bool(token.strip("0"))


def _revision(value):
    return (_valid(value) and any(c.isdigit() for c in value)
            and not re.match(r"(?i)(?:un(?:known|available)|not[ _-]?available|n/?a)\b", value))


def _same(row, **fields):
    if type(row) is not dict or any(type(row.get(k)) is not type(v) or row[k] != v for k, v in fields.items()):
        raise ProtocolError("missing or inconsistent Momentum report")


@dataclass(frozen=True)
class Pins:
    """Trusted local manifest. An inventory response must never supply these values."""

    hall_id: str
    root: str
    resource_id: str
    resource_name: str
    resource_type: str
    model: str
    serial: str
    firmware: str
    software: str
    suite: str


@dataclass(frozen=True)
class Resource:
    hall_id: str
    documented_name: str
    reference: str
    scope: str

    def read_status(self, client, *, pins, host_confirmed_hall_id, exclusive_metadata_session):
        """Read and bracket one software report. Success is never an authorization."""
        p = pins
        if (type(p) is not Pins or type(p.hall_id) is not str or p.hall_id != self.hall_id
                or type(host_confirmed_hall_id) is not str or host_confirmed_hall_id != self.hall_id
                or exclusive_metadata_session is not True or MODELS.get(self.hall_id) is not self
                or not all(_valid(v) for v in (p.resource_id, p.resource_name, p.resource_type, p.model, p.serial))
                or type(p.suite) is not str or p.suite != PROFILE
                or not _revision(p.software) or not _revision(p.firmware)):
            raise ValueError("confirm a supported scheduler and complete independent asset mapping")
        if (not re.fullmatch(r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}", p.resource_id)
                or UUID(p.resource_id).int == 0):
            raise ValueError("require a canonical resource ID")

        def suite():
            row = read_object(client, p.root, "momentum/version", {}, pins={})
            _same(row, Version=PROFILE)
            if set(row) != {"Version"}:
                raise ProtocolError("unsupported Momentum version schema")

        def status():
            row = read_object(client, p.root, "momentum/automationsystem", {}, pins={})
            _same(row, State="Online", Simulated=False)
            if set(row) != {"State", "Simulated", "Attended"} or type(row["Attended"]) is not bool:
                raise ProtocolError("unsupported Momentum system schema")
            return row["Attended"]

        def inventory():
            rows = read_array(client, p.root, "momentum/devices")
            if len(rows) != 1 or type(rows[0]) is not dict or set(rows[0]) - _FIELDS:
                raise ProtocolError("require exactly one scoped Momentum metadata record")
            record = rows[0]
            _same(record, Id=p.resource_id, Name=p.resource_name, Type=p.resource_type,
                  SerialNumber=p.serial, ModelDescription=p.model, Mode="Normal",
                  State="Online", OnlineState="Idle", Active=False, Available=True,
                  DockState="Docked", Present=True, IsSimulated=False, IsInstrument=True,
                  IsWasteInstrument=False, FirmwareVersion=p.firmware, SoftwareVersion=p.software)
            if (("Priority" in record and type(record["Priority"]) is not int)
                    or ("ConnectionMode" in record and not _valid(record["ConnectionMode"]))):
                raise ProtocolError("unsupported Momentum metadata")
            return record

        # The two snapshots are separate reads, not an atomic event or proof of freshness.
        suite()
        attended = status()
        first = inventory()
        if inventory() != first or status() != attended:
            raise ProtocolError("Momentum mapping or status changed during observation")
        suite()
        return dict(hall_id=self.hall_id, scope="scheduler_report", suite=PROFILE,
                    reported_state="Idle", model_match=True, serial_match=True,
                    firmware_match=True, software_match=True, hardware_verified=False)


def _load():
    models = {}
    with TABLE.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t")
        if reader.fieldnames != ["hall_id", "documented_name", "reference", "scope"]:
            raise ValueError("invalid Momentum map header")
        for row in reader:
            key, ref = row["hall_id"], row["reference"]
            if (None in row or key in models or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", key)
                    or not ref.startswith(SOURCE) or not ref.endswith(".htm") or ".." in ref
                    or not re.fullmatch(r"(?:[A-Za-z0-9_/-]|%[A-F0-9]{2})+\.htm", ref[len(SOURCE):])
                    or not row["documented_name"] or not row["scope"]):
                raise ValueError("invalid or repeated Momentum mapping")
            models[key] = Resource(**row)
    return models


MODELS = MappingProxyType(_load())
