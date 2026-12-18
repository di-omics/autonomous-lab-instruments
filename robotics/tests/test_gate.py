import unittest
from dataclasses import replace

from robotics.core import DOF, Hold, Pose, Profile, Step, Witness
from robotics.twins import Monitor, Twin


class GateTests(unittest.TestCase):
    def prepare(self, model="yam"):
        self.twin = Twin(model)
        self.host = Monitor(self.twin.profile)
        self.arm = self.host.drive(self.twin)
        self.start = self.arm.poll()
        self.assertIsNotNone(self.arm.reason)
        self.arm.poll()
        self.assertIsNone(self.arm.reason)
        q = self.start.q
        self.end = replace(self.start, q=(*q[:-1], q[-1] + 0.02))
        self.host.ticket = self.step = Step("move-1", self.start, self.end, 10)

    def test_offline_joint_example_and_unreviewed_accessories(self):
        from robotics.__main__ import joint_trial
        from robotics.core import JOINT_ONLY

        for model in DOF:
            row = joint_trial(model)
            self.assertTrue(row["as_expected"])
            self.assertEqual(len(row["positions"]), DOF[model])
        for model in JOINT_ONLY:
            p = Twin(model).profile
            with self.assertRaisesRegex(Hold, "joint-only"):
                replace(p, rail=(0, 0.1))
            with self.assertRaisesRegex(Hold, "joint-only"):
                replace(p, identity=replace(p.identity, tool="bio-g2"), gap=(0.071, 0.150))

    def test_each_profile_moves_once_then_rejects_replay(self):
        for model in DOF:
            with self.subTest(model=model):
                self.prepare(model)
                self.assertEqual(self.arm.execute(self.step), self.end)
                with self.assertRaisesRegex(Hold, "spent"):
                    self.arm.execute(self.step)
                self.assertEqual(self.twin.writes, 1)

    def test_swaps_drift_and_recovery(self):
        for model in DOF:
            for field in (
                "unit",
                "firmware",
                "sdk",
                "tool",
                "tool_revision",
                "calibration",
                "model",
            ):
                with self.subTest(model=model, field=field):
                    self.prepare(model)
                    pinned = self.host.identity
                    self.host.identity = replace(pinned, **{field: "different"})
                    with self.assertRaisesRegex(Hold, "identity-change"):
                        self.arm.execute(self.step)
                    self.assertEqual(self.twin.writes, 0)
                    self.host.identity = pinned
                    self.host.replay = True
                    with self.assertRaisesRegex(Hold, "replay"):
                        self.arm.poll()
                    self.host.replay = False
                    self.arm.poll()
                    self.assertIsNotNone(self.arm.reason)
                    self.arm.poll()
                    self.assertIsNone(self.arm.reason)
                    with self.assertRaisesRegex(Hold, "spent"):
                        self.arm.execute(self.step)

    def test_missing_faulty_and_stale_data(self):
        for model in DOF:
            for issue in ("nan", "partial", "disconnected", "unhealthy", "future", "old", "repeat"):
                with self.subTest(model=model, issue=issue):
                    self.prepare(model)
                    self.twin.fault = issue
                    self.host.replay = issue == "repeat"
                    self.host.healthy = issue != "unhealthy"
                    self.host.delay = {"future": -1, "old": 0.21}.get(issue, 0)
                    with self.assertRaises(Hold):
                        self.arm.execute(self.step)
                    self.assertIsNotNone(self.arm.reason)
                    self.assertEqual(self.twin.writes, 0)

    def test_uncertainty_is_terminal_even_after_clean_replies(self):
        for model in DOF:
            for issue in ("lost", "jam", "refused", "late"):
                with self.subTest(model=model, issue=issue):
                    self.prepare(model)
                    self.twin.fault = issue
                    if issue == "late":
                        self.host.ticket = self.step = replace(self.step, expires=1.5)
                    with self.assertRaises(Hold):
                        self.arm.execute(self.step)
                    self.assertEqual(self.arm.reason, "reconcile")
                    self.twin.fault = ""
                    with self.assertRaisesRegex(Hold, "reconcile"):
                        self.arm.poll()
                    with self.assertRaisesRegex(Hold, "reconcile"):
                        self.arm.execute(replace(self.step, key="retry"))
                    self.assertEqual((self.twin.writes, self.host.stops), (1, 1))

    def test_controls_are_independent_and_redact_exceptions(self):
        self.prepare()
        self.host.ticket = None
        with self.assertRaisesRegex(Hold, "no-lease"):
            self.arm.execute(self.step)
        self.assertEqual(self.twin.writes, 0)
        self.prepare()
        self.arm._observe = lambda: Witness(
            self.host.identity, 99, self.host.clock.now() + 0.0005, True
        )
        with self.assertRaisesRegex(Hold, "stale"):
            self.arm.poll()
        self.prepare()
        self.twin.read = lambda: (_ for _ in ()).throw(RuntimeError("sensitive"))
        with self.assertRaisesRegex(Hold, "^sdk-failure$") as e:
            self.arm.poll()
        self.assertIsNone(e.exception.__context__)

    def test_reentrant_command_and_lease_delay(self):
        self.prepare()

        def permit(*args):
            with self.assertRaisesRegex(Hold, "busy"):
                self.arm.execute(self.step)
            self.host.clock.sleep(1)
            return True

        self.arm._approve = permit
        with self.assertRaisesRegex(Hold, "expired"):
            self.arm.execute(self.step)
        self.assertEqual(self.twin.writes, 0)

    def test_no_bad_steps(self):
        self.prepare()
        s = self.step
        for bad in (
            replace(s, expires=0),
            replace(s, seconds=True),
            replace(s, seconds=1e309),
            replace(s, key=""),
            replace(s, start=self.end, end=self.start),
            replace(s, end=replace(self.end, gap=0.02)),
            replace(s, end=self.start),
            replace(s, end=replace(self.end, rail=0.0)),
            replace(s, end=Pose((0,))),
        ):
            self.prepare()
            self.host.ticket = bad
            with self.assertRaises(Hold):
                self.arm.execute(bad)
            self.assertEqual(self.twin.writes, 0)
        for val in (0.29, 3, True, float("nan"), float("-inf"), "zero", None, 10**500):
            self.prepare()
            self.host.ticket = bad = replace(s, end=Pose((val, 0, 0, 0, 0, 0), 0.096))
            with self.assertRaises(Hold):
                self.arm.execute(bad)
            self.assertEqual(self.twin.writes, 0)

    def test_malformed_profile_and_host_clock(self):
        self.prepare()
        p = self.twin.profile
        for firmware in ("", None, "unknown", "*", "a\nb"):
            with self.assertRaises(Hold):
                replace(p, identity=replace(p.identity, firmware=firmware))
        with self.assertRaises(Hold):
            Profile(p.identity, ())
        self.host.clock.t = 0
        with self.assertRaisesRegex(Hold, "host-clock"):
            self.arm.poll()

    def test_host_stop_failure(self):
        for stop in (lambda: 1 / 0, lambda: False, lambda: None, lambda: 1):
            self.prepare()
            self.arm._stop = stop
            self.twin.fault = "lost"
            with self.assertRaises(Hold):
                self.arm.execute(self.step)
            self.assertEqual(self.arm.reason, "stop-unconfirmed")
            with self.assertRaisesRegex(Hold, "stop-unconfirmed"):
                self.arm.poll()
            self.assertEqual(self.twin.writes, 1)

    def test_fresh_pair_required_after_interruption(self):
        self.prepare()
        self.host.clock.sleep(2)
        with self.assertRaisesRegex(Hold, "start-mismatch"):
            self.arm.execute(self.step)
        self.assertEqual(self.twin.writes, 0)
        self.arm.poll()
        self.assertIsNotNone(self.arm.reason)
        self.arm.poll()
        self.assertIsNone(self.arm.reason)


