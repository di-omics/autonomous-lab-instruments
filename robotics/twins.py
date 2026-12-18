"""Synthetic endpoints and a virtual clock. These are never physical configurations."""

from dataclasses import replace

from .core import DOF, YAM_DOF, Drive, Hold, Identity, Pose, Profile, Sample, Witness
from .ports import BINDINGS, U_TYPES


class Clock:
    def __init__(self):
        self.t = 1.0

    def now(self):
        return self.t

    def sleep(self, dt):
        self.t += dt


class Monitor:
    def __init__(self, profile):
        self.clock = Clock()
        self.identity = profile.identity
        self.sequence = self.stops = 0
        self.healthy = True
        self.ticket = None
        self.replay = False
        self.delay = 0.0

    def observe(self):
        self.clock.sleep(0.0001)
        if not self.replay:
            self.sequence += 1
        return Witness(self.identity, self.sequence, self.clock.now() - self.delay, self.healthy)

    def stop(self):
        self.stops += 1
        return True

    def drive(self, port):
        return Drive(
            port,
            observe=self.observe,
            approve=lambda profile, step, w: self.ticket == step,
            stop=self.stop,
            clock=self.clock.now,
            sleep=self.clock.sleep,
        )


def fixture(model, *, with_track=False, unit="sim-A"):
    n = DOF[model]
    tool, gap = "none", None
    rail = (0.0, 0.7) if with_track else None
    q = (0.0,) * n
    if model in YAM_DOF:
        tool, gap = "linear4310", (0.0, 0.096)
    if model.startswith("pf"):
        tool, gap = "pf-servo", (0.069, 0.134)
        q = (0.301125, 0.0, 3.141592653589793, 3.141592653589793)
    if model.startswith("xarm"):
        tool, gap = "bio-g2", (0.071, 0.150)
    if model == "fr3":
        tool, gap = "franka-hand", (0.0, 0.08)
        q = (0.0, -0.6, 0.0, -2.0, 0.0, 1.5, 0.7)
    if model in YAM_DOF:
        family = "yam"
    elif model in U_TYPES:
        family = "xarm"
    else:
        family = next(k for k in BINDINGS if model.startswith(k))
    identity = Identity(
        model, unit, "sim-fw-1", BINDINGS[family][0], tool, "sim-tool-1", "sim-frame-1"
    )
    # A deliberately narrow, fictional window around a test pose.
    bounds = tuple((x - 0.35, x + 0.35) for x in q)
    if model in YAM_DOF and n == 6:
        bounds = (bounds[0], (0.0, 0.35), (0.0, 0.35), *bounds[3:])
    if model.startswith("pf"):
        bounds = ((0.01, 0.4), *bounds[1:])
    return (
        Profile(identity, bounds, gap, rail),
        Pose(q, gap[1] if gap else None, 0.1 if rail else None),
    )


class Twin:
    """Deterministic endpoint double. No claims about forces, reach or hardware."""

    def __init__(self, model, **kwargs):
        self.profile, self.pose = fixture(model, **kwargs)
        self.writes = self.reads = 0
        self.fault = ""

    def read(self):
        self.reads += 1
        if self.fault == "disconnected":
            raise ConnectionError()
        if self.fault == "partial":
            return Sample(replace(self.pose, q=self.pose.q[:-1]))
        if self.fault == "nan":
            return Sample(replace(self.pose, q=(float("nan"), *self.pose.q[1:])))
        return Sample(self.pose, self.reads)

    def write(self, channel, step, authorize, clock, sleep):
        authorize()
        self.writes += 1
        sleep(step.seconds)
        if self.fault == "refused":
            raise Hold("refused")
        if self.fault != "jam":
            self.pose = step.end
        if self.fault == "lost":
            raise TimeoutError()
