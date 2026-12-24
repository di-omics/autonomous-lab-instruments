"""Headless MuJoCo contact fixtures. Independent of the arm SDK and its kinematics."""

import json
import math

import mujoco as mj
import numpy as np

from .transfer import PLATE

HEIGHT = 0.01435
DT = 0.001


def _engine(world, controls=""):
    xml = f"""<mujoco>
    <option timestep="{DT}" integrator="implicitfast" cone="elliptic" iterations="50"/>
    <default><geom solref="0.003 1" solimp="0.95 0.99 0.001" friction="0.8 0.003 0.0001"/></default>
    <worldbody>{world}</worldbody><actuator>{controls}</actuator></mujoco>"""
    model = mj.MjModel.from_xml_string(xml)
    state = mj.MjData(model)
    mj.mj_forward(model, state)
    return model, state


def _touches(d, geom):
    touching = set()
    for contact in d.contact:
        a, b = contact.geom
        if a == geom:
            touching.add(b)
        if b == geom:
            touching.add(a)
    return touching


def _smooth(n):
    for i in range(1, n + 1):
        t = i / n
        yield t**3 * (10 + t * (6 * t - 15))


def plate(
    grip="side",
    *,
    dx=0.0,
    dy=0.0,
    yaw=0.0,
    support=True,
    weak=False,
    stuck=False,
    clearance=0.00075,
):
    """Move a free box with two force-limited slide joints on an ideal XYZ carriage.

    The destination is at x=0.2. Offset the fixture to model a registration error.
    A jammed release keeps the fingers engaged. No welds or pose resets.
    """
    if grip not in ("side", "end"):
        raise ValueError("grip")
    long, short = PLATE
    axis = (0, 1, 0) if grip == "side" else (1, 0, 0)
    span = short if grip == "side" else long
    size = "0.024 0.002 0.003" if grip == "side" else "0.002 0.024 0.003"
    floor = (
        '<geom name="floor" type="box" size="0.068 0.047 0.002" pos="0 0 -0.002"/>'
        if support
        else ""
    )
    world = f"""
    <geom name="source" type="box" size="0.072 0.05 0.002" pos="0 0 -0.002"/>
    <geom name="catch" type="plane" size="1 1 0.1" pos="0 0 -0.08"/>
    <body name="nest" pos="{0.2 + dx} {dy} 0" quat="{math.cos(yaw / 2)} 0 0 {math.sin(yaw / 2)}">
      {floor}
      <geom name="L" type="box" size=".001 .047 .002" pos="{-long / 2 - clearance - 0.001} 0 .002"/>
      <geom name="R" type="box" size=".001 .047 .002" pos="{long / 2 + clearance + 0.001} 0 .002"/>
      <geom name="F" type="box" size=".068 .001 .002" pos="0 {-short / 2 - clearance - 0.001} .002"/>
      <geom name="B" type="box" size=".068 .001 .002" pos="0 {short / 2 + clearance + 0.001} .002"/>
    </body>
    <body name="plate" pos="0 0 {HEIGHT / 2}">
      <freejoint/><geom name="object" type="box" mass=".08" size="{long / 2} {short / 2} {HEIGHT / 2}"/>
    </body>
    <body name="slide" pos="0 0 .010">
      <joint type="slide" name="x" axis="1 0 0" damping="80"/>
      <joint type="slide" name="z" axis="0 0 1" damping="80"/>
      <inertial pos="0 0 0" mass=".25" diaginertia=".001 .001 .001"/>
    """
    controls = '<position joint="x" kp="18000"/><position joint="z" kp="18000"/>'
    for sign, label in ((-1, "left"), (1, "right")):
        offset = span / 2 + 0.006
        x, y, _ = (sign * i * offset for i in axis)
        world += f"""<body pos="{x} {y} 0">
           <joint name="{label}" type="slide" axis="{-sign * axis[0]} {-sign * axis[1]} 0" damping="12"/>
           <geom name="{label}" type="box" size="{size}" mass="0.02"/>
        </body>"""
        force = 0.15 if weak else 5
        controls += f'<position joint="{label}" kp="4000" forcerange="-5 {force}"/>'
    m, d = _engine(world + "</body>", controls)

    def gid(name):
        return m.geom(name).id

    obj = gid("object")
    pads = {gid("left"), gid("right")}
    rim = {gid(k) for k in ("L", "R", "F", "B")}
    rim_hit = False

    def stage(seconds, x, z, bite):
        nonlocal rim_hit
        before = d.ctrl.copy()
        delta = np.asarray((x, z, bite, bite)) - before
        for u in _smooth(round(seconds / DT)):
            d.ctrl[:] = before + u * delta
            mj.mj_step(m, d)
            if d.xpos[m.body("plate").id, 0] > 0.1:
                rim_hit |= bool(rim & _touches(d, obj))

    def retained():
        return pads.issubset(_touches(d, obj))

    def seated():
        touched = _touches(d, obj)
        return (
            support
            and gid("floor") in touched
            and not rim_hit
            and abs(d.body("plate").xpos[2] - HEIGHT / 2) < 0.0005
            and d.body("plate").xmat[8] > 0.9999
        )

    stage(0.2, 0, 0, 0.0054)
    stage(0.35, 0, 0.035, 0.0054)
    if not retained() or d.body("plate").xpos[2] < 0.035:
        return "lost-grip"
    stage(0.85, 0.2, 0.035, 0.0054)
    if not retained():
        return "lost-grip"
    stage(0.4, 0.2, 0, 0.0054)
    stage(0.08, 0.2, 0, 0.0054)
    if rim_hit:
        return "rim-contact"
    if not seated() or not retained():
        return "no-support"
    stage(0.2, 0.2, 0, 0.0054 if stuck else 0)
    if _touches(d, obj) & pads:
        return "stuck"
    stage(0.3, 0.2, 0.035, 0)
    if not seated() or np.linalg.norm(d.qvel[:3]) > 0.001:
        return "unsettled"
    return "seated"


