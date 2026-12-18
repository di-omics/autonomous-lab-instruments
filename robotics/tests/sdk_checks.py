"""Optional SDK integration checks. Run one named suite per isolated process.

The fixtures construct only local simulation objects. No address, credentials,
configuration file from the user, or handle can be passed on the command line.
"""

import asyncio
import sys
import tempfile
import unittest
from contextlib import contextmanager
from dataclasses import replace
from importlib.metadata import version
from types import SimpleNamespace as Obj
from unittest.mock import Mock, patch

from robotics.core import YAM_DOF, Hold, Pose, Step
from robotics.ports import YAM_TOOLS, Franka, GoFa, PreciseFlex, XArm, Yam
from robotics.twins import Monitor, fixture

from .helpers import exercise


def workflow(test, port):
    from robotics.bench import evidence, synthetic_job
    from robotics.transfer import Transfer

    for task in ("handoff", "inlet", "weigh"):
        host = Monitor(port.profile)
        start = port.read().pose
        opening = 0.133 if type(port) is PreciseFlex else port.profile.gap[1]
        if start.gap != opening:
            start = exercise(port, replace(start, gap=opening), seconds=4.0)
        job = synthetic_job(port.profile, start, task, key="sim-" + task)
        from robotics.core import Drive

        plan = job.steps(port.profile)
        arm = Drive(
            port,
            observe=host.observe,
            stop=host.stop,
            approve=lambda p, s, w, plan=plan: replace(s, expires=0, start_by=None) in plan,
            clock=host.clock.now,
            sleep=host.clock.sleep,
        )
        arm.poll()
        arm.poll()
        transfer = Transfer(job, arm, clock=host.clock.now)
        for seq in range(1, 9):
            transfer.advance(*evidence(transfer, host.clock, seq))
        test.assertEqual(transfer.phase, "complete")
        test.assertEqual(transfer.custody, job.target)


@contextmanager
def local_yam_models():
    # Isolate the factory's temporary merged XML. Its default path is hardcoded.
    with tempfile.TemporaryDirectory() as scratch:

        def merged(**kwargs):
            return tempfile.NamedTemporaryFile(**{**kwargs, "dir": scratch})

        with patch("i2rt.robots.utils.tempfile", Obj(NamedTemporaryFile=merged)):
            yield


class I2RT(unittest.TestCase):
    def setUp(self):
        context = local_yam_models()
        context.__enter__()
        self.addCleanup(context.__exit__, None, None, None)

    def test_yam_variants_and_tools(self):
        from i2rt.robots.get_robot import get_yam_robot
        from i2rt.robots.sim_robot import SimRobot
        from i2rt.robots.utils import ArmType, GripperType

        for model, n in YAM_DOF.items():
            for name, tool in YAM_TOOLS.items():
                with self.subTest(model=model, tool=name):
                    p, _ = fixture(model)
                    p = replace(p, identity=replace(p.identity, tool=name))
                    robot = get_yam_robot(
                        arm_type=ArmType(model), gripper_type=GripperType(tool), sim=True
                    )
                    self.assertIs(type(robot), SimRobot)
                    try:
                        port = Yam(p, robot)
                        start = port.read().pose
                        self.assertEqual(len(start.q), n)
                        goal = replace(start, q=(*start.q[:-1], 0.02))
                        reached = exercise(port, goal)
                        self.assertEqual(reached, goal)
                        self.assertAlmostEqual(robot._data.qpos[n - 1], 0.02)
                        self.assertAlmostEqual(robot._data.qpos[n], robot._model.jnt_range[n, 0])
                        workflow(self, port)
                        self.assertAlmostEqual(robot._data.qpos[n], robot._model.jnt_range[n, 1])
                        wrong = next(k for k in YAM_TOOLS if k != name)
                        mismatch = replace(p, identity=replace(p.identity, tool=wrong))
                        with self.assertRaisesRegex(Hold, "yam-sim-model"):
                            Yam(mismatch, robot).read()
                        sibling = next(k for k, m in YAM_DOF.items() if k != model and m == n)
                        mismatch = replace(p, identity=replace(p.identity, model=sibling))
                        with self.assertRaisesRegex(Hold, "yam-sim-model"):
                            Yam(mismatch, robot).read()
                    finally:
                        robot.close()

    def test_yam(self):
        from i2rt.robots.get_robot import get_yam_robot
        from i2rt.robots.sim_robot import SimRobot

        robot = get_yam_robot(sim=True)
        self.assertIs(type(robot), SimRobot)
        self.addCleanup(robot.close)
        port = Yam(fixture("yam")[0], robot)
        before = port.read().pose
        with patch.object(robot, "command_joint_pos", wraps=robot.command_joint_pos) as command:
            joints = replace(before, q=(0.02, *before.q[1:]))
            self.assertEqual(exercise(port, joints), joints)
            self.assertEqual(command.call_count, 50)
            grasp = replace(joints, gap=0.012)
            self.assertAlmostEqual(exercise(port, grasp).gap, 0.012)
            self.assertEqual(command.call_count, 100)
            for call in command.call_args_list[50:]:
                self.assertEqual(tuple(call.args[0][:6]), joints.q)
            with patch.object(robot, "get_observations", side_effect=TimeoutError):
                with self.assertRaisesRegex(Hold, "sdk-failure"):
                    Monitor(port.profile).drive(port).poll()
            self.assertEqual(command.call_count, 100)
        with patch.object(robot, "command_joint_pos", return_value=None):
            with self.assertRaisesRegex(Hold, "tracking|endpoint"):
                exercise(port, replace(grasp, q=(0.08, *before.q[1:])))

        workflow(self, port)


