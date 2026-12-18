"""Compose an arm without an integral tool and an existing Robotiq session."""

from dataclasses import replace
from datetime import timedelta

from .core import Sample, require, tag
from .ports import number

SDK_PIN = "robotiq-grippers@8e0edd391dec555b1902d925b002f6053a0680bc"
OPENINGS = {
    "2f_85": 0.085,
    "2f_140": 0.140,
    "hand_e": 0.050,
    "hand_e_100": 0.100,
    "hand_e_c10": 0.040,
}


class WithRobotiq:
    """Width control only. A blocked closing motion never implies a verified grasp.

    The cell's calibration pin must bind the tool unit, physical mounting, payload,
    gripper profile and finger geometry. The SDK cannot infer them from a register.
    """

    def __init__(self, port, *, sdk, handle, tool, revision, sdk_pin):
        require(port.profile.gap is None and port.profile.identity.tool == "none", "second-tool")
        require(tool in OPENINGS and sdk_pin == SDK_PIN and tag(revision), "tool-pin")
        self._device = sdk.profile_named(tool)
        require(
            self._device is not None
            and number(self._device.min_opening) == 0
            and number(self._device.max_opening) == OPENINGS[tool],
            "tool-profile",
        )
        self._arm, self._base = port, port.profile
        self._sdk, self._hand = sdk, handle
        self.profile = replace(
            self._base,
            identity=replace(self._base.identity, tool=tool, tool_revision=revision),
            gap=(0.0, OPENINGS[tool]),
        )

    def _health(self):
        require(self._base == self._arm.profile, "arm-changed")
        require(self._hand.connection_state() == self._sdk.ConnectionState.Operational, "hand-link")
        health = self._sdk.get_health(self._hand)
        require(
            health.reachable is True
            and health.active is True
            and health.needs_recover is False
            and health.has_major_fault is False
            and number(health.fault.raw()) == 0,
            "hand-fault",
        )

    def read(self):
        self._health()
        base = self._arm.read()
        self._base.check(base.pose)
        jaw = self._sdk.get_state(self._hand, self._device)
        self._health()
        require(
            jaw.object_detection == self._sdk.ObjectDetection.AtRequestedPosition, "hand-contact"
        )
        return Sample(replace(base.pose, gap=number(jaw.opening_metres)), base.tick)

    @staticmethod
    def _bare(step):
        return replace(step, start=replace(step.start, gap=None), end=replace(step.end, gap=None))

    def validate(self, channel, step):
        require(self._base == self._arm.profile, "arm-changed")
        if channel != "gap":
            bare = self._bare(step)
            require(bare.channel(self._base) == channel, "arm-channel")
            if hasattr(self._arm, "validate"):
                self._arm.validate(channel, bare)

    def write(self, channel, step, authorize, clock, sleep):
        self._health()
        if channel == "gap":
            authorize()
            answer = self._sdk.move_to(
                self._hand,
                step.end.gap,
                self._device,
                speed=self._device.min_speed,
                effort=0.1,
                timeout=timedelta(seconds=5),
            )
            require(answer.outcome == self._sdk.MotionOutcome.Reached, "hand-outcome")
        else:
            bare = self._bare(step)

            def checked():
                self._health()
                authorize()

            self._arm.write(channel, bare, checked, clock, sleep)