def weigh(*, stroke=0.0, aim=0.0, leak=False, gain=1.0):
    """An ideal wrist pushes a scoop under six loose inert beads and tips into a cup.

    The tray has a backstop. A spring-supported cup measures net load. Count
    individual bodies separately to catch a stable but incomplete transfer.
    """
    mass = 0.0002
    n = 6
    width = 0.032
    spring = 350.0
    world = f"""
    <geom name="table" type="box" pos="0 0 -.001" size=".1 .09 .001"/>
    <geom name="stop" type="box" pos=".009 0 .005" size=".001 .08 .005"/>
    <geom name="catch" type="plane" pos="0 0 -.06" size="1 1 .1"/>
    <body name="scoop" mocap="true" pos="-.06 0 .0003">
       <geom type="box" size=".022 {width} .0002" friction=".2 .001 .001"/>
       <geom type="box" size=".001 {width} .008" pos="-.021 0 .008"/>
       <geom type="box" size=".022 .001 .008" pos="0 {width} .008"/>
       <geom type="box" size=".022 .001 .008" pos="0 {-width} .008"/>
    </body>
    <body name="cup" pos=".2 0 0" gravcomp="1">
       <joint name="scale" type="slide" axis="0 0 1" stiffness="{spring}" damping="5"/>
       <inertial pos="0 0 0" mass=".04" diaginertia=".0001 .0001 .0001"/>
       <geom type="box" size=".04 .04 .002" pos="0 0 -.002"/>
       <geom type="box" size=".001 .04 .015" pos="-.04 0 .015"/>
       <geom type="box" size=".001 .04 .015" pos=".04 0 .015"/>
       <geom type="box" size=".04 .001 .015" pos="0 -.04 .015"/>
       <geom type="box" size=".04 .001 .015" pos="0 .04 .015"/>
    </body>
    """
    for i in range(n):
        y = (i - 2.5) * 0.009
        if leak and i == 0:
            y = -0.056
        world += f"""<body name="b{i}" pos="0 {y} .003">
        <freejoint/><geom type="sphere" size=".003" mass="{mass}" friction=".22 .000005 .000002"/>
        </body>"""
    m, d = _engine(world)

    def beads():
        return np.array([d.body(f"b{i}").xpos for i in range(n)])

    def reading():
        return -float(d.joint("scale").qpos[0]) * spring / 9.81 * 1000

    def travel(end, seconds):
        start = d.mocap_pos[0].copy()
        initial = 2 * math.atan2(d.mocap_quat[0, 2], d.mocap_quat[0, 0])
        delta = np.asarray(end[:3]) - start
        for u in _smooth(round(seconds / DT)):
            angle = initial + u * (end[3] - initial)
            d.mocap_pos[0, :] = start + u * delta
            d.mocap_quat[0, :] = (math.cos(angle / 2), 0, math.sin(angle / 2), 0)
            mj.mj_step(m, d)

    mj.mj_step(m, d, nstep=200)
    tare = reading()
    travel((-0.015 + stroke, 0, 0.0003, 0), 0.75)
    travel((-0.015 + stroke, 0, 0.075, -0.16), 0.55)
    picked = int(sum(beads()[:, 2] > 0.05))
    if picked != n:
        return dict(picked=picked, caught=0, net_g=None, status="short-pickup")
    travel((0.179, aim, 0.075, -0.16), 1.5)
    travel((0.179, aim, 0.075, 1.2), 0.55)
    travel((0.179, aim, 0.12, 1.2), 0.4)
    samples = []
    for _ in range(3):
        mj.mj_step(m, d, nstep=130)
        samples.append(gain * (reading() - tare))
    xyz = beads()
    inside = (
        (abs(xyz[:, 0] - 0.2) < 0.039) & (abs(xyz[:, 1]) < 0.039) & (abs(xyz[:, 2] - 0.003) < 0.001)
    )
    caught = int(sum(inside))
    if caught != picked:
        reason = "spill"
    elif (
        max(samples) - min(samples) > 0.01 or max(abs(g - 1000 * mass * n) for g in samples) > 0.02
    ):
        reason = "mass-mismatch"
    else:
        reason = "weighed"
    return dict(picked=picked, caught=caught, net_g=round(samples[-1], 5), status=reason)


