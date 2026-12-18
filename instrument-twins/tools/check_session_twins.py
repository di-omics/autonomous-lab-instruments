"""Run a sequence of synthetic status replies through pinned SDK methods for ten profiles.

No device initialization, ports, network, samples or real run records. Only the
transport stub has state. The command parser below the SDK hook is out of scope.
"""
import argparse
import asyncio
from importlib import import_module
import inspect
import json
import logging
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
from xml.etree.ElementTree import Element, SubElement

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import ProtocolError, TransportTimeout
from drivers.readbacks import binding_for, session_status as ss
from drivers.readbacks.plr_status import PIN


class ReplyStream:
    """Replay in order. A retry or extra call consumes the next reply and fails the check."""
    def __init__(self, replies):
        self.replies = list(replies)
        self.count = 0

    async def __call__(self, *args, **kwargs):
        self.count += 1
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


def blank(cls_name):
    mod, name = cls_name.rsplit(".", 1)
    cls = getattr(import_module("pylabrobot." + mod), name)
    if cls.__module__ + "." + cls.__qualname__ != "pylabrobot." + cls_name:
        raise ValueError("wrong SDK class")
    return object.__new__(cls)


def xml(state):
    result = Element("Result")
    SubElement(result, "Status").text = state
    return result


def scenario(key):
    q = ss.MODELS[key]
    device = blank(q.cls)
    kw = dict(host_confirmed_hall_id=key)
    if key == ss.VANTAGE_20:
        kw["arm_status_confirmed"] = True
    field, value, normal, fault = {
        ss.STAR_WASH: ("station_1_configured", True, {"kb": 0x10, "kp": 8}, {"kb": 0x20, "kp": 8}),
        ss.STAR: ("sdk_initialized", True, {"qw": 1}, None),
        ss.VANTAGE: ("arm_initialized", True, {"qw": 1}, None),
        ss.VANTAGE_20: ("arm_initialized", True, {"qw": 1}, {"qw": 0}),
        ss.NIMBUS: ("sdk_lock_flag", False, {"locked": False}, {}),
        ss.HHC: ("edge_c", 3.0, "+0020+0030", "invalid"),
        ss.HHS: ("middle_c", 2.0, "rt+0020 +0030", "rt+nan +0030"),
        ss.EVO: ("configured_count", 8, {"data": [8]}, {"data": [4]}),
        ss.GRINDER: ("state", "Standby", "Standby", "Not Standby"),
        ss.PRESTO: ("state", "Idle", xml("Idle"), xml("Unknown")),
        ss.HERAEUS: ("transfer_sensor_positive", True, "1", "malformed"),
    }[key]
    replies = [normal, fault, asyncio.TimeoutError(), normal]
    # This SDK performs its own type check on each HHC read.
    if key == ss.HHC:
        replies = [r for response in replies for r in ("Hamilton Heater Cooler", response)]
    stream = ReplyStream(replies)
    if key == ss.PRESTO:
        kw["expected_serial"] = "S123"
    if key in (ss.HHS, ss.HHC, ss.STAR_WASH):
        kw["module_index"] = 1
    if key == ss.HHS:
        device.index = 1
        device.interface = SimpleNamespace(send_hhs_command=stream)
    elif key == ss.HERAEUS:
        device._send_command = stream
    elif key == ss.GRINDER:
        device._command = stream
    elif key == ss.PRESTO:
        device._setup_finished = True
        device.instrument = "KingFisher Presto"
        device._position_generation = 0
        device.serial = "S123"
        device._connection = SimpleNamespace(command=stream)
    elif key == ss.EVO:
        device.backend = blank(ss._EVO + "EVOBackend")
        device.backend.liha = device
        device.backend.send_command = stream
        device.module = device.backend.LIHA
        kw["expected_count"] = 8
    else:
        device.send_command = stream
        if key == ss.NIMBUS:
            device._door_lock_address = 1
    return device, kw, field, value, stream


async def replay():
    rows = {}
    for key, q in ss.MODELS.items():
        device, kw, field, expected, stream = scenario(key)
        signature = inspect.signature(getattr(device, q.method))
        signature.bind(*((1,) if key == ss.HHC else ()))
        outcomes = []
        for index, want in enumerate(("match", "reject", "timeout", "match"), 1):
            try:
                receipt = await binding_for(key).operation(device, **kw)
            except TransportTimeout:
                got = "timeout"
            except ProtocolError:
                got = "reject"
            else:
                if (receipt["hall_id"] != key or receipt["hardware_verified"] is not False
                        or receipt[field] != expected or type(receipt[field]) is not type(expected)):
                    raise ValueError("incorrect receipt for " + key)
                got = "match"
            if got != want or stream.count != index * (2 if key == ss.HHC else 1):
                raise ValueError(f"{key} step {index} gave {got}, expected {want}, reads {stream.count}")
            outcomes.append(got)
        rows[key] = outcomes
    return {"sdk": PIN, "hardware_runs": 0, "evidence": "synthetic_sdk_replies",
            "cases": sum(map(len, rows.values())), "models": rows}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    root = p.parse_args().source.resolve()

    def git(*args):
        return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()

    if git("rev-parse", "HEAD") != PIN or git("status", "--porcelain", "--", "pylabrobot"):
        raise ValueError("use a clean, trusted PyLabRobot checkout at the pinned version")
    sys.path.insert(0, str(root))
    # The intentionally malformed synthetic lock reply triggers an SDK log.
    logging.getLogger("pylabrobot.legacy.liquid_handling.backends.hamilton.nimbus_backend").setLevel(logging.CRITICAL)
    print(json.dumps(asyncio.run(replay()), sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
