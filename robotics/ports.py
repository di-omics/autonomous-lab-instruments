"""Thin SDK translations, no discovery or setup. Use through Drive, never from perception."""

import math
from pathlib import Path

from .core import YAM_DOF, Pose, Sample, finite, require

# Host attestation must match a reviewed binding. These are software versions,
# not controller revisions or a statement of physical compatibility.
BINDINGS = {
    "pf": ("pylabrobot@757081535b9897dc0de94cd946c90e6ee9ab6d18",),
    "yam": ("i2rt@efd1e43186abfc5a9659d8d50823dbc900198447",),
    "xarm": ("xarm-python-sdk@1.18.16", "xarm-python-sdk@1.18.12", "xarm-python-sdk@1.18.4"),
    "ur": ("ur-rtde@1.6.6",),
    "fr3": ("franky-control@2.1.0",),
    "gofa": ("abb-robot-client@0.4.0",),
}


def binding(profile, family):
    require(profile.identity.sdk in BINDINGS[family], "unreviewed-sdk")


def number(value):
    # Accept SDK NumPy scalars but never coerce strings, booleans or arrays.
    if type(value).__module__ == "numpy" and getattr(value, "ndim", None) == 0:
        value = value.item()
    require(finite(value), "bad-number")
    return float(value)


def vector(values, n):
    require(len(values) == n, "axes")
    return tuple(number(x) for x in values)


def mm(x):
    raw = x * 1000
    require(abs(raw - round(raw)) < 1e-7, "millimetre-grid")
    return int(round(raw))


def _stream_limits(step):
    start, end = step.start, step.end
    for a, b in zip(start.q, end.q):
        require(
            abs(b - a) * 1.875 <= step.seconds * 0.4 and abs(b - a) * 5.78 <= step.seconds**2 * 1.5,
            "stream-rate",
        )
    if start.gap is not None:
        require(abs(end.gap - start.gap) * 1.875 <= step.seconds * 0.06, "jaw-rate")


def _series(port, step, authorize, clock, sleep, period, send):
    """Quintic interpolation with no catch-up bursts or open-loop continuation.

    The real-time host must own the continuous idle/hold stream. This finite
    segment generator does not implement a controller watchdog or a safety stop.
    """
    _stream_limits(step)
    start, end = step.start, step.end
    count = math.ceil(step.seconds / period)
    origin = clock()
    prior = start
    for index in range(1, count + 1):
        due = origin + period * index
        sleep(max(0, due - clock()))
        sample = port.read().pose
        port.profile.check(sample)
        require(max(abs(x - y) for x, y in zip(sample.q, prior.q)) < 0.025, "tracking")
        if sample.gap is not None:
            require(abs(sample.gap - prior.gap) <= 0.004, "jaw-tracking")
        t = index / count
        u = t**3 * (10 + t * (-15 + 6 * t))
        q = tuple(a + (b - a) * u for a, b in zip(start.q, end.q))
        gap = None if start.gap is None else start.gap + (end.gap - start.gap) * u
        prior = Pose(q, gap)
        port.profile.check(prior)
        authorize()
        require(abs(clock() - due) <= period * 0.75, "stream-jitter")
        send(prior)


YAM_TOOLS = {"linear4310": "linear_4310", "linear3507": "linear_3507"}


