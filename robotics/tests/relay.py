"""Offline plate relay and weighing with a single free body. No external device handles."""

import argparse
import json
import xml.etree.ElementTree as ET
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

import mujoco as mj
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

from robotics.contact import DT, HEIGHT, _engine, _touches
from robotics.core import Drive, Hold, Pose, Step, require
from robotics.ports import XArm, Yam
from robotics.transfer import PLATE, Frame, Job, Route, Sensors, Transfer
from robotics.twins import Clock, Monitor, fixture

from .sdk_checks import local_yam_models, xarm_fixture

MODEL_SHA256 = "ac6b369e0b9c5abdaca55d2c6c048102f2e1133bf550b059a8622afa4b9da433"
RACK, NEST, INLET = -0.104, 0.0, 0.104
FLOOR = 0.09
LEVEL = FLOOR + 0.010
LIFT = 0.030
X = 0.420
STATIONS = {"rack": RACK, "nest": NEST, "inlet": INLET}


def xarm_model(path):
    """Read just the arm frames and joint limits. The upstream hand is not a BIO G2."""
    data = path.read_bytes()
    require(sha256(data).hexdigest() == MODEL_SHA256, "xarm-model")
    base = ET.fromstring(data).find("worldbody/body")
    end = base.find(".//body[@name='link7']")
    end.remove(end.find("body"))
    # Hypothetical parallel-jaw fixture. Restore the arm base to the common bench.
    ET.SubElement(end, "site", name="grasp_site", pos="0 0 .172")
    base.set("pos", "0 0 0")
    base.attrib.pop("childclass")
    for body in base.iter("body"):
        for geom in body.findall("geom"):
            body.remove(geom)
    for joint in base.iter("joint"):
        joint.attrib.pop("class")
        joint.set("range", joint.get("range", "-6.28319 6.28319"))
    source = (
        '<mujoco><compiler angle="radian"/><worldbody>'
        + ET.tostring(base, encoding="unicode")
        + "</worldbody></mujoco>"
    )
    return mj.MjModel.from_xml_string(source)


class Kinematics:
    """Solve the given rigid tool frame, with xArm joint 3 fixed for redundancy."""

    def __init__(self, m, yam):
        self.model, self.data = m, mj.MjData(m)
        self.n = 6 if yam else 7
        self.limits = m.jnt_range[: self.n].copy()
        self.rot = np.eye(3) if yam else np.diag([-1.0, -1.0, 1.0])
        self.offset = np.zeros(3) if yam else np.array([0.87, 0, 0])
        self.level = (
            np.array([[0, -1, 0], [-1, 0, 0], [0, 0, -1]]) if yam else np.diag([-1.0, 1.0, -1.0])
        )
        self.free = [0, 1, 2, 3, 4, 5] if yam else [0, 1, 3, 4, 5, 6]
        self.q = np.array(
            [0, 2.1, 2.0, -1.43, 0, 0] if yam else [0, -0.247, 0, 0.909, 0, 1.15644, 0]
        )

    def forward(self, q):
        self.data.qpos[: self.n] = q
        mj.mj_fwdPosition(self.model, self.data)
        # Cartesian frame of the tool in world coordinates
        site = self.data.site("grasp_site")
        return self.rot @ site.xpos + self.offset, self.rot @ site.xmat.reshape(3, 3) @ self.level.T

    def solve(self, y, lift):
        target = np.array([X, y, LEVEL + lift])

        def residual(values):
            self.q[self.free] = values
            pos, rot = self.forward(self.q)
            return np.r_[pos - target, 0.1 * Rotation.from_matrix(rot).as_rotvec()]

        result = least_squares(
            residual, self.q[self.free], bounds=self.limits[self.free].T, gtol=1e-12
        )
        require(result.success and np.linalg.norm(residual(result.x)) < 1e-7, "ik")
        return tuple(map(float, self.q))

    def route(self, source, target, opening, width):
        hover = self.solve(source, LIFT)
        at = self.solve(source, 0)
        above = self.solve(target, LIFT)
        landed = self.solve(target, 0)
        return Route(Pose(hover, opening), at, hover, above, landed, above, width)


