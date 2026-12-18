"""Invented Cellario 4.5 metadata. No vendor client, network or instrument."""
import json
from types import SimpleNamespace
from urllib.parse import urlencode

from drivers.readbacks.cellario import Pins

ROOT = "https://example.invalid/metadata/"
R = ROOT + "resources/Resource%207?includeDetails=false&filterBySystem=true"
C = ROOT + "systemConfig/resources/Resource%207"
D = ROOT + "drivers/Resource%207"
PATHS = (R, C, D, C, R)
VERSION = "1.2.3"
OTHER = "1.2.4"


def pins(mapping, version=VERSION):
    return Pins(mapping.hall_id, ROOT, "Resource 7", "asset-102", "Room A", "Station",
                mapping.driver_name, "Example.Assembly", version)


def messages(mapping, version=VERSION):
    common = dict(name="Resource 7", isEnabled=True, assetId="asset-102", systemName="Room A")
    resource = dict(common, resourceType="Station", hasDriver=True, isSimulated=False,
                    state="Connected", errorMessage="")
    device = dict(driverName=mapping.driver_name, assemblyName="Example.Assembly",
                  connectionParameters=[], isSimulated=False)
    config = dict(common, resourceTypeName="Station", device=device)
    driver = dict(name="Resource 7", state="Connected", version=version, assemblyName="Example.Assembly",
                  resourceType="Station", enabled=True, simulated=False, connectionParameters=[])
    return [resource, config, driver, dict(config, device=device.copy()), resource.copy()]


class MockSession:
    def __init__(self, responses, paths=PATHS):
        self.paths = paths
        self.base_url = ROOT
        self.headers = {}
        self.rows = responses
        self.calls = []
        self.closed = []

    def build_request(self, method, endpoint, *, headers, params, timeout):
        assert timeout == 5.0
        url = self.base_url + endpoint + ("?" + urlencode(params) if params else "")
        return SimpleNamespace(method=method, url=url, headers=headers, content=b"")

    def send(self, request, *, auth, stream, follow_redirects):
        pos = len(self.calls)
        assert auth is None and stream and not follow_redirects
        assert request.method == "GET" and request.url == self.paths[pos]
        self.calls.append(request.url)
        row = self.rows[pos]
        if isinstance(row, Exception):
            raise row
        raw = row if type(row) is bytes else json.dumps(row).encode()
        return SimpleNamespace(request=request, status_code=200, history=[], url=request.url,
                               headers={"content-type": "application/json", "content-length": str(len(raw))},
                               iter_bytes=lambda **kw: [raw[:14], raw[14:]], close=lambda: self.closed.append(pos))


def fixture(mapping, scenario):
    approved = OTHER if scenario in ("updated", "rollback") else VERSION
    active = OTHER if scenario in ("updated", "drift") else VERSION
    records = messages(mapping, active)
    if scenario == "swapped":
        records[0]["assetId"] = "asset-103"
    elif scenario == "wrong_driver":
        records[1]["device"]["driverName"] = "Example.Other"
    elif scenario == "disabled":
        records[2]["enabled"] = False
    elif scenario == "simulated":
        records[2]["simulated"] = True
    elif scenario == "reassigned":
        records[3]["assetId"] = "asset-103"
    elif scenario == "state_changed":
        records[4]["state"] = "DoingOp"
    elif scenario == "timeout":
        records[2] = TimeoutError()
    elif scenario not in ("original", "updated", "drift", "rollback"):
        raise ValueError("unknown case")
    return MockSession(records), dict(pins=pins(mapping, approved), host_confirmed_hall_id=mapping.hall_id,
                                     exclusive_metadata_session=True)
