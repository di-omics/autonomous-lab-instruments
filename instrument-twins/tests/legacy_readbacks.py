"""Replay older registry entries using only in-process doubles, including SDK caches."""

from datetime import date
import unittest
from unittest.mock import patch

from core import ProtocolError
from drivers.readbacks import binding_for, extra_identity, fleet_identity, inventory_for, reader_identity
from tests import test_catalog_routes as catalog
from tests import test_fleet_identity as fleet
from tests import test_hettich_identity as cache
from tests import test_robot_identity as robot
from tests.test_device_bindings import invoke

CATALOG = {key: name for name, ids in catalog.FAMILIES.items() for key in ids}
READER = {
    "molecular-devices-imagexpress-pico": ([{"Id": "A"}, {"id": "B"}], [{"Id": "A"}, {"id": "a"}]),
    "tecan-infinite-200-pro": (False, 0),
}
FLEET = {key for key in fleet_identity.MODELS if binding_for(key) is inventory_for(key)}
INVENTORY = set(cache.CASES) | set(extra_identity.MODELS) | FLEET | set(READER) | {robot.UR5E}
KEYS = INVENTORY | CATALOG.keys()


def kind(key):
    if key in CATALOG:
        return "serial_guard" if CATALOG[key] == catalog.OCEAN else "catalog"
    if key in INVENTORY:
        return "inventory"
    raise ValueError("unknown legacy readback")


def _client(cls, method, value):
    async def reply(self, **kwargs):
        return value

    module, _, name = cls.rpartition(".")
    return type(name, (), {"__module__": module, method: reply, "num_shakers": 1})()


def _catalog(registry, key, fault, version):
    name = CATALOG[key]
    adapter = registry.adapter(key)
    if registry.entry(key)["local_adapter"] != name or adapter is not catalog._expected_adapter(name):
        raise AssertionError("wrong registry route")
    if name == catalog.OCEAN:
        # No pixels. Only compare the serial guard, never synthesize a spectrum.
        if not catalog.check_serial_only(adapter, not fault):
            raise ProtocolError("serial mismatch")
        return dict(hall_id=key, serial_match=True, scope="serial_guard")
    data = catalog._probe(unittest.TestCase(), adapter, name, fault, version=version)
    if name == "keyence_sr_1000":
        return dict(hall_id=key, firmware=data)
    if name == "kx2_barcode_version":
        return dict(hall_id=key, software_version=data)
    if name == "vacuubrand_cvc3000":
        return dict(hall_id=key, firmware=data["version"], model=data["name"])
    return dict(hall_id=key, observation=data)


async def read(registry, key, *, fault, version=None):
    """Call the registered default. Only tests can substitute the pinned SDK source digest."""
    if key in CATALOG:
        return _catalog(registry, key, fault, version)
    route = registry.readback(key)
    if route is not registry.readback(key, inventory=True) or key not in INVENTORY:
        raise AssertionError("unexpected inventory route")
    args = dict(host_confirmed_hall_id=key)
    if key in cache.CASES:
        client, args = cache.fixture(key)
        if version is not None:
            client.software_version = version
        if fault:
            client.device_type_code ^= 0xffff
        module = cache.hettich_identity
        with patch.object(module, "_source_digest", return_value=module.SOURCE_SHA256):
            return await invoke(route, key, client, args)
    if key in extra_identity.MODELS:
        q = extra_identity.MODELS[key]
        if q.method == "request_serial_numbers":
            args["expected_serial"] = "AB-12345"
            raw = {"chassis": "B-3" if fault else "AB-12345", "left": "L-12345"}
        else:
            raw = "1.23\ncontrol" if fault else ("v1.23" if version is None else version)
        client = _client(q.cls, q.method, raw)
        with patch.object(extra_identity, "_source_digest", return_value=q.source_sha256):
            return await invoke(route, key, client, args)
    if key in FLEET:
        q = fleet_identity.MODELS[key]
        args = fleet.kwargs(key, q)
        good, _, bad = fleet.inputs(q)
        if version is not None:
            if q.field == "firmware_build":
                good = (version[0], date.fromisoformat(version[1]))
            elif q.field == "version_report":
                good = dict(good, Version=version)
            elif q.field == "firmware":
                good = version
            else:
                raise ValueError("not a version readback")
        client = _client("pylabrobot." + q.cls, q.method, bad if fault else good)
    elif key in READER:
        q = reader_identity.MODELS[key]
        client = _client("pylabrobot." + q.cls, q.method, READER[key][int(fault)])
    elif key == robot.UR5E:
        client = robot._fake(key, invalid=fault)
        args["expected_serial"] = robot.SERIAL
    else:
        raise ValueError("unsupported test fixture")
    return await invoke(route, key, client, args)