def check():
    results = {}
    for grip in ("side", "end"):
        for trial, kw, expected in (
            ("nominal", {}, "seated"),
            ("small-offset", {"dx": 0.00025}, "seated"),
            ("transverse", {"dy": -0.00025}, "seated"),
            ("offset", {"dx": 0.002}, "rim-contact"),
            ("yaw", {"yaw": 0.024}, "rim-contact"),
            ("no-floor", {"support": False}, "no-support"),
            ("weak", {"weak": True}, "lost-grip"),
            ("jammed", {"stuck": True}, "stuck"),
        ):
            actual = plate(grip, **kw)
            if actual != expected:
                raise RuntimeError((grip, trial, expected, actual))
            results[grip + "/" + trial] = actual
    for trial, kw, expected in (
        ("full", {}, "weighed"),
        ("spill", {"aim": 0.05}, "spill"),
        ("short", {"stroke": -0.04}, "short-pickup"),
        ("missing", {"leak": True}, "short-pickup"),
        ("gain", {"gain": 1.1}, "mass-mismatch"),
    ):
        actual = weigh(**kw)
        if actual["status"] != expected or (trial == "full" and abs(actual["net_g"] - 1.2) > 0.02):
            raise RuntimeError((trial, expected, actual))
        results["beads/" + trial] = actual
    return results


if __name__ == "__main__":
    print(json.dumps(check(), indent=2))
