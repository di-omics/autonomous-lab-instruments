"""Verify reviewed method signatures against trusted, unmodified local PyLabRobot source."""
import argparse
import asyncio
import importlib
import inspect
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import ProtocolError
from drivers.readbacks import binding_for, gen5_identity, highres_identity, inheco_status
from drivers.readbacks import fleet_identity, module_identity, reader_identity
from drivers.readbacks import ot2_modules, plr_status, vantastar_status


async def check_module_inventory():
    """Exercise the upstream response parser on an in-memory OT-2 only."""
    from pylabrobot.opentrons.api import OpentronsAPI
    from pylabrobot.opentrons.ot2.ot2 import OT2
    from unittest.mock import AsyncMock, Mock

    transport = Mock(spec_set=["request"])
    robot = OT2(host="fixture.invalid", io=transport)
    if robot.io is not transport or not isinstance(robot._api, OpentronsAPI):
        raise ValueError("unexpected OT-2 transport or API")
    robot._connected = True  # In-memory transport only. Never call connect or setup.
    count = 0
    for key, (family, models) in ot2_modules.MODELS.items():
        for model in models:
            for fault in (False, True):
                row = dict(id="simulated", serialNumber="SN-002" if fault else "SN-001",
                           moduleType=family, moduleModel=model)
                transport.request = AsyncMock(return_value={"data": [row]})
                try:
                    receipt = await binding_for(key).operation(robot, host_confirmed_hall_id=key,
                                                              expected_model=model, expected_serial="SN-001")
                except ProtocolError:
                    if not fault:
                        raise
                else:
                    if fault or receipt["hall_id"] != key or receipt["model"] != model:
                        raise ValueError(f"unexpected module identity result for {key}")
                transport.request.assert_awaited_once_with("GET", "/modules")
                count += 1
    print(f"{count} in-memory OT-2 inventory checks passed with the pinned upstream parser.")


def identity_checks():
    """Keep overlapping routes and multiple methods for the same Hall ID separate."""
    for source in (fleet_identity, reader_identity, module_identity):
        for key, query in sorted(source.MODELS.items()):
            qual = query.cls
            if source is module_identity:
                if not qual.startswith("pylabrobot."):
                    continue
                qual = qual[len("pylabrobot."):]
            yield source.__name__.split(".")[-1], key, qual, query.method
    yield ("robot_identity", "brooks-automation-preciseflex-3400",
           "legacy.arms.precise_flex.pf_3400.PreciseFlex3400Backend", "get_version")
    for method in ("request_robot_type", "request_controller_serial", "request_gpl_version"):
        yield ("robot_identity", "brooks-automation-preciseflex-400",
               "brooks.precise_flex.driver.master.PreciseFlexDriver", method)


def check_signature(root, source, key, qual, method):
    module, _, name = qual.rpartition(".")
    cls = getattr(importlib.import_module("pylabrobot." + module), name)
    label = f"[{source}] {key} {method}"
    if cls.__module__ + "." + cls.__qualname__ != "pylabrobot." + qual:
        raise ValueError(f"wrong class for {label}")
    fn = inspect.unwrap(getattr(cls, method))
    if not inspect.iscoroutinefunction(fn):
        raise ValueError(f"unexpected SDK signature for {label}")
    args = (2,) if method in {"request_device_info", "request_incubator_type"} else ()
    kwargs = {}
    if key == vantastar_status.HALL_ID:
        kwargs["retries"] = 1
    if key == "formulatrix-lc3-chip-carousel":
        kwargs["board"] = 12
    inspect.signature(fn).bind(None, *args, **kwargs)
    path = Path(inspect.getfile(fn)).resolve().relative_to(root)
    print(label, f"{path}:{inspect.getsourcelines(fn)[1]}")


def check(root):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()
    if (git("rev-parse", "HEAD") != plr_status.PIN
            or git("status", "--porcelain", "--", "pylabrobot")):
        raise ValueError("provide a clean, pinned PyLabRobot source checkout")
    sys.path.insert(0, str(root))
    models = {key: (q.cls, q.method) for key, q in plr_status.MODELS.items()}
    models.update({key: ("agilent.biotek." + cls, "request_serial_number")
                   for key, cls in gen5_identity._READER_TYPES.items()})
    models.update({key: (q.cls, q.method) for key, q in inheco_status.MODELS.items()
                   if q.method != "hid.Device.serial"})
    models.update({key: (f"high_res.sample_storage.{q.module}.{q.product}", "request_version")
                   for key, q in highres_identity.MODELS.items()})
    models.update({key: ("opentrons.ot2.ot2.OT2", "list_connected_modules") for key in ot2_modules.MODELS})
    models[vantastar_status.HALL_ID] = ("bmg_labtech.vantastar.driver.master.VANTAstarDriver", "request_status")
    for key, (qual, method) in sorted(models.items()):
        check_signature(root, "catalog", key, qual, method)
    additional = list(identity_checks())
    for route in additional:
        check_signature(root, *route)
    print(f"{len(models)} catalog and {len(additional)} additional identity signature checks passed. "
          "Hall IDs and methods can repeat. No instrument requests.")
    asyncio.run(check_module_inventory())


if __name__ == "__main__":
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("source", type=Path)
    check(arg.parse_args().source.resolve())
