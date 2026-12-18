"""Offline compatibility check for two separately versioned, unmerged worktrees.

Run with -I -B and the trusted, clean robotics checkout. Never reads an SDK,
a host configuration file, a real controller or a profile from the network.
"""

import argparse
import asyncio
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace as Box
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core import ProtocolError
from fleet.backends import BackendRegistry
from fleet.version_pin import VersionPin
from tests import test_preciseflex_identity as pf, test_robot_identity as ur
from tests import test_robot_status as status, test_rail_identity as rail, test_ufactory_identity as uf

ROBOTICS = "e0ffdaab6eaaaf6617398fae6ca041cb53cfda75"
_FILES = ("__init__", "core", "ports", "actuator", "twins", "tests/__init__", "tests/helpers", "tests/test_ports")
_PIN = "8d36081ec978def1558de50465873f957c5643481dd841544854cbe91404bb0b"
_X = {"xarm5": "ufactory-xarm-5", "xarm6": "ufactory-xarm-6", "xarm7": "ufactory-xarm-7",
      "lite6": "ufactory-lite-6", "uf850": "ufactory-ufactory-850"}
_LINKS = {"pf400": (302, 289), "pf400s": (225, 210)}
_PF_KEY = "brooks-automation-preciseflex-400"


def _check(value, reason):
    if not value:
        raise AssertionError(reason)


def _attach(root):
    # Pin all imported modules, including fixtures. Treat a revision change as
    # a review point. Use only a trusted checkout even if this check passes.
    if "robotics" in sys.modules:
        raise ValueError("run in a clean Python process")
    folder = root.resolve() / "robotics"
    digest = hashlib.sha256()
    for stem in _FILES:
        source = folder / (stem + ".py")
        if not source.is_file() or source.resolve() != source:
            raise ValueError("missing or redirected robotics source")
        digest.update(hashlib.sha256(source.read_bytes()).digest())
    if digest.hexdigest() != _PIN:
        raise ValueError("unreviewed robotics revision")
    sys.path.insert(0, str(folder.parent))
    try:
        from robotics import actuator, core, ports, twins
        from robotics.tests.test_ports import XBus
    finally:
        sys.path.pop(0)
    return Box(actuator=actuator, core=core, ports=ports, twins=twins, XBus=XBus)


def _sample(port):
    reading = port.read()
    port.profile.check(reading.pose)
    return reading


def _reject(exception, call):
    try:
        call()
    except exception:
        return
    raise AssertionError("the conflicting record was accepted")


def _compare_x(lab, registry, model):
    key = _X[model]
    profile, _ = lab.twins.fixture(model, with_track=model.startswith("xarm"))
    axis, kind, serial = uf.FIXTURES[key]
    api = lab.XBus(axis)
    api.device_type = kind
    api.get_robot_sn = Mock(return_value=(0, serial))
    port = lab.ports.XArm(profile, api)
    read = registry.readback(key).operation
    args = dict(host_confirmed_hall_id=key, expected_serial=serial)
    record = read(api, **args)
    _check(record["axis"] == len(_sample(port).pose.q) and record["device_type"] == lab.ports.U_TYPES[model]
           and record["serial_match"] is True and serial not in repr(record), "variant or redaction")
    # Right model with a different unit, then correct serial with a busy arm.
    api.get_robot_sn.return_value = (0, serial[:-1] + "9")
    _reject(ProtocolError, lambda: read(api, **args))
    api.get_robot_sn.return_value = (0, serial)
    api.state = (0, 1)
    _check(read(api, **args)["serial_match"], "missing serial comparison")
    _reject(lab.core.Hold, lambda: port.read())
    api.state = (0, 2)
    api.device_type = 9 if kind != 9 else 6
    _reject(ProtocolError, lambda: read(api, **args))
    _reject(lab.core.Hold, lambda: port.read())
    _check(not api.calls, "unexpected arm write")