class Yam:
    """I2RT YAM with a calibrated linear gripper. A teaching handle is not supported."""

    def __init__(self, profile, robot):
        binding(profile, "yam")
        require(
            profile.identity.model in YAM_DOF
            and profile.identity.tool in YAM_TOOLS
            and profile.gap[1] - profile.gap[0] <= 0.096
            and profile.rail is None,
            "yam-layout",
        )
        self.profile, self.robot = profile, robot

    def read(self):
        info = self.robot.get_robot_info()
        model = self.profile.identity.model
        tool = YAM_TOOLS[self.profile.identity.tool]
        n = YAM_DOF[model]
        require(self.robot.num_dofs() == n + 1 and info["gripper_index"] == n, "yam-tool")
        if info.get("sim") is True:
            # SimRobot omits both enumerations. Its pinned factory names the merged XML.
            require(
                Path(self.robot.xml_path).name.startswith(f"i2rt_{model}_{tool}_"), "yam-sim-model"
            )
        else:
            require(
                info["arm_type"].value == model
                and info["gripper_type"].value == tool
                and info["enable_auto_recovery"] is False
                and number(info["limit_gripper_effort"]) > 0,
                "yam-config",
            )
        # The motor-chain driver clips to its own limits. Reject a wider host envelope.
        limits = info["joint_limits"]
        require(len(limits) == n, "yam-limits")
        for (a, b), native in zip(self.profile.axes, limits):
            lo, hi = vector(native, 2)
            require(lo <= a < b <= hi, "yam-limits")
        obs = self.robot.get_observations()
        q = vector(obs["joint_pos"], n)
        vector(obs["joint_vel"], n)
        vector(obs["joint_eff"], n)
        (g,) = vector(obs["gripper_pos"], 1)
        require(0 <= g <= 1, "yam-gripper")
        lo, hi = self.profile.gap
        return Sample(Pose(q, lo + g * (hi - lo)))

    def validate(self, channel, step):
        _stream_limits(step)

    def write(self, channel, step, authorize, clock, sleep):
        import numpy as np

        lo, hi = self.profile.gap

        def send(p):
            target = np.asarray((*p.q, (p.gap - lo) / (hi - lo)), dtype=float)
            require(self.robot.command_joint_pos(target) is None, "yam-reply")

        _series(self, step, authorize, clock, sleep, 0.02, send)


class PreciseFlex:
    """PyLabRobot async driver. 'run' belongs to the host's event loop."""

    def __init__(self, profile, driver, axis, run):
        binding(profile, "pf")
        require(
            profile.identity.model in ("pf400", "pf400s") and profile.identity.tool == "pf-servo",
            "pf-layout",
        )
        self.profile, self.driver, self.axis, self.run = profile, driver, axis, run
        self.order = (axis.BASE, axis.SHOULDER, axis.ELBOW, axis.WRIST)

    def read(self):
        require((self.driver.rail is None) == (self.profile.rail is None), "pf-rail")
        require(self.driver._recover_out_of_range is False, "pf-auto-retry")
        require(0 < number(self.run(self.driver.arm._request_speed())) <= 5.0, "pf-speed")
        config = self.driver.configuration
        k = config.arm.kinematics
        links = (302.0, 289.0) if self.profile.identity.model == "pf400" else (225.0, 210.0)
        require(config.robot_type == 12 and (k.l1, k.l2) == links, "pf-variant")
        data = self.run(self.driver.arm.request_joint_state())
        require(set(data) == {*self.order, self.axis.GRIPPER, self.axis.RAIL}, "pf-layout")
        base, *j = (number(data[k]) for k in self.order)
        raw = number(data[self.axis.GRIPPER])
        actual = number(self.driver.gripper._firmware_units_to_mm(raw))
        require(abs(actual - number(self.driver.gripper.resource.jaw_width)) < 1e-6, "pf-jaw-cache")
        gap = actual / 1000
        rail = number(data[self.axis.RAIL]) / 1000
        if self.profile.rail is None:
            require(rail == 0, "pf-rail")
            rail = None
        return Sample(Pose((base / 1000, *map(math.radians, j)), gap, rail))

    def validate(self, channel, step):
        if channel == "gap":
            raw = number(self.driver.gripper._mm_to_firmware_units(step.end.gap * 1000))
            low, high = self.driver.gripper.configuration.soft_limit_range
            require(low + 0.5 <= raw <= high - 0.5, "pf-jaw-margin")

    def write(self, channel, step, authorize, clock, sleep):
        goal = step.end
        if channel == "gap":
            authorize()
            self.run(self.driver.gripper.move_to_jaw_position(goal.gap * 1000))
        else:
            joints = dict(zip(self.order, (goal.q[0] * 1000, *map(math.degrees, goal.q[1:]))))
            if goal.rail is not None:
                joints[self.axis.RAIL] = goal.rail * 1000
            authorize()
            self.run(self.driver.arm.move_to_joint_state(joints))


