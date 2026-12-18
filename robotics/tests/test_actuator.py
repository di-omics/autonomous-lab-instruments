from dataclasses import replace
from types import SimpleNamespace as Obj
from unittest import TestCase

from robotics.actuator import SDK_PIN, WithRobotiq
from robotics.core import Hold
from robotics.twins import Twin

from .helpers import exercise


class ActuatorTests(TestCase):
    def setUp(self):
        self.health = Obj(
            reachable=True,
            active=True,
            needs_recover=False,
            has_major_fault=False,
            fault=Obj(raw=lambda: 0),
        )
        self.status = Obj(object_detection=3, opening_metres=0.13)
        self.outcome = 0
        self.requests = 0
        self.device = Obj(min_speed=0.03, min_opening=0.0, max_opening=0.14)
        self.sdk = Obj(
            profile_named=lambda tool: self.device,
            ConnectionState=Obj(Operational=2),
            ObjectDetection=Obj(AtRequestedPosition=3),
            MotionOutcome=Obj(Reached=0),
            get_health=lambda _: self.health,
            get_state=lambda *_: self.status,
            move_to=self.move,
        )
        self.robot = Twin("ur7e")
        self.port = self.attach()

    def attach(self):
        return WithRobotiq(
            self.robot,
            sdk=self.sdk,
            handle=Obj(connection_state=lambda: 2),
            tool="2f_140",
            revision="sim-only",
            sdk_pin=SDK_PIN,
        )

    def move(self, hand, width, device, **kwargs):
        self.requests += 1
        self.status.opening_metres = width
        return Obj(outcome=self.outcome)

    def test_contact_or_timeout_is_ambiguous_even_if_width_agrees(self):
        for outcome in (1, 2, 3):
            self.outcome = outcome
            goal = replace(self.port.read().pose, gap=self.status.opening_metres - 0.005)
            with self.assertRaisesRegex(Hold, "hand-outcome"):
                exercise(self.port, goal)
        self.assertEqual(self.requests, 3)
        self.assertEqual(self.robot.writes, 0)

    def test_faulted_or_inactive(self):
        for name in ("needs_recover", "has_major_fault", "reachable", "active"):
            setattr(self.health, name, not getattr(self.health, name))
            with self.assertRaisesRegex(Hold, "hand-fault"):
                self.port.read()
            setattr(self.health, name, not getattr(self.health, name))
        self.status.object_detection = 2
        with self.assertRaisesRegex(Hold, "hand-contact"):
            self.port.read()

    def test_wrong_tool_and_profile(self):
        self.device.max_opening = 0.085
        with self.assertRaisesRegex(Hold, "tool-profile"):
            self.attach()
        self.robot = Twin("yam")
        with self.assertRaisesRegex(Hold, "second-tool"):
            self.attach()