async def _controller(registry, frame):
    session, writer, args = pf.fixture(_PF_KEY, frame)
    args.pop("hall_id")
    receipt = await registry.readback(_PF_KEY).operation(session, **args)
    writer.write.assert_called_once_with(b"version\n")
    return receipt


def _compare_pf(lab, registry, model):
    profile, _ = lab.twins.fixture(model, with_track=True)
    controller = VersionPin(_PF_KEY, "tcs_version", "3.0D5")
    _check(controller.compare(asyncio.run(_controller(registry, pf.D5))) == "match", "server version")
    _check(controller.compare(asyncio.run(_controller(registry, pf.D4))) == "version_changed", "server drift")
    driver, link_args = status.fixture(status.RAIL)
    cached = registry.readback(status.RAIL).operation
    _check(cached(driver, **link_args)["controller_serial_match"], "controller mismatch")
    a = Box(BASE=1, SHOULDER=2, ELBOW=3, WRIST=4, GRIPPER=5, RAIL=6)
    driver._recover_out_of_range = False
    driver.configuration.robot_type = 12
    k = Box(l1=_LINKS[model][0], l2=_LINKS[model][1])
    driver.configuration.arm = Box(kinematics=k)
    driver.gripper = Box(resource=Box(jaw_width=125), _firmware_units_to_mm=lambda x: 125 + x)
    driver.arm = Box(_request_speed=lambda: 5.0,
                     request_joint_state=lambda: {1: 300, 2: 0, 3: 180, 4: 180, 5: 0, 6: 100})
    port = lab.ports.PreciseFlex(profile, driver, a, lambda value: value)
    _check(_sample(port).pose.rail == 0.1, "rail mismatch")
    # TCS alone cannot select between standard and extended arms.
    k.l1, k.l2 = _LINKS["pf400s" if model == "pf400" else "pf400"]
    _reject(lab.core.Hold, lambda: port.read())
    driver.rail.configuration = None
    _reject(ProtocolError, lambda: cached(driver, **link_args))


def _compare_ur(lab, registry):
    def dashboard(bad):
        return asyncio.run(registry.readback(ur.UR5E).operation(
            ur._fake(ur.UR5E, invalid=bad), host_confirmed_hall_id=ur.UR5E, expected_serial=ur.SERIAL))
    report = dashboard(False)
    _check(report["model"] == "UR5e" and ur.SERIAL not in repr(report), "UR Dashboard identity")
    _reject(ProtocolError, lambda: dashboard(True))
    profile, pose = lab.twins.fixture("ur5e")
    rx = Box(isConnected=lambda: True, getRobotMode=lambda: 7, getSafetyMode=lambda: 1,
             getTimestamp=lambda: 9.0, getActualQ=lambda: pose.q, getActualQd=lambda: (0.0,) * 6)
    tx = Box(isConnected=lambda: True, isProgramRunning=lambda: True)
    port = lab.ports.UniversalRobots(profile, rx, tx)
    _check(_sample(port).tick == 9.0, "UR timestamp")
    rx.getTimestamp = Mock(side_effect=[9.0, 10.0])
    _reject(lab.core.Hold, lambda: port.read())


def _compare_fr(lab, registry):
    # Different SDKs. Equivalent synthetic timestamps cannot bind two real connections.
    prior, args = status.fixture(status.FR3)
    read = registry.readback(status.FR3).operation
    record = read(prior, **args)
    _check(record["state_time_match"] and record["freshness_verified"] is False, "FR3 snapshot")
    _reject(ProtocolError, lambda: read(status.fixture(status.FR3, fault=True)[0], **args))
    profile, pose = lab.twins.fixture("fr3")
    sdk = Box(RobotMode=Box(Idle=1))
    flags = Box(__getstate__=lambda: (False, False))
    state = Box(robot_mode=1, current_errors=flags, q=pose.q, dq=(0.0,) * 7,
                time=Box(to_sec=lambda: 7.5))
    port = lab.ports.Franka(profile, Box(state=state), sdk, Box(width=pose.gap))
    _check(_sample(port).tick == args["expected_state_time_s"], "FR3 time disagreement")
    flags.__getstate__ = lambda: (False, True)
    _reject(lab.core.Hold, lambda: port.read())