def _ok(code):
    require(type(code) is int and code == 0, "controller-reply")


def _value(reply):
    require(type(reply) is tuple and len(reply) == 2, "reply-layout")
    _ok(reply[0])
    return reply[1]


U_TYPES = {"xarm5": 5, "xarm6": 6, "xarm7": 7, "lite6": 9, "uf850": 12}


class XArm:
    """UFACTORY joint commands. Only X4 profiles include accessory translations."""

    def __init__(self, profile, api):
        binding(profile, "xarm")
        require(
            profile.identity.model in U_TYPES and profile.identity.tool in ("none", "bio-g2"),
            "xarm-layout",
        )
        if profile.gap:
            require(0.071 <= profile.gap[0] < profile.gap[1] <= 0.150, "bio-range")
        if profile.rail:
            require(0 <= profile.rail[0] < profile.rail[1] <= 1.5, "track-range")
        self.profile, self.api = profile, api

    def _status(self):
        n = len(self.profile.axes)
        require(
            self.api.connected is True
            and type(self.api.axis) is int
            and self.api.axis == n
            and type(self.api.device_type) is int
            and self.api.device_type == U_TYPES[self.profile.identity.model],
            "xarm-link",
        )
        require(self.api.arm._is_sync is True and self.api.arm._need_sync is False, "xarm-unsynced")
        if self.profile.gap or self.profile.rail:
            require(self.api.arm._baud_checkset is False, "accessory-auto-setup")
        if self.profile.gap:
            require(
                self.api.arm._bio_gripper_version == 2 and self.api.arm._bio_gripper_mode == 1,
                "bio-g2-mode",
            )
            bio = _value(self.api.get_bio_gripper_status())
            require(type(bio) is int and bio in (8, 10), "bio-disabled-busy-or-faulted")
        state = _value(self.api.get_state())
        require(type(state) is int and state == 2, "xarm-not-stationary")
        codes = _value(self.api.get_err_warn_code())
        require(type(codes) is list and len(codes) == 2, "xarm-fault-layout")
        for code in codes:
            _ok(code)

    def read(self):
        self._status()
        # get_servo_angle can substitute a cached value. Use the uncached position group.
        groups = _value(self.api.get_joint_states(is_radian=True, num=1))
        require(type(groups) is list and len(groups) == 1, "position-group")
        j = vector(groups[0], 7)
        n = len(self.profile.axes)
        require(not any(j[n:]), "unused-axis")
        gap = rail = None
        if self.profile.gap:
            gap = number(_value(self.api.get_bio_gripper_g2_position(check_baud=False))) / 1000
        if self.profile.rail:
            track = _value(self.api.get_linear_motor_registers())
            for name, expected in (("error", 0), ("is_enabled", 1), ("on_zero", 1), ("status", 0)):
                require(type(track[name]) is int and track[name] == expected, "track-not-ready")
            rail = number(track["pos"]) / 1000
        self._status()
        return Sample(Pose(j[:n], gap, rail))

    def validate(self, channel, step):
        if channel != "q":
            mm(getattr(step.end, channel))

    def write(self, channel, step, authorize, clock, sleep):
        p = step.end
        if channel == "gap":
            width = mm(p.gap)
            authorize()
            _ok(
                self.api.set_bio_gripper_g2_position(
                    width, speed=600, force=10, wait=True, timeout=5, check_baud=False
                )
            )
        elif channel == "rail":
            target = mm(p.rail)
            authorize()
            _ok(
                self.api.set_linear_motor_pos(
                    pos=target, speed=20, wait=True, timeout=5, auto_enable=False
                )
            )
        else:
            authorize()
            _ok(
                self.api.set_servo_angle(
                    angle=list(p.q),
                    speed=0.15,
                    mvacc=0.4,
                    is_radian=True,
                    wait=True,
                    timeout=5,
                    radius=-1,
                )
            )


