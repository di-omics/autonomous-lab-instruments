"""Adversarial SDK-shaped doubles. Separate optional checks exercise the SDK packages."""

import math
import unittest
from dataclasses import replace
from types import SimpleNamespace as Obj
from unittest.mock import Mock

from robotics.core import Hold, Pose, Step
from robotics.ports import Franka, GoFa, PreciseFlex, UniversalRobots, XArm, Yam
from robotics.twins import Monitor, fixture

from .helpers import exercise


class XBus:
    connected = True

    def __init__(self, n=6):
        self.axis = self.device_type = n
        self.arm = Obj(
            _baud_checkset=False,
            _bio_gripper_version=2,
            _bio_gripper_mode=1,
            _is_sync=True,
            _need_sync=False,
        )
        self.state, self.codes, self.positions = (0, 2), (0, [0, 0]), (0, [[0.0] * 7])
        self.track = dict(status=0, pos=100, on_zero=1, is_enabled=1, error=0)
        self.width = 150
        self.calls = []

    def get_joint_states(self, *, is_radian, num):
        if is_radian is not True or num != 1:
            raise ValueError()
        return self.positions

    def get_state(self):
        return self.state

    def get_err_warn_code(self):
        return self.codes

    def get_bio_gripper_status(self):
        return 0, 8

    def get_bio_gripper_g2_position(self, *, check_baud):
        if check_baud:
            raise ValueError()
        return 0, self.width

    def get_linear_motor_registers(self):
        return 0, self.track

    def set_servo_angle(self, **kw):
        self.calls.append(kw)
        self.positions = (0, [kw["angle"] + [0.0] * (7 - self.axis)])
        return 0

    def set_bio_gripper_g2_position(self, pos, **kw):
        self.calls.append(kw)
        self.width = pos
        return 0

    def set_linear_motor_pos(self, pos, **kw):
        self.calls.append(kw)
        self.track["pos"] = pos
        return 0


