"""Cellario 4.5 metadata bridge. Scheduler evidence is separate from device evidence.

One named resource on the host's existing read-only HTTPS session. No discovery,
configuration changes, device commands or fallback to a different adapter.
"""
import csv
from dataclasses import dataclass
from pathlib import Path
import re
from types import MappingProxyType
from urllib.parse import quote

from core import ProtocolError
from ._host_json import read_object
from ._identifiers import identified

LIST = "https://www.highres.com/hubfs/hr-driver-list-03.02.2026.pdf"
TABLE = Path(__file__).resolve().parents[2] / "fleet/interfaces/cellario.tsv"
_STABLE = {"Connected", "Ready", "DoingOp", "Idle"}
_LABEL = r"[A-Za-z0-9][A-Za-z0-9_ .()+-]{0,95}"
_BUILD = r"[0-9]{1,5}(?:\.[0-9]{1,5}){1,3}"
_RESOURCE = {"includeDetails": "false", "filterBySystem": "true"}


def _text(value):
    return (type(value) is str and identified(value)
            and re.fullmatch(_LABEL, value) and ".." not in value)


@dataclass(frozen=True)
class Pins:
    """Obtain these independently. A server response must never enroll itself."""
    hall_id: str
    root: str
    resource: str
    asset: str
    system: str
    resource_type: str
    driver_name: str
    assembly: str
    version: str


def _same(row, **fields):
    if type(row) is not dict or any(type(row.get(k)) is not type(v) or row[k] != v for k, v in fields.items()):
        raise ProtocolError("Cellario record disagrees with the host mapping or current generation")


def _no_parameters(row):
    # This profile is for a host-redacted metadata view only. Never return,
    # print, compare or persist connection parameters.
    if "connectionParameters" in row and row["connectionParameters"] != []:
        raise ProtocolError("require a redacted Cellario view")


@dataclass(frozen=True)
class Resource:
    hall_id: str
    driver_name: str
    list_page: int
    scope: str

    @property
    def reference(self):
        return f"{LIST}#page={self.list_page}"

    def read_status(self, client, *, pins, host_confirmed_hall_id, exclusive_metadata_session):
        """Compare one bracketed software status. No readiness judgment or hardware credit."""
        p = pins
        if (type(p) is not Pins or type(host_confirmed_hall_id) is not str
                or type(p.hall_id) is not str or p.hall_id != self.hall_id
                or type(p.driver_name) is not str or p.driver_name != self.driver_name
                or host_confirmed_hall_id != self.hall_id or exclusive_metadata_session is not True
                or MODELS.get(self.hall_id) is not self
                or not all(_text(t) for t in (p.resource, p.asset, p.system, p.resource_type, p.assembly))
                or type(p.version) is not str or not re.fullmatch(_BUILD, p.version)
                or not any(int(n) for n in p.version.split("."))):
            raise ValueError("confirm an independently pinned resource and read-only session")
        name = quote(p.resource, safe="")

        def get(path, params=None):
            return read_object(client, p.root, path + "/" + name, params or {}, pins={})

        def resource():
            row = get("resources", _RESOURCE)
            _same(row, name=p.resource, assetId=p.asset, systemName=p.system, resourceType=p.resource_type,
                  hasDriver=True, isSimulated=False, isEnabled=True, errorMessage="")
            if type(row.get("state")) is not str or row["state"] not in _STABLE:
                raise ProtocolError("unsupported or unavailable Cellario state")
            return row["state"]

        def configuration():
            row = get("systemConfig/resources")
            _same(row, name=p.resource, assetId=p.asset, systemName=p.system, resourceTypeName=p.resource_type,
                  isEnabled=True)
            device = row.get("device")
            _same(device, driverName=p.driver_name, assemblyName=p.assembly, isSimulated=False)
            _no_parameters(device)

        # Do not rely on a single apparently successful driver record. Check
        # the mapping and the active resource on both sides of that read.
        initial = resource()
        configuration()
        driver = get("drivers")
        _same(driver, name=p.resource, resourceType=p.resource_type, state=initial, assemblyName=p.assembly,
              version=p.version, enabled=True, simulated=False)
        _no_parameters(driver)
        configuration()
        if resource() != initial:
            raise ProtocolError("Cellario state changed during observation")
        return dict(hall_id=self.hall_id, scope="scheduler_report", driver_name=self.driver_name,
                    driver_version=driver["version"], reported_state=initial, hardware_verified=False)


def _load():
    with TABLE.open(encoding="utf-8", newline="") as stream:
        rows = {}
        reader = csv.DictReader(stream, delimiter="\t")
        if reader.fieldnames != ["hall_id", "driver_name", "list_page", "scope"]:
            raise ValueError("invalid Cellario map header")
        for row in reader:
            key = row["hall_id"]
            if (None in row or key in rows or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", key)
                    or not _text(row["driver_name"]) or not 1 <= int(row["list_page"]) <= 18 or not row["scope"]):
                raise ValueError("missing or ambiguous Cellario mapping")
            rows[key] = Resource(key, row["driver_name"], int(row["list_page"]), row["scope"])
    return MappingProxyType(rows)


MODELS = _load()