class Bench:
    """A free payload, force-limited pads and position servos that track the tool frames."""

    def __init__(self, *, missing=None, shift=0.0, weak=None, weigh=None, mass_g=10.0, bias_g=0.0):
        self.scale = {"yam": "nest", "xarm7": "inlet", None: None}[weigh]
        self.bias_g = bias_g
        length, width = {"yam": (0.06, 0.04), "xarm7": (0.10, 0.06), None: PLATE}[weigh]
        start_y = NEST if weigh == "xarm7" else RACK
        mass = mass_g / 1000 if weigh else 0.08
        world = f"""
        <geom type="plane" name="catch" size="1 1 0.1" pos="0 0 -0.1"/>
        <body name="plate" pos="{X} {start_y} {FLOOR + HEIGHT / 2}">
            <freejoint/><geom type="box" name="plate" mass="{mass}" size="{length / 2} {width / 2} {HEIGHT / 2}"/>
        </body>"""
        for name, y in STATIONS.items():
            x = X + (shift if name == "inlet" else 0)
            if name != missing:
                world += f'<geom name="{name}" type="box" size=".065 .044 .002" pos="{x} {y} {FLOOR - 0.002}"/>'
            if name != "rack" and not weigh:
                margin = 0.00075 if name == "inlet" else 0.0015
                for sign in (-1, 1):
                    world += f'<geom type="box" name="rim{x}-{y}-{sign}-a" size=".001 .045 .0015" pos="{x + sign * (PLATE[0] / 2 + margin + 0.001)} {y} {FLOOR + 0.0015}"/>'
                    world += f'<geom type="box" name="rim{x}-{y}-{sign}-b" size=".066 .001 .0015" pos="{x} {y + sign * (PLATE[1] / 2 + margin + 0.001)} {FLOOR + 0.0015}"/>'
        controls = ""
        self.gaps = {"yam": 0.095, "xarm7": 0.150}
        self.origin = {}
        self.offset = {}
        for i, (arm, opening) in enumerate(self.gaps.items()):
            y = RACK if arm == "yam" else NEST if weigh == "xarm7" else INLET
            self.origin[arm] = np.array([X, y, LEVEL + LIFT])
            self.offset[arm] = i * 8
            world += f"""<body name="{arm}" gravcomp="1" pos="{X} {y} {LEVEL + LIFT}">
            <inertial mass="1" pos="0 0 0" diaginertia=".01 .01 .01"/>"""
            for kind, kp, kv in (("slide", 25000, 300), ("hinge", 200, 3)):
                for index, axis in enumerate(("1 0 0", "0 1 0", "0 0 1")):
                    name = f"{arm}{kind}{index}"
                    world += f'<joint name="{name}" type="{kind}" axis="{axis}"/>'
                    controls += f'<position joint="{name}" kp="{kp}" kv="{kv}"/>'
            for sign, label in ((-1, "left"), (1, "right")):
                axis = (0, sign) if arm == "yam" else (sign, 0)
                size = ".022 .002 .0025" if arm == "yam" else ".002 .022 .0025"
                x, y = (v * (opening / 2 + 0.002) for v in axis)
                name = arm + label
                world += f"""<body gravcomp="1" pos="{x} {y} 0">
                    <joint name="{name}" type="slide" axis="{-axis[0]} {-axis[1]} 0" damping="12"/>
                    <geom name="{name}" type="box" size="{size}" mass=".02"/>
                </body>"""
                force = 0.12 if weak == arm else 5
                controls += f'<position joint="{name}" kp="4000" forcerange="-5 {force}"/>'
            world += "</body>"
        self.m, self.d = _engine(world, controls)
        self.m.opt.impratio = 20
        self.rims = {i for i in range(self.m.ngeom) if self.m.geom(i).name.startswith("rim")}
        self.shift = shift
        self.struck = False
        self.wait()

    def touches(self):
        return _touches(self.d, self.m.geom("plate").id)

    def held(self, arm):
        touch = self.touches()
        return all(self.m.geom(arm + side).id in touch for side in ("left", "right"))

    def rests(self, name):
        floor = mj.mj_name2id(self.m, mj.mjtObj.mjOBJ_GEOM, name)
        return floor >= 0 and floor in self.touches()

    def step(self):
        mj.mj_step(self.m, self.d)
        self.struck |= bool(self.touches() & self.rims)

    def weigh_g(self):
        # Resolve only the upward force on the receiver from the free test weight.
        platform = self.m.geom(self.scale).id
        payload = self.m.geom("plate").id
        net = 0.0
        for i, c in enumerate(self.d.contact):
            if set(c.geom) == {platform, payload}:
                force = np.zeros(6)
                mj.mj_contactForce(self.m, self.d, i, force)
                direction = 1 if c.geom[0] == platform else -1
                net += direction * (c.frame.reshape(3, 3).T @ force[:3])[2]
        return float(1000 * net / -self.m.opt.gravity[2]) + self.bias_g

    def wait(self):
        self.readings = []
        for i in range(1, 121):
            self.step()
            if self.scale and i % 40 == 0:
                self.readings.append(self.weigh_g())

    def replay(self, k, arm, samples, seconds):
        """Track the arm FK between samples, while the plate evolves freely."""
        n = round(seconds / DT / (len(samples) - 1))
        require(n > 0, "samples")
        i = self.offset[arm]
        ctrl = self.d.ctrl[i : i + 8]
        for b in samples[1:]:
            pos, rot = k.forward(b.q)
            orientation = Rotation.from_matrix(rot).as_euler("XYZ")
            # Fixed pad compliance of one millimetre per side under compression.
            close = (self.gaps[arm] - b.gap) / 2 + 0.001
            target = np.r_[pos - self.origin[arm], orientation, close, close]
            delta = (target - ctrl) / n
            for _ in range(n):
                ctrl += delta
                self.step()
        self.wait()
        wrist = self.d.body(arm)
        require(
            np.linalg.norm(wrist.xpos - pos) < 0.00025
            and np.linalg.norm(wrist.xmat.reshape(3, 3) - rot) < 0.004,
            "wrist-tracking",
        )

    def snapshot(self):
        return tuple(self.d.body("plate").xpos), self.d.body("plate").xmat.copy()

    def observe(self, transfer, clock, seq):
        """Estimate location from plate coordinates, support and grip from contacts."""
        job = transfer.job
        arm = transfer.profile.identity.model
        clock.sleep(0.12)
        (x, y, z), rot = self.snapshot()
        nearest = min(STATIONS, key=lambda k: abs(y - STATIONS[k]))
        high = z > FLOOR + HEIGHT / 2 + LIFT / 2
        at = "tool" if high else nearest
        side = job.source if transfer.phase in ("approach", "grip", "lift", "carry") else job.target
        appropriate_height = FLOOR + HEIGHT / 2 + (LIFT if high else 0)
        supported = self.rests(nearest)
        held = self.held(arm)
        # A synthetic pose observation, without injecting a desired outcome.
        stamp = clock.now()
        record = np.r_[self.d.time, x, y, z, rot].tobytes()
        digest = sha256(record).hexdigest()
        vision = dict(
            sha256=digest,
            item=job.item,
            at=at,
            visible=bool(rot[8] > 0.9999 and abs(z - appropriate_height) < 0.001),
            confidence=0.99,
            dx_m=float(x - X),
            dy_m=float(y - STATIONS[side]),
            yaw_rad=float(np.arctan2(rot[3], rot[0])),
            uncertainty_m=0.0001,
        )
        frame = Frame(
            transfer.ticket,
            "fixture",
            "geometry-v1",
            job.frame,
            seq,
            stamp,
            digest,
            json.dumps(vision),
        )
        rim_force = 0.0
        for index, contact in enumerate(self.d.contact):
            if self.rims.intersection(contact.geom):
                force = np.zeros(6)
                mj.mj_contactForce(self.m, self.d, index, force)
                rim_force += float(force[0])
        stable = bool(np.linalg.norm(self.d.qvel[:3]) < 0.001)
        sensors = Sensors(
            transfer.ticket,
            seq,
            stamp,
            job.item,
            job.source,
            job.target,
            stable and not self.struck,
            at != job.source,
            at != job.target,
            supported,
            held,
            rim_force,
            tuple((stamp - (2 - i) * 0.04, value) for i, value in enumerate(self.readings)),
        )
        return frame, sensors


