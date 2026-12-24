"""An SDK handle never authorizes a move. The cell host owns interlocks and deadlines."""

import math
import time
from dataclasses import dataclass, replace
from threading import Lock
from typing import Optional, Tuple

YAM_DOF = {
    "yam": 6,
    "yam_pro": 6,
    "yam_ultra": 6,
    "yam_ultra_2": 6,
    "big_yam": 6,
    "yam_7dof_left": 7,
    "yam_7dof_right": 7,
}
JOINT_ONLY = ("lite6", "uf850")
DOF = {
    "pf400": 4,
    "pf400s": 4,
    "xarm5": 5,
    "xarm6": 6,
    "xarm7": 7,
    "lite6": 6,
    "uf850": 6,
    **YAM_DOF,
    "fr3": 7,
    "gofa": 6,
    "ur3e": 6,
    "ur5e": 6,
    "ur7e": 6,
    "ur12e": 6,
}
Vector = Tuple[float, ...]
Bounds = Tuple[float, float]


class Hold(RuntimeError):
    """A reason code only. Never propagate an SDK payload into the audit trail."""


def require(condition, reason):
    if not condition:
        raise Hold(reason)


def finite(x):
    return type(x) in (float, int) and abs(x) < 1e15 and math.isfinite(x)


def tag(x):
    return (
        type(x) is str and 0 < len(x) <= 96 and x.isascii() and x.isprintable() and x == x.strip()
    )


@dataclass(frozen=True)
class Identity:
    model: str
    unit: str  # opaque cell alias, never a serial
    firmware: str
    sdk: str
    tool: str
    tool_revision: str
    calibration: str  # includes frame, mounting, gear and tool transforms


@dataclass(frozen=True)
class Witness:
    identity: Identity
    sequence: int
    captured: float  # monotonic host time at acquisition, never caller receipt time
    healthy: bool  # independent controller, stationary precheck and interlock monitor


@dataclass(frozen=True)
class Pose:
    q: Vector  # radians, except the PF lift at index 0 in metres
    gap: Optional[float] = None  # jaw width in metres
    rail: Optional[float] = None  # native rail coordinate in metres


@dataclass(frozen=True)
class Sample:
    pose: Pose
    tick: Optional[float] = None  # native controller counter when available


@dataclass(frozen=True)
class Profile:
    identity: Identity
    axes: Tuple[Bounds, ...]
    gap: Optional[Bounds] = None
    rail: Optional[Bounds] = None

    def __post_init__(self):
        i = self.identity
        require(
            type(i) is Identity
            and all(
                tag(v) and v.lower() not in ("unknown", "unverified", "n/a", "*")
                for v in vars(i).values()
            ),
            "missing-pin",
        )
        require(
            i.model in DOF and type(self.axes) is tuple and len(self.axes) == DOF[i.model],
            "model-layout",
        )
        for pair in (*self.axes, *(v for v in (self.gap, self.rail) if v is not None)):
            require(
                type(pair) is tuple
                and len(pair) == 2
                and all(map(finite, pair))
                and pair[0] < pair[1],
                "limits",
            )
        require((i.tool == "none") == (self.gap is None), "tool-layout")
        if i.model in JOINT_ONLY:
            require(self.gap is None and self.rail is None, "joint-only")
        require(self.gap is None or self.gap[0] >= 0, "gap-limits")

    def check(self, p):
        require(type(p) is Pose and type(p.q) is tuple and len(p.q) == len(self.axes), "axes")
        for x, pair in zip((*p.q, p.gap, p.rail), (*self.axes, self.gap, self.rail)):
            if pair is None:
                require(x is None, "unsupported-axis")
            else:
                require(finite(x) and pair[0] <= x <= pair[1], "out-of-envelope")

    def linear(self, index):
        return self.identity.model.startswith("pf") and index == 0

    def close(self, a, b):
        self.check(a)
        self.check(b)
        return (
            all(
                abs(x - y) <= (0.0005 if self.linear(i) else 0.003)
                for i, (x, y) in enumerate(zip(a.q, b.q))
            )
            and (a.gap is None or abs(a.gap - b.gap) <= 0.00075)
            and (a.rail is None or abs(a.rail - b.rail) <= 0.0005)
        )


@dataclass(frozen=True)
class Step:
    key: str  # single-use host ticket
    start: Pose
    end: Pose
    expires: float  # monotonic deadline
    seconds: float = 1.0  # interpolation time for streaming ports only

    start_by: Optional[float] = None  # freshness boundary for pre-action evidence

    def channel(self, profile):
        require(
            tag(self.key)
            and finite(self.expires)
            and (self.start_by is None or (finite(self.start_by) and self.start_by <= self.expires))
            and finite(self.seconds)
            and 0.1 <= self.seconds <= 10,
            "ticket",
        )
        a, b = self.start, self.end
        profile.check(a)
        profile.check(b)
        changed = [name for name in ("q", "gap", "rail") if getattr(a, name) != getattr(b, name)]
        require(len(changed) == 1, "one-channel")
        # Segments are small and separately reviewed. Never clip or invent a waypoint.
        for j, (x, y) in enumerate(zip(a.q, b.q)):
            require(abs(x - y) <= (0.025 if profile.linear(j) else 0.25), "joint-step")
        if changed[0] == "rail":
            require(abs(b.rail - a.rail) <= 0.05, "rail-step")
        require(not profile.close(a, b), "below-resolution")
        return changed[0]