class PLR(unittest.TestCase):
    def test_pf400(self):
        from pylabrobot.brooks.precise_flex import PreciseFlex400, PreciseFlexAxis
        from pylabrobot.brooks.precise_flex.driver.simulator import (
            PreciseFlexSimulationDriver,
        )

        robot = PreciseFlex400(name="offline", simulation=True)
        self.assertIs(type(robot.driver), PreciseFlexSimulationDriver)
        loop = asyncio.new_event_loop()
        self.addCleanup(loop.close)
        run = loop.run_until_complete
        run(robot.setup())
        robot.driver.arm.simulated_speed_percent = 5.0
        robot.driver._recover_out_of_range = False
        port = PreciseFlex(fixture("pf400")[0], robot.driver, PreciseFlexAxis, run)
        q = port.read().pose
        goal = Pose((q.q[0] - 0.01, 0.02, *q.q[2:]), q.gap)
        self.assertTrue(port.profile.close(exercise(port, goal), goal))
        actual = port.read().pose
        self.assertAlmostEqual(exercise(port, replace(actual, gap=0.130)).gap, 0.130)
        with self.assertRaisesRegex(Hold, "pf-jaw-margin"):
            exercise(port, replace(port.read().pose, gap=0.134))
        robot.driver._recover_out_of_range = True
        with self.assertRaisesRegex(Hold, "pf-auto-retry"):
            port.read()
        robot.driver._recover_out_of_range = False
        with patch.object(robot.driver.arm, "request_joint_state", side_effect=TimeoutError):
            with self.assertRaisesRegex(Hold, "sdk-failure"):
                Monitor(port.profile).drive(port).poll()

        workflow(self, port)


class _Controller:
    """In-memory command layer below xArm's Python wrapper and x3 joint logic."""

    state_is_ready = True

    def __init__(self):
        self.joints = [0.0] * 7
        self.error = self.status = self.writes = 0

    def get_state(self):
        return [0, 2]

    def get_err_code(self):
        return [0, self.error, 0]

    def get_joint_states(self, num):
        if num != 1:
            raise ValueError()
        return [self.status, *self.joints]

    def move_joint(self, joints, speed, acc, mvt, only_check_type, feedback_key=None):
        self.writes += 1
        self.joints = list(joints)
        return [0]