class Coupled:
    """Mirror an SDK simulation's dispatched targets into the independent contact model."""

    def __init__(self, bench, port, k):
        self.bench, self.base, self.k = bench, port, k
        self.profile = port.profile
        self.read = port.read
        self.validate = port.validate
        self.writes = 0

    def write(self, channel, step, authorize, clock, sleep):
        arm = self.profile.identity.model
        if arm == "yam":
            with patch.object(
                self.base.robot, "command_joint_pos", wraps=self.base.robot.command_joint_pos
            ) as send:
                self.base.write(channel, step, authorize, clock, sleep)
                require(send.call_count == 100, "yam-stream")
                samples = [step.start]
                for call in send.call_args_list:
                    q = call.args[0]
                    samples.append(
                        Pose(tuple(map(float, q[:-1])), float(q[-1]) * self.profile.gap[1])
                    )
        else:
            self.base.write(channel, step, authorize, clock, sleep)
            reached = self.read().pose
            # The controller double supplies endpoints only. Interpolate a hypothetical path.
            samples = []
            for t in np.linspace(0, 1, 101):
                u = t**3 * (10 + t * (-15 + 6 * t))
                q = tuple(a + u * (b - a) for a, b in zip(step.start.q, reached.q))
                samples.append(Pose(q, step.start.gap + u * (reached.gap - step.start.gap)))
            sleep(step.seconds)
        require(self.profile.close(self.read().pose, step.end), "sdk-target")
        self.writes += 1
        self.bench.replay(self.k, arm, samples, step.seconds)