class Drive:
    """One exclusive arm session. Never auto-retry, reset, unlock or release the tool.

    observe() supplies a new sample from a trusted, independent cell monitor.
    approve(profile, step, witness) checks the exact path and a live lease before
    each SDK write. stop() requests the cell's independent supervised stop.
    Only True acknowledges receipt of that request. It never proves a stopped arm.
    """

    def __init__(self, port, *, observe, approve, stop, clock=time.monotonic, sleep=time.sleep):
        self._port = port
        self._profile = port.profile
        self._observe, self._approve, self._stop = observe, approve, stop
        self._clock, self._sleep = clock, sleep
        self._seq = -1
        self._captured = self._now = -1.0
        self._tick = None
        self._last = None
        self._spent = set()
        self._lock = Lock()
        self._pending = False
        self._closed = False
        self._reason = "two-readings-required"

    @property
    def profile(self):
        return self._profile

    @property
    def reason(self):
        return self._reason

    def _time(self):
        now = self._clock()
        require(finite(now) and now >= self._now and now >= 0, "host-clock")
        self._now = now
        return now

    def _witness(self):
        w = self._observe()
        require(
            type(w) is Witness
            and type(w.sequence) is int
            and self._seq < w.sequence
            and finite(w.captured)
            and w.captured > self._captured,
            "replay",
        )
        self._seq = w.sequence
        require(0 <= self._time() - w.captured <= 0.2, "stale")
        self._captured = w.captured
        require(
            type(w.identity) is Identity
            and w.identity == self.profile.identity
            and self._port.profile == self.profile,
            "identity-change",
        )
        require(w.healthy is True, "interlock")
        return w

    def _sample(self):
        begun = self._time()
        self._witness()
        s = self._port.read()
        require(type(s) is Sample, "bad-sample")
        if s.tick is not None or self._tick is not None:
            require(
                finite(s.tick) and s.tick >= 0 and (self._tick is None or s.tick > self._tick),
                "controller-replay",
            )
            self._tick = s.tick
        self.profile.check(s.pose)
        self._witness()
        require(self._time() - begun <= 0.2, "slow-read")
        return s.pose

    def _fault(self, reason):
        self._last = None
        self._reason = reason
        if self._pending:
            self._closed = True
            self._reason = "reconcile"
            try:
                if self._stop() is not True:
                    self._reason = "stop-unconfirmed"
            except Exception:
                self._reason = "stop-unconfirmed"

    def _exclusive(self, fn, *args):
        require(self._lock.acquire(blocking=False), "busy")
        try:
            require(not self._closed, self._reason)
            try:
                return fn(*args)
            except Hold as exc:
                self._fault(str(exc))
                raise
            except Exception:
                self._fault("sdk-failure")
            except BaseException:
                self._fault("interrupted")
                raise
            raise Hold("sdk-failure")
        finally:
            self._lock.release()

    def poll(self):
        return self._exclusive(self._poll)

    def _poll(self):
        prior = self._captured
        here = self._sample()
        matched = (
            self._captured - prior <= 0.5
            and self._last is not None
            and self.profile.close(self._last, here)
        )
        self._last = here
        self._reason = None if matched else "two-readings-required"
        return here

    def validate(self, step):
        require(type(step) is Step, "ticket")
        channel = step.channel(self.profile)
        if hasattr(self._port, "validate"):
            self._port.validate(channel, step)
        return channel

    def execute(self, step):
        return self._exclusive(self._execute, step)

    def _execute(self, step):
        channel = self.validate(step)
        require(step.key not in self._spent, "spent")
        self._spent.add(step.key)
        require(self.reason is None, "held")
        require(self._time() < step.expires, "expired")
        here = self._poll()
        require(self.reason is None and self.profile.close(here, step.start), "start-mismatch")

        def authorize():
            w = self._witness()
            require(self._approve(self.profile, step, w) is True, "no-lease")
            now = self._time()
            require(now < step.expires and now - w.captured <= 0.2, "expired")
            if not self._pending and step.start_by is not None:
                require(now < step.start_by, "evidence-expired")
            self._pending = True

        self._port.write(channel, step, authorize, self._time, self._sleep)
        require(self._pending, "no-dispatch")
        self._last = None
        if channel == "gap" and self.profile.identity.tool == "franka-hand":
            final = self._settle_hand(step)
        else:
            for _ in range(2):
                self._sleep(0.01)
                final = self._poll()
                require(self.profile.close(final, step.end), "endpoint")
                require(self._time() <= step.expires, "timeout")
        require(self.reason is None, "unstable")
        self._pending = False
        return final

    def _settle_hand(self, step):
        """A Franka Hand ACK can precede physical settling. Never repeat a command."""
        deadline = min(step.expires, self._time() + 1.0)
        goal = step.end.gap
        direction = 1 if goal > step.start.gap else -1
        previous = step.start.gap
        stalled = matched = 0
        for _ in range(100):
            self._sleep(0.01)
            require(self._time() <= deadline, "hand-timeout")
            here = self._poll()
            require(self._time() <= deadline, "hand-timeout")
            require(self.profile.close(here, replace(step.end, gap=here.gap)), "hand-arm-drift")
            change = direction * (here.gap - previous)
            require(change >= -0.00005 and direction * (here.gap - goal) <= 0.0001, "hand-reversal")
            stalled = stalled + 1 if change < 0.000001 else 0
            require(stalled < 8, "hand-stall")
            matched = (
                matched + 1 if self.profile.close(here, step.end) and abs(change) <= 0.0001 else 0
            )
            if matched == 2:
                return here
            previous = here.gap
        raise Hold("hand-timeout")