class SettlingHandTests(unittest.TestCase):
    def exercise(self, widths, *, drift=False):
        twin = Twin("fr3")
        twin.pose = replace(twin.pose, gap=0.04)
        host = Monitor(twin.profile)
        arm = host.drive(twin)
        before = twin.pose
        arm.poll()
        arm.poll()
        stream = iter(widths)
        sample = twin.read

        def read():
            s = sample()
            if twin.writes:
                q = (0.012, *before.q[1:]) if drift else before.q
                return replace(s, pose=Pose(q, next(stream, s.pose.gap)))
            return s

        twin.read = read
        host.ticket = Step("hand", before, replace(before, gap=0.05), 10)
        try:
            return arm.execute(host.ticket)
        finally:
            self.assertEqual(twin.writes, 1)

    def test_ack_precedes_convergence(self):
        result = self.exercise([0.0484, 0.0489, 0.0491, 0.0494, 0.04953, 0.0496, 0.04966])
        self.assertAlmostEqual(result.gap, 0.04966)

    def test_no_second_write_or_tolerance_relaxation(self):
        for fault, widths in (
            ("hand-stall", [0.0484] * 20),
            ("hand-reversal", [0.048, 0.043]),
            ("hand-reversal", [0.051]),
            ("hand-timeout", [0.041 + i * 0.00001 for i in range(110)]),
        ):
            with self.assertRaisesRegex(Hold, fault):
                self.exercise(widths)
        with self.assertRaisesRegex(Hold, "hand-arm-drift"):
            self.exercise([0.0484], drift=True)