def xarm_fixture(n):
    from xarm.wrapper import XArmAPI

    from .test_ports import XBus

    api = XArmAPI(do_not_open=True, baud_checkset=False)
    if api.connected:
        raise RuntimeError("expected offline SDK")
    x = api.arm
    x._stream = Obj(connected=True)
    x._version = "v2.6.107"
    x._is_sync = True
    x._arm_axis = x._arm_type = n
    x._major_version_number, x._minor_version_number, x._revision_version_number = (
        2,
        6,
        107,
    )
    x.arm_cmd = _Controller()
    x.wait_move = Mock(return_value=0)
    x._sync = Mock()
    x._bio_gripper_version, x._bio_gripper_mode = 2, 1
    # Peripheral calls go through XArmAPI, with doubles below the wrapper.
    tools = XBus(n)
    x.get_bio_gripper_status = tools.get_bio_gripper_status
    x.get_bio_gripper_g2_position = tools.get_bio_gripper_g2_position
    x.set_bio_gripper_g2_position = tools.set_bio_gripper_g2_position
    x.get_linear_motor_registers = tools.get_linear_motor_registers
    x.set_linear_motor_pos = tools.set_linear_motor_pos
    p, start = fixture(f"xarm{n}", with_track=True)
    p = replace(
        p, identity=replace(p.identity, sdk="xarm-python-sdk@" + version("xarm-python-sdk"))
    )
    return p, start, api, tools


class UFactory(unittest.TestCase):
    def test_joint_only_variants(self):
        for model, device, flag in (("lite6", 9, "is_lite6"), ("uf850", 12, "is_850")):
            with self.subTest(model=model):
                _, _, api, tools = xarm_fixture(6)
                x = api.arm
                x._arm_type = device
                self.assertIs(getattr(x, flag), True)
                p, start = fixture(model)
                p = replace(
                    p,
                    identity=replace(
                        p.identity, sdk="xarm-python-sdk@" + version("xarm-python-sdk")
                    ),
                )
                port = XArm(p, api)
                goal = replace(start, q=(0.02, *start.q[1:]))
                self.assertEqual(exercise(port, goal), goal)
                self.assertEqual(x.arm_cmd.writes, 1)
                for other in {6, 9, 12} - {device}:
                    x._arm_type = other
                    with self.assertRaisesRegex(Hold, "xarm-link"):
                        port.read()
                self.assertFalse(tools.calls)
                self.assertEqual(x.arm_cmd.writes, 1)

    def test_sdk(self):
        for n in (5, 6, 7):
            with self.subTest(n=n):
                p, start, api, tools = xarm_fixture(n)
                x = api.arm
                port = XArm(p, api)
                goal = replace(start, q=(0.02, *start.q[1:]))
                self.assertEqual(exercise(port, goal), goal)
                self.assertEqual(x.arm_cmd.writes, 1)
                self.assertTrue(x.wait_move.called)
                self.assertEqual(exercise(port, replace(goal, gap=0.13)).gap, 0.13)
                self.assertEqual(exercise(port, replace(goal, gap=0.13, rail=0.12)).rail, 0.12)
                self.assertIs(tools.calls[-1]["auto_enable"], False)
                workflow(self, port)
                x.arm_cmd.error = 7
                with self.assertRaises(Hold):
                    port.read()
                x.arm_cmd.error = 0
                x.arm_cmd.status = -1
                with self.assertRaises(Hold):
                    port.read()
                x.arm_cmd.status = 0
                x._stream.connected = False
                with self.assertRaises(Hold):
                    port.read()
                self.assertEqual(x.arm_cmd.writes, 16)