def study(path, **fault):
    from i2rt.robots.get_robot import get_yam_robot
    from i2rt.robots.sim_robot import SimRobot

    with local_yam_models():
        robot = get_yam_robot(sim=True)
        require(type(robot) is SimRobot, "simulation-only")
        try:
            return _relay(path, robot, **fault)
        finally:
            robot.close()


def _relay(path, robot, **fault):
    bench = Bench(**fault)
    completed = None
    clock = Clock()
    result = {}
    weighing = fault.get("weigh")
    for yam in (True, False) if not weighing else (weighing == "yam",):
        name = "yam" if yam else "xarm7"
        k = Kinematics(robot._model if yam else xarm_model(path), yam)
        source, target = ("rack", "nest") if yam else ("nest", "inlet")
        span = (0.04 if yam else 0.10) if weighing else PLATE[1 if yam else 0]
        width = span if yam else round(span, 3)
        r = k.route(STATIONS[source], STATIONS[target], bench.gaps[name], width)
        # Initialize only offline simulators. Neither SDK opens a transport.
        axes = tuple(tuple(map(float, row)) for row in k.limits)
        if yam:
            p = replace(fixture(name)[0], axes=axes, gap=(0.0, bench.gaps[name]))
            robot.command_joint_pos(np.array([*r.start.q, 1.0]))
            adapter = Yam(p, robot)
        else:
            p, _, api, _ = xarm_fixture(7)
            p = replace(p, identity=replace(p.identity, unit="sim-B"), axes=axes, rail=None)
            api.arm.arm_cmd.joints = list(r.start.q if weighing else r.clear)
            adapter = XArm(p, api)
        port = Coupled(bench, adapter, k)
        job = Job(
            name,
            "mock-1",
            source,
            target,
            "weigh" if weighing else "handoff" if yam else "inlet",
            "fixture",
            "geometry-v1",
            p.identity.calibration,
            r,
            span,
            10.0 if weighing else None,
        )
        # Each arm parks at the outer station while its counterpart uses the nest.
        park = Step(name + "/transit", Pose(r.clear, r.start.gap), r.start, 0, seconds=2.0)
        plan = job.steps(p) if weighing else (*job.steps(p), park)
        host = Monitor(p)
        host.clock = clock
        drive = Drive(
            port,
            observe=host.observe,
            approve=lambda p, s, w, plan=plan: replace(s, expires=0, start_by=None) in plan,
            stop=host.stop,
            clock=clock.now,
            sleep=clock.sleep,
        )
        drive.poll()
        drive.poll()
        if not yam and not weighing:
            drive.execute(replace(park, expires=clock.now() + 8))
        transfer = (
            Transfer(job, drive, clock=clock.now)
            if completed is None
            else completed.relay(job, drive)
        )
        seq = 0
        try:
            while transfer.phase != "complete":
                seq += 1
                transfer.advance(*bench.observe(transfer, clock, seq))
        except Hold as exc:
            # Never count a hold due to an SDK or solver failure as a successful fault test.
            require(transfer.hold == str(exc) and drive.reason is None, "unexpected-drive-fault")
            result[name] = dict(
                status=str(exc),
                phase=transfer.phase,
                writes=port.writes,
                supported=bench.rests(target),
                retained=bench.held(name),
                rim=bench.struck,
            )
            return result
        if yam and not weighing:
            drive.execute(replace(park, expires=clock.now() + 8))
        (x, y, _), _ = bench.snapshot()
        require(
            bench.rests(target) and not bench.held(name) and not bench.struck, "unstable-placement"
        )
        center = X if yam else X + bench.shift
        error = float(np.hypot(x - center, y - STATIONS[target]))
        require(
            error < (0.0015 if yam else 0.00075) and port.writes == (7 if weighing else 8),
            "placement",
        )
        result[name] = dict(status="seated", writes=port.writes, error_mm=round(error * 1000, 3))
        if weighing:
            result[name].update(status="weighed", mass_g=round(bench.readings[-1], 3))
        completed = transfer
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("xarm_model", type=Path, help="Pinned MuJoCo Menagerie xarm7.xml")
    args = parser.parse_args()
    cases = [
        ("nominal", {}, None),
        ("small-offset", {"shift": 0.00025}, None),
        ("sender-slip", {"weak": "yam"}, ("yam", "carry", 3)),
        ("missing-nest", {"missing": "nest"}, ("yam", "release", 5)),
        ("receiver-slip", {"weak": "xarm7"}, ("xarm7", "carry", 4)),
        ("missing-inlet", {"missing": "inlet"}, ("xarm7", "release", 6)),
        ("rim", {"shift": 0.002}, ("xarm7", "release", 6)),
    ]
    outcomes = {}
    for label, kwargs, expected in cases:
        result = study(args.xarm_model, **kwargs)
        outcomes[label] = result
        if expected is None:
            require([row["status"] for row in result.values()] == ["seated", "seated"], label)
            continue
        arm, phase, count = expected
        require(list(result) == (["yam"] if arm == "yam" else ["yam", "xarm7"]), label)
        if arm == "xarm7":
            require(result["yam"]["status"] == "seated", label)
        final = result[arm]
        require((final.get("phase"), final["writes"]) == (phase, count), label)
        if "weak" in kwargs:
            require(not final["retained"] and not final["supported"], label)
        if "missing" in kwargs:
            require(
                final["retained"] and not final["supported"] and final["status"] == "seat-witness",
                label,
            )
        if label == "rim":
            require(final["rim"], label)
    for name in ("yam", "xarm7"):
        for label, kwargs, expected in (
            ("reference", {}, ("weighed", None, 7)),
            ("bad-tare", {"bias_g": 0.1}, ("balance-disagreement", "approach", 0)),
            ("underweight", {"mass_g": 9.8}, ("balance-disagreement", "confirm", 7)),
        ):
            row = study(args.xarm_model, weigh=name, **kwargs)[name]
            outcomes[f"{name}/{label}"] = row
            require((row["status"], row.get("phase"), row["writes"]) == expected, label)
            if label == "reference":
                require(abs(row["mass_g"] - 10.0) <= 0.02, label)
            if label == "underweight":
                require(row["supported"] and not row["retained"], label)
    print(json.dumps(outcomes, indent=2))


if __name__ == "__main__":
    main()