class UniversalRobots:
    """SDU ur_rtde. Both sessions must already belong to the same verified unit."""

    def __init__(self, profile, receive, control):
        binding(profile, "ur")
        require(
            profile.identity.model in ("ur3e", "ur5e", "ur7e", "ur12e")
            and profile.rail is None
            and profile.gap is None,
            "ur-layout",
        )
        self.profile, self.rx, self.tx = profile, receive, control

    def read(self):
        require(
            self.rx.isConnected() is True
            and self.tx.isConnected() is True
            and self.tx.isProgramRunning() is True,
            "ur-link",
        )
        tick = number(self.rx.getTimestamp())
        mode, safety = self.rx.getRobotMode(), self.rx.getSafetyMode()
        require(type(mode) is int and mode == 7 and type(safety) is int and safety == 1, "ur-mode")
        q = vector(self.rx.getActualQ(), 6)
        require(max(map(abs, vector(self.rx.getActualQd(), 6))) < 0.01, "ur-moving")
        require(number(self.rx.getTimestamp()) == tick, "ur-mixed-sample")
        return Sample(Pose(q), tick)

    def write(self, channel, step, authorize, clock, sleep):
        q = list(step.end.q)
        require(self.tx.isJointsWithinSafetyLimits(q) is True, "ur-limits")
        authorize()
        require(self.tx.moveJ(q, 0.15, 0.4, False) is True, "ur-move")


class Franka:
    """FR3 via franky-control. Never recover from a reflex automatically."""

    def __init__(self, profile, robot, sdk, hand=None):
        binding(profile, "fr3")
        require(
            profile.identity.model == "fr3"
            and profile.rail is None
            and (
                (profile.identity.tool == "none" and hand is None)
                or (
                    profile.identity.tool == "franka-hand"
                    and hand is not None
                    and profile.gap[1] <= 0.080
                )
            ),
            "franka-layout",
        )
        self.profile, self.robot, self.sdk, self.hand = profile, robot, sdk, hand

    def read(self):
        state = self.robot.state
        require(state.robot_mode == self.sdk.RobotMode.Idle, "franka-mode")
        flags = state.current_errors.__getstate__()
        require(
            type(flags) is tuple and len(flags) > 0 and all(v is False for v in flags),
            "franka-error",
        )
        q = vector(state.q, 7)
        require(max(map(abs, vector(state.dq, 7))) < 0.01, "franka-moving")
        gap = None if self.hand is None else number(self.hand.width)
        return Sample(Pose(q, gap), number(state.time.to_sec()))

    def write(self, channel, step, authorize, clock, sleep):
        if channel == "gap":
            authorize()
            require(self.hand.move(step.end.gap, 0.01) is True, "franka-hand")
        else:
            motion = self.sdk.JointMotion(list(step.end.q), relative_dynamics_factor=0.03)
            authorize()
            require(self.robot.move(motion) is None, "franka-move")


class GoFa:
    """ABB EGM joint mode. Consume a monitored host session, never start RAPID."""

    def __init__(self, profile, egm, peer):
        binding(profile, "gofa")
        require(
            profile.identity.model == "gofa"
            and not profile.gap
            and not profile.rail
            and peer is not None,
            "abb-layout",
        )
        self.profile, self.egm, self._peer = profile, egm, peer
        self._last = -1

    def read(self):
        ok, state = self.egm.receive_from_robot(timeout=0.01)
        require(ok is True and self.egm.egm_addr == self._peer, "egm-peer")
        require(state.motors_on is True and state.rapid_running is True, "egm-state")
        header = state.robot_message.header
        require(
            header.HasField("seqno") and type(header.seqno) is int and header.seqno > self._last,
            "egm-replay",
        )
        self._last = header.seqno
        q = tuple(map(math.radians, vector(state.joint_angles, 6)))
        return Sample(Pose(q), self._last)

    def validate(self, channel, step):
        _stream_limits(step)

    def write(self, channel, step, authorize, clock, sleep):
        def send(p):
            require(self.egm.egm_addr == self._peer, "egm-peer")
            require(self.egm.send_to_robot(list(map(math.degrees, p.q))) is True, "egm-send")

        _series(self, step, authorize, clock, sleep, 0.004, send)