class ABB(unittest.TestCase):
    def test_codec(self):
        import abb_robot_client.egm as lib

        # Never construct EGM(), which binds a UDP socket.
        session = object.__new__(lib.EGM)
        session.send_sequence_number = 0
        session.egm_addr = None
        session.socket = Mock()
        message = lib.egm_pb2.EgmRobot()
        message.header.seqno = 0
        message.motorState.state = message.motorState.MOTORS_ON
        message.rapidExecState.state = message.rapidExecState.RAPID_RUNNING
        message.feedBack.joints.joints.extend([0.0] * 6)

        def pull(_size):
            message.header.seqno += 1
            return message.SerializeToString(), "fixture"

        def push(buf, addr):
            self.assertEqual(addr, "fixture")
            update = lib.egm_pb2.EgmSensor.FromString(buf)
            message.feedBack.joints.joints[:] = update.planned.joints.joints
            return len(buf)

        session.socket.recvfrom.side_effect = pull
        session.socket.sendto.side_effect = push
        port = GoFa(fixture("gofa")[0], session, "fixture")
        with patch.object(lib, "select", Obj(select=lambda *args: ([session.socket], [], []))):
            target = Pose((0.02, 0, 0, 0, 0, 0))
            self.assertTrue(port.profile.close(exercise(port, target, seconds=0.5), target))
            self.assertEqual(session.socket.sendto.call_count, 125)
            if isinstance(self, Paired):
                self.check_with_tool(port)
            message.motorState.state = message.motorState.MOTORS_OFF
            with self.assertRaisesRegex(Hold, "egm-state"):
                port.read()


class UR(unittest.TestCase):
    def test_installed_surface_only(self):
        import rtde_control
        import rtde_receive

        for t, names in (
            (
                rtde_control.RTDEControlInterface,
                "isConnected isProgramRunning isJointsWithinSafetyLimits moveJ",
            ),
            (
                rtde_receive.RTDEReceiveInterface,
                "getActualQ getActualQd getTimestamp getSafetyMode getRobotMode isConnected",
            ),
        ):
            for name in names.split():
                self.assertTrue(callable(getattr(t, name)))
        self.assertIn("asynchronous", rtde_control.RTDEControlInterface.moveJ.__doc__)

    def test_native_path_translation(self):
        import rtde_control as rtde

        from robotics.ports import UniversalRobots

        class VirtualControl:
            def __init__(self):
                self.commands = []
                self.timestamp = 0
                self.q = [0.0] * 6

            def isConnected(self):
                return True

            def isProgramRunning(self):
                return True

            def isJointsWithinSafetyLimits(self, q):
                return len(q) == 6

            def getSafetyMode(self):
                return 1

            def getRobotMode(self):
                return 7

            def getActualQ(self):
                return list(self.q)

            def getActualQd(self):
                return [0.0] * 6

            def getTimestamp(self):
                self.timestamp += 1
                return (self.timestamp + 1) // 2

            def moveJ(self, q, speed, acceleration, asynchronous):
                if asynchronous is not False:
                    return False
                # Compile the same parameters in the native Path library, in memory only.
                entry = rtde.PathEntry(
                    rtde.PathEntry.MoveJ,
                    rtde.PathEntry.PositionJoints,
                    [*q, speed, acceleration, 0.0],
                )
                path = rtde.Path()
                path.addEntry(entry)
                self.commands.append(path.toScriptCode())
                self.q = list(q)
                return True

        for model in ("ur3e", "ur5e", "ur7e", "ur12e"):
            unit = VirtualControl()
            p, start = fixture(model)
            port = UniversalRobots(p, unit, unit)
            target = replace(start, q=(0.02, 0, 0, 0, 0, 0))
            self.assertEqual(exercise(port, target), target)
            self.assertEqual(len(unit.commands), 1)
            self.assertIn(
                "movej([0.02,0,0,0,0,0],a=0.4,v=0.15,r=0)", unit.commands[0].replace(" ", "")
            )

            if isinstance(self, Paired):
                self.check_with_tool(port)


class Paired(ABB, UR):
    """Exercise a full EGM or native UR path fixture plus an in-process gripper."""

    def check_with_tool(self, bare):
        from datetime import timedelta

        import robotiq_grippers as sdk

        from robotics.actuator import SDK_PIN, WithRobotiq

        fake = sdk.make_fake_gripper()
        self.assertEqual(sdk.activate(fake, timedelta(seconds=4)), sdk.ActivationResult.Activated)
        device = sdk.profile_named("2f_140")
        self.assertEqual(
            sdk.open(
                fake, device, speed=device.min_speed, effort=0.1, timeout=timedelta(seconds=5)
            ).outcome,
            sdk.MotionOutcome.Reached,
        )
        port = WithRobotiq(
            bare, sdk=sdk, handle=fake, tool="2f_140", revision="sim", sdk_pin=SDK_PIN
        )
        workflow(self, port)