def _compare_accessories(lab, registry):
    profile, _ = lab.twins.fixture("xarm7", with_track=True)
    api = lab.XBus(7)
    api.linear_motor_status = {"status": 0}
    line = registry.readback(rail.KEY).operation
    record = line(api, host_confirmed_hall_id=rail.KEY, prior_status_reply=(0, 0))
    _check(record["cached_status"] == 0 and record["freshness_verified"] is False, "cached rail")
    port = lab.ports.XArm(profile, api)
    _check(_sample(port).pose.rail == 0.1, "xArm rail")
    api.track["error"] = 1
    _reject(lab.core.Hold, lambda: port.read())
    _check(not api.calls, "unexpected accessory write")

    hand, args = status.fixture(status.HAND_E)
    read = registry.readback(status.HAND_E).operation
    _check(read(hand, **args)["connection_state"] == "Operational", "Robotiq link")
    health = Box(reachable=True, active=True, needs_recover=False, has_major_fault=False, fault=Box(raw=lambda: 0))
    sdk = Box(profile_named=lambda name: Box(min_opening=0, max_opening=0.05),
              ConnectionState=Box(Operational=hand.connection_state()), get_health=lambda _: health,
              ObjectDetection=Box(AtRequestedPosition=3), get_state=lambda *_: Box(object_detection=3, opening_metres=0.04))
    base = lab.twins.Twin("ur5e")
    tool = lab.actuator.WithRobotiq(base, sdk=sdk, handle=hand, tool="hand_e",
                                   revision="sim-tool", sdk_pin=lab.actuator.SDK_PIN)
    _check(_sample(tool).pose.gap == 0.04, "Robotiq width")
    health.has_major_fault = True
    _reject(lab.core.Hold, lambda: tool.read())
    _check(base.writes == 0, "unexpected gripper write")


def _drift(lab, model):
    twin = lab.twins.Twin(model)
    host = lab.twins.Monitor(twin.profile)
    drive = host.drive(twin)
    pinned = host.identity
    drive.poll()
    drive.poll()
    _check(drive.reason is None, "initial check")
    for field in ("firmware", "sdk", "calibration"):
        host.identity = replace(pinned, **{field: "different-synthetic-revision"})
        _reject(lab.core.Hold, drive.poll)
        _check(drive.reason == "identity-change", "wrong reason for drift")
        host.identity = pinned
        drive.poll()
        _check(drive.reason == "two-readings-required", "premature recovery")
        drive.poll()
        _check(drive.reason is None and twin.writes == 0, "recovery failure")


def compare(root):
    lab, registry = _attach(root), BackendRegistry()
    _check(set(_X) == set(lab.ports.U_TYPES), "review the UFACTORY mappings")
    for model in _X:
        _compare_x(lab, registry, model)
    for model in _LINKS:
        _compare_pf(lab, registry, model)
    _compare_fr(lab, registry)
    _compare_ur(lab, registry)
    _compare_accessories(lab, registry)
    for model in lab.core.DOF:
        _drift(lab, model)
    pairs = {**_X, **dict.fromkeys(_LINKS, _PF_KEY), "fr3": status.FR3, "ur5e": ur.UR5E}
    return dict(evidence="synthetic_readbacks", robotics_source=ROBOTICS, hardware_runs=0, motion_commands=0,
                hall_id_by_arm_profile=pairs, unique_arm_entries=len(set(pairs.values())),
                accessory_entries=[rail.KEY, status.RAIL, status.HAND_E],
                profiles_with_separate_drift_tests=len(lab.core.DOF),
                held_and_recovered=3 * len(lab.core.DOF))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("robotics_checkout", type=Path, help="trusted local checkout of " + ROBOTICS)
    try:
        print(json.dumps(compare(cli.parse_args().robotics_checkout), indent=2, sort_keys=True))
    except ValueError as exc:
        cli.error(str(exc))