class Ports(unittest.TestCase):
    def test_xarm_degrees_of_freedom_and_tools(self):
        for n in (5, 6, 7):
            p, start = fixture(f"xarm{n}", with_track=True)
            api = XBus(n)
            port = XArm(p, api)
            j = replace(start, q=(0.03, *start.q[1:]))
            exercise(port, j)
            self.assertEqual(api.calls[-1]["angle"], list(j.q))
            self.assertIs(api.calls[-1]["is_radian"], True)
            self.assertIs(api.calls[-1]["wait"], True)
            exercise(port, replace(j, gap=0.13))
            self.assertEqual(api.width, 130)
            self.assertIs(api.calls[-1]["check_baud"], False)
            exercise(port, replace(j, gap=0.13, rail=0.13))
            self.assertIs(api.calls[-1]["auto_enable"], False)
            self.assertEqual(api.track["pos"], 130)

    def test_xarm_stale_or_error_return_with_plausible_position(self):
        for k, bad in (
            ("positions", (5, [[0] * 7])),
            ("positions", (False, [[0] * 7])),
            ("positions", (0, [[0] * 6])),
            ("positions", (0, [[0] * 6 + [0.1]])),
            ("positions", (0, [[0] * 5 + [float("nan"), 0]])),
            ("codes", (0, [1, 0])),
            ("codes", (0, [0, 1])),
            ("codes", (4, [0, 0])),
            ("state", (1, 2)),
            ("state", (0, 1)),
            ("state", (0, 3)),
            ("state", (0, 4)),
            ("state", (0, 5)),
            ("device_type", 9),
            ("device_type", 12),
            ("connected", False),
        ):
            with self.subTest(k=k, bad=bad):
                api = XBus()
                setattr(api, k, bad)
                with self.assertRaises(Hold):
                    XArm(fixture("xarm6")[0], api).read()
                self.assertFalse(api.calls)

    def test_bio_disabled_moving_fault_or_cached_error(self):
        for reply in ((0, 0), (0, 4), (0, 9), (0, 11), (8, 8), (0, True), (0, 40)):
            api = XBus()
            api.get_bio_gripper_status = lambda reply=reply: reply
            with self.assertRaises(Hold):
                XArm(fixture("xarm6")[0], api).read()
            self.assertFalse(api.calls)

    def test_xarm_no_auto_setup(self):
        for k, v in (
            ("_baud_checkset", True),
            ("_is_sync", False),
            ("_need_sync", True),
            ("_bio_gripper_version", 1),
            ("_bio_gripper_mode", -1),
        ):
            api = XBus()
            setattr(api.arm, k, v)
            with self.assertRaises(Hold):
                XArm(fixture("xarm6")[0], api).read()
        for k in ("error", "status", "on_zero", "is_enabled"):
            api = XBus()
            api.track[k] ^= 1
            with self.assertRaises(Hold):
                XArm(fixture("xarm6", with_track=True)[0], api).read()
        api = XBus()
        p, start = fixture("xarm6")
        with self.assertRaisesRegex(Hold, "millimetre-grid"):
            exercise(XArm(p, api), replace(start, gap=0.1321))
        self.assertFalse(api.calls)

    def test_pf_named_axes_calibration_and_missing_field(self):
        a = Obj(BASE=1, SHOULDER=2, ELBOW=3, WRIST=4, GRIPPER=5, RAIL=6)
        data = {5: 0, 6: 100, 4: 180, 1: 300, 3: 180, 2: 0}
        p, _ = fixture("pf400s", with_track=True)
        arm = Obj(
            request_joint_state=lambda: data,
            move_to_joint_state=lambda j: data.update(j),
            _request_speed=lambda: 5.0,
        )
        driver = Obj(
            arm=arm,
            rail=object(),
            _recover_out_of_range=False,
            gripper=Obj(resource=Obj(jaw_width=125), _firmware_units_to_mm=lambda x: 125 + x),
        )
        driver.configuration = Obj(robot_type=12, arm=Obj(kinematics=Obj(l1=225, l2=210)))
        port = PreciseFlex(p, driver, a, lambda result: result)
        goal = Pose((0.3, 0.02, math.pi, math.pi), 0.125, 0.1)
        exercise(port, goal)
        self.assertAlmostEqual(data[2], math.degrees(0.02))
        self.assertEqual(data[1], 300)
        self.assertEqual(data[5], 0)
        exercise(port, replace(goal, rail=0.12))
        self.assertEqual(data[6], 120)
        del data[5]
        with self.assertRaises(Hold):
            port.read()

    def test_yam_rates_checked_before_starting_job(self):
        from robotics.bench import synthetic_job
        from robotics.transfer import Transfer

        p, start = fixture("yam")
        drive = Monitor(p).drive(Yam(p, object()))
        job = synthetic_job(p, start, "inlet")
        route = replace(job.route, above=(0.25, *job.route.above[1:]))
        with self.assertRaisesRegex(Hold, "stream-rate"):
            drive.validate(replace(replace(job, route=route).steps(p)[3], seconds=0.5))
        wide = replace(p, gap=(0.0, 0.12))
        with self.assertRaisesRegex(Hold, "yam-layout"):
            Yam(wide, object())
        with self.assertRaisesRegex(Hold, "jaw-rate"):
            drive.validate(replace(job.steps(p)[1], seconds=0.1))
        Transfer(job, drive, clock=lambda: 1.0)

    def test_yam_metadata_and_joint_clipping(self):
        p, _ = fixture("yam_7dof_right")
        info = dict(
            arm_type=Obj(value="yam_7dof_right"),
            gripper_type=Obj(value="linear_4310"),
            joint_limits=p.axes,
            gripper_index=7,
            limit_gripper_effort=2.0,
            enable_auto_recovery=False,
        )
        obs = dict(joint_pos=[0] * 7, joint_vel=[0] * 7, joint_eff=[0] * 7, gripper_pos=[1])
        robot = Obj(num_dofs=lambda: 8, get_robot_info=lambda: info, get_observations=lambda: obs)
        port = Yam(p, robot)
        self.assertEqual(len(port.read().pose.q), 7)
        for k, v in (
            ("arm_type", Obj(value="yam_7dof_left")),
            ("gripper_type", Obj(value="linear_3507")),
            ("enable_auto_recovery", True),
            ("limit_gripper_effort", -1),
            ("joint_limits", p.axes[:-1]),
            ("joint_limits", ((0, 0.01), *p.axes[1:])),
            ("joint_limits", ((0, float("nan")), *p.axes[1:])),
        ):
            with self.subTest(field=k):
                robot.get_robot_info = lambda k=k, v=v: {**info, k: v}
                with self.assertRaises(Hold):
                    port.read()

    def test_yam_encoder_and_missing_feedback(self):
        p, _ = fixture("yam")
        obs = dict(joint_pos=[0] * 6, joint_eff=[0] * 6, joint_vel=[0] * 6, gripper_pos=[0.75])
        robot = Obj(
            num_dofs=lambda: 7,
            xml_path="i2rt_yam_linear_4310_fixture.xml",
            get_robot_info=lambda: {"gripper_index": 6, "sim": True, "joint_limits": p.axes},
            get_observations=lambda: obs,
        )
        port = Yam(p, robot)
        self.assertAlmostEqual(port.read().pose.gap, 0.072)
        for key, value in (
            ("joint_pos", [0] * 7),
            ("joint_eff", [0] * 5),
            ("gripper_pos", [False]),
            ("gripper_pos", [1.2]),
        ):
            robot.get_observations = lambda k=key, v=value: dict(obs, **{k: v})
            with self.assertRaises(Hold):
                port.read()
        robot.get_robot_info = lambda: {"gripper_index": None}
        with self.assertRaisesRegex(Hold, "yam-tool"):
            port.read()

    def test_ur_status_clock_and_move(self):
        for model in ("ur3e", "ur5e", "ur7e", "ur12e"):
            p, start = fixture(model)
            target = replace(start, q=(0.02, *start.q[1:]))
            unit = Mock()
            unit.isConnected.return_value = unit.isProgramRunning.return_value = True
            unit.getRobotMode.return_value, unit.getSafetyMode.return_value = 7, 1
            unit.getActualQ.return_value, unit.getActualQd.return_value = start.q, [0] * 6
            unit.getTimestamp.side_effect = [i // 2 for i in range(20)]
            unit.isJointsWithinSafetyLimits.return_value = True

            def accept(q, speed, acc, sync, unit=unit):
                unit.getActualQ.return_value = q
                return True

            unit.moveJ.side_effect = accept
            port = UniversalRobots(p, unit, unit)
            self.assertEqual(exercise(port, target), target)
            unit.moveJ.assert_called_once_with(list(target.q), 0.15, 0.4, False)
            unit.getSafetyMode.return_value = 3
            with self.assertRaisesRegex(Hold, "ur-mode"):
                port.read()
            unit.getSafetyMode.return_value = 1
            unit.getTimestamp.side_effect = [21, 22]
            with self.assertRaisesRegex(Hold, "ur-mixed-sample"):
                port.read()
            unit.getTimestamp.side_effect = None
            unit.getTimestamp.return_value = 24
            with self.assertRaisesRegex(Hold, "controller-replay"):
                exercise(port, start)

    def test_franka_fault_and_joint_motion(self):
        p, start = fixture("fr3")
        t = iter(range(20))
        state = Obj(
            q=start.q,
            dq=[0] * 7,
            current_errors=Obj(__getstate__=lambda: (False, False)),
            robot_mode="idle",
            time=Obj(to_sec=lambda: next(t)),
        )
        sdk = Obj(RobotMode=Obj(Idle="idle"), JointMotion=lambda q, relative_dynamics_factor: q)
        robot = Obj(state=state, move=lambda motion: setattr(state, "q", motion))
        hand = Obj(width=0.08)
        hand.move = lambda width, speed: setattr(hand, "width", width) is None
        port = Franka(p, robot, sdk, hand)
        end = Pose((0.02, *start.q[1:]), 0.08)
        self.assertEqual(exercise(port, end), end)
        self.assertEqual(exercise(port, replace(end, gap=0.05)).gap, 0.05)
        state.robot_mode = "reflex"
        with self.assertRaisesRegex(Hold, "franka-mode"):
            port.read()
        state.robot_mode = "idle"
        state.current_errors = Obj(__getstate__=lambda: (False, True))
        with self.assertRaisesRegex(Hold, "franka-error"):
            port.read()


class EGM:
    def __init__(self):
        self.egm_addr = "fake-peer"
        self.sent = []
        self.header = Obj(seqno=0, HasField=lambda key: True)
        self.state = Obj(
            rapid_running=True,
            motors_on=True,
            joint_angles=[0] * 6,
            robot_message=Obj(header=self.header),
        )

    def receive_from_robot(self, timeout):
        self.header.seqno += 1
        return True, self.state

    def send_to_robot(self, angles):
        self.sent.append(angles)
        self.state.joint_angles = angles
        return True


class Streaming(unittest.TestCase):
    def setUp(self):
        self.p, start = fixture("gofa")
        self.link = EGM()
        self.port = GoFa(self.p, self.link, "fake-peer")
        self.host = Monitor(self.p)
        self.drive = self.host.drive(self.port)
        self.drive.poll()
        self.drive.poll()
        self.goal = Pose((0.02, *start.q[1:]))
        self.host.ticket = self.step = Step("s", start, self.goal, 5, 0.5)

    def test_abb_feedback_and_units(self):
        self.drive.execute(self.step)
        self.assertEqual(len(self.link.sent), 125)
        self.assertAlmostEqual(self.link.sent[-1][0], math.degrees(0.02))
        self.assertTrue(all(a[0] < b[0] for a, b in zip(self.link.sent, self.link.sent[1:])))

    def test_peer_and_program(self):
        self.link.egm_addr = "other"
        with self.assertRaisesRegex(Hold, "egm-peer"):
            self.drive.execute(self.step)
        self.assertFalse(self.link.sent)
        self.link.egm_addr = "fake-peer"
        self.link.state.rapid_running = False
        with self.assertRaisesRegex(Hold, "egm-state"):
            self.port.read()

    def test_loss_of_permission_during_stream(self):
        self.drive._approve = lambda *_: len(self.link.sent) < 7
        with self.assertRaisesRegex(Hold, "no-lease"):
            self.drive.execute(self.step)
        self.assertEqual((len(self.link.sent), self.host.stops), (7, 1))
        self.assertEqual(self.drive.reason, "reconcile")

    def test_skipped_deadline_no_burst(self):
        self.drive._sleep = lambda dt: self.host.clock.sleep(dt + (0.02 if self.link.sent else 0))
        with self.assertRaisesRegex(Hold, "stream-jitter"):
            self.drive.execute(self.step)
        self.assertEqual(len(self.link.sent), 1)
        self.assertEqual(self.drive.reason, "reconcile")
