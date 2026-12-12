"""Optional pinned PyLabRobot check. Run only inert getters on doubles with mocked transports.

No upstream device constructors, setup, sessions, hardware, or network clients.
Supply the same clean checkout and dependencies as tools/check_readback_sdk.py.
"""
import argparse
import asyncio
import importlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import AsyncMock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.check_readback_sdk import check
from drivers.readbacks import fleet_identity, inventory_for
from tests.test_fleet_identity import SERIAL, kwargs
from core import TransportTimeout


def stub(query, cls, failed):
    """Use a plain object so no SDK session can be reached from the method."""
    module, _, name = query.cls.rpartition(".")
    fake = type(name, (), {"__module__": "pylabrobot." + module, query.method: getattr(cls, query.method)})()
    def response(value):
        return AsyncMock(side_effect=TimeoutError()) if failed else AsyncMock(return_value=value)

    if query.field == "version_report":
        if query.variant:
            fake._send_command = response(["Product Name: " + query.variant, "Serial Number: " + SERIAL,
                                           "Firmware Version: 1.2.3"])
        else:
            fake.send_command = response(["Serial Number: " + SERIAL, "Version: 1.2.3"])
        return fake, "1.2.3"
    if query.field == "status_mask":
        fake.STATUS = cls.STATUS
        fake.send_command = response("04")
        return fake, 4
    if query.field == "module_model":
        target = query.variant or "magneticModuleV2"
        fake._require_connected = lambda: None
        fake._api = SimpleNamespace(get_connected_modules=response((
            SimpleNamespace(model=target, serial_number=SERIAL),)))
        return fake, target
    if query.field == "version_tokens":
        fake.send_command = response(["OK", "FW 1.2"])
        return fake, "FW 1.2"
    if query.field == "api_version":
        fake.send_command = response(bytes(2) + (82).to_bytes(4, "little"))
        return fake, 82
    if query.field == "status_codes":
        fake.send_command = response(["*ready:00,00,02 [diagnostic]"])
        return fake, [0, 0, 2]
    if query.field == "firmware_build":
        fake.send_command = response("rfv1 2021.03.15")
        return fake, {"version": "v1 2021.03.15", "reported_date": "2021-03-15"}
    if query.field == "serial_match":
        if name == "BigBearOrbitalShaker":
            fake.num_shakers = 1
            fake._address = cls._address
            fake._validate_device_id = cls._validate_device_id.__get__(fake)
            fake._send = response(None)
            fake._read_reply = AsyncMock(side_effect=["HOST", "123", "45"])
        else:
            fake.send_command = response(SERIAL)
        return fake, True
    if name == "PrepDriver":
        fake._resolve_optional = response(1)
        fake.request_firmware_string = response("1.2")
        return fake, "1.2"
    if name == "MantisDriver":
        fake._check_index = cls._check_index.__get__(fake)
        fake._send_command = response("v3.2\x00".encode("utf-16-le"))
        return fake, "v3.2"
    if name == "Access2Driver":
        fake.send_command = response(SimpleNamespace(data=b"v1.23\x00"))
        return fake, "v1.23"
    raise ValueError(f"missing SDK fixture for {query.cls}")


async def run():
    for key, query in fleet_identity.MODELS.items():
        mod, _, name = query.cls.rpartition(".")
        cls = getattr(importlib.import_module("pylabrobot." + mod), name)
        operation = inventory_for(key).operation
        args = kwargs(key, query)
        handle, expected = stub(query, cls, False)
        result = await operation(handle, **args)
        if result[query.field] != expected or result["hall_id"] != key or SERIAL in json.dumps(result):
            raise ValueError(f"unexpected response shape on {key}")
        failed, _ = stub(query, cls, True)
        try:
            await operation(failed, **args)
        except TransportTimeout:
            continue
        raise ValueError(f"unexpected success on a failed transport for {key}")
    print(f"{len(fleet_identity.MODELS)} SDK getters passed synthetic replies and transport timeouts.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    check(parser.parse_args().source.resolve())
    asyncio.run(run())