class FR3(unittest.TestCase):
    def test_local_sim(self):
        import ipaddress
        import time

        import franky
        from franky_sim import SimulationServer
        from franky_sim.mujoco_simulator import MujocoSimulator

        with MujocoSimulator(enable_visualization=False) as sim:
            model = sim.add_robot()
            with SimulationServer(sim) as server:
                server.run_async()
                self.assertTrue(ipaddress.ip_address(model.hostname).is_loopback)
                robot = franky.Robot(model.hostname, realtime_config=franky.RealtimeConfig.Ignore)
                q = tuple(map(float, robot.state.q))
                p, _ = fixture("fr3")
                p = replace(
                    p,
                    axes=tuple((x - 0.1, x + 0.1) for x in q),
                )
                hand = franky.Gripper(model.hostname)
                port = Franka(p, robot, franky, hand)
                host = Monitor(p)
                arm = host.drive(port)
                # Controller state has a native clock. Let the simulator advance it.
                arm._sleep = time.sleep
                arm.poll()
                time.sleep(0.025)
                start = arm.poll()
                goal = replace(start, q=(start.q[0] + 0.012, *start.q[1:]))
                host.ticket = Step("sim", start, goal, 15)
                time.sleep(0.025)
                reached = arm.execute(host.ticket)
                self.assertTrue(p.close(reached, goal))
                opened = replace(reached, gap=0.05)
                host.ticket = Step("hand", reached, opened, 15)
                time.sleep(0.025)
                self.assertTrue(p.close(arm.execute(host.ticket), opened))


class Robotiq(unittest.TestCase):
    def test_profiles(self):
        from datetime import timedelta

        import robotiq_grippers as sdk

        from robotics.actuator import OPENINGS, SDK_PIN, WithRobotiq
        from robotics.twins import Twin

        self.assertEqual(version("robotiq-grippers"), "3.2.0")
        for name, high in OPENINGS.items():
            with self.subTest(tool=name):
                # The only activation in this test is on a newly created SDK fake.
                fake = sdk.make_fake_gripper()
                port = WithRobotiq(
                    Twin("ur5e"),
                    sdk=sdk,
                    handle=fake,
                    tool=name,
                    revision="sim-only",
                    sdk_pin=SDK_PIN,
                )
                with self.assertRaises(Hold):
                    port.read()
                self.assertEqual(
                    sdk.activate(fake, timedelta(seconds=4)), sdk.ActivationResult.Activated
                )
                first = sdk.open(
                    fake,
                    sdk.profile_named(name),
                    speed=sdk.profile_named(name).min_speed,
                    effort=0.1,
                    timeout=timedelta(seconds=5),
                )
                self.assertEqual(first.outcome, sdk.MotionOutcome.Reached)
                before = port.read().pose
                goal = replace(before, gap=high * 0.4)
                after = exercise(port, goal)
                self.assertTrue(port.profile.close(after, goal))
                travelling = replace(after, q=(0.03, *after.q[1:]))
                self.assertTrue(port.profile.close(exercise(port, travelling), travelling))
                self.assertTrue(
                    port.profile.close(
                        exercise(port, replace(travelling, gap=high)), replace(travelling, gap=high)
                    )
                )


if __name__ == "__main__":
    suites = {
        "yam": (I2RT, None),
        "pf400": (PLR, None),
        "xarm": (UFactory, "xarm-python-sdk"),
        "abb": (ABB, "abb-robot-client"),
        "ur": (UR, "ur-rtde"),
        "fr3": (FR3, "franky-control"),
        "robotiq": (Robotiq, "robotiq-grippers"),
        "paired": (Paired, "robotiq-grippers"),
    }
    if len(sys.argv) != 2 or sys.argv[1] not in suites:
        sys.exit("select one of " + ", ".join(suites))
    suite, pkg = suites[sys.argv[1]]
    if pkg:
        print(pkg, version(pkg))
    else:
        print("source checkout selected by the test environment")
    result = unittest.TextTestRunner(verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(suite)
    )
    sys.exit(not result.wasSuccessful())
