"""A seated handoff through a shared fixture, a mock inlet, or a weighing carrier.

The host teaches the path and verifies the cell independently. A vision provider can
supply observations only. No language model receives an SDK object or a motion API.
"""

import json
import math
from dataclasses import dataclass, field, replace
from hashlib import sha256
from threading import Lock
from typing import Optional

from .core import Hold, Pose, Step, Vector, finite, require, tag

PHASES = ("approach", "grip", "lift", "carry", "insert", "release", "withdraw", "confirm")
PLATE = (0.12776, 0.08548)


@dataclass(frozen=True)
class Route:
    # Joint waypoints in the commissioned frame. None can be filled by a detector.
    start: Pose
    pickup: Vector
    lifted: Vector
    above: Vector
    landed: Vector
    clear: Vector
    width: float


@dataclass(frozen=True)
class Job:
    key: str
    item: str
    source: str
    target: str
    task: str  # handoff, inlet, weigh
    provider: str  # astra, fable, dream, fixture
    revision: str
    frame: str  # view-to-fixture calibration
    route: Route
    span: float  # approved parallel-jaw grip span, metres
    reference_g: Optional[float] = None  # mass of a sealed test weight

    def steps(self, profile):
        require(
            self.task in ("handoff", "inlet", "weigh")
            and self.provider in ("astra", "fable", "dream", "fixture"),
            "job",
        )
        require(
            all(
                map(tag, (self.key, self.item, self.source, self.target, self.revision, self.frame))
            )
            and self.source != self.target
            and len(self.key) <= 68,
            "job",
        )
        r = self.route
        require(
            type(r) is Route and type(r.start) is Pose and finite(self.span) and finite(r.width),
            "route",
        )
        require(profile.gap is not None and profile.identity.tool != "hand_e_c10", "tool-shape")
        require(self.frame == profile.identity.calibration, "wrong-frame")
        if self.task == "weigh":
            require(
                finite(self.reference_g) and self.reference_g > 0 and self.span in (0.04, 0.1),
                "weight-reference",
            )
        else:
            require(self.span in PLATE and self.reference_g is None, "plate-span")
        require(
            finite(r.start.gap)
            and r.start.gap >= self.span + 0.003
            and abs(r.width - self.span) <= 0.0003
            and r.width > 0,
            "tool-fit",
        )
        approach = replace(r.start, q=r.pickup)
        grasp = replace(approach, gap=r.width)
        place = replace(grasp, q=r.landed)
        poses = (
            r.start,
            approach,
            grasp,
            replace(grasp, q=r.lifted),
            replace(grasp, q=r.above),
            place,
            replace(place, gap=r.start.gap),
            replace(r.start, q=r.clear),
        )
        steps = tuple(
            Step(f"{self.key}/{phase}", a, b, 0, seconds=2.0)
            for phase, a, b in zip(PHASES, poses, poses[1:])
        )
        for step in steps:
            step.channel(profile)
        return steps


@dataclass(frozen=True)
class Capture:
    """Raw image and metadata from the host's calibrated camera."""

    ticket: str
    calibration: str
    sequence: int
    captured: float
    image: bytes = field(repr=False)


@dataclass(frozen=True)
class Frame:
    ticket: str
    provider: str
    revision: str
    calibration: str
    sequence: int
    captured: float
    digest: str
    prediction: str  # strict JSON in the coordinates of this fixture


@dataclass(frozen=True)
class Sensors:
    ticket: str
    sequence: int
    captured: float
    item: str
    source: str
    target: str
    clear: bool  # independent interlock, collision, door and receiver readiness
    source_empty: bool
    target_empty: bool
    supported: bool  # independent contact/seat sensor at occupied fixture
    retained: bool  # independent grip or carrier latch sensor
    contact_n: float
    balance_g: tuple = ()  # ordered (monotonic time, net grams) after tare


def _unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "duplicate-field")
    return result


def _view(job, frame, phase):
    require(
        (frame.provider, frame.revision, frame.calibration)
        == (job.provider, job.revision, job.frame),
        "vision-pin",
    )
    require(
        type(frame.digest) is str
        and len(frame.digest) == 64
        and set(frame.digest) <= set("0123456789abcdef"),
        "frame-hash",
    )
    require(type(frame.prediction) is str and len(frame.prediction) <= 2048, "vision-schema")
    try:
        v = json.loads(frame.prediction, object_pairs_hook=_unique)
    except (ValueError, RecursionError):
        raise Hold("vision-schema") from None
    require(
        type(v) is dict
        and set(v)
        == {
            "sha256",
            "item",
            "at",
            "visible",
            "confidence",
            "dx_m",
            "dy_m",
            "yaw_rad",
            "uncertainty_m",
        },
        "vision-schema",
    )
    require(
        v["sha256"] == frame.digest and v["visible"] is True and v["item"] == job.item,
        "vision-identity",
    )
    at = (
        job.source
        if phase in ("approach", "grip", "lift")
        else ("tool" if phase in ("carry", "insert") else job.target)
    )
    require(v["at"] == at, "vision-location")
    dx, dy, yaw, u, confidence = (
        v[k] for k in ("dx_m", "dy_m", "yaw_rad", "uncertainty_m", "confidence")
    )
    require(
        all(map(finite, (dx, dy, yaw, u, confidence))) and u >= 0 and 0.95 <= confidence <= 1,
        "vision-confidence",
    )
    # Worst corner of the rotated footprint plus a conservative error bound.
    # Dimensions and margins here are fixture assumptions, not vendor clearances.
    length, width = (job.span, job.span) if job.task == "weigh" else PLATE
    margin = 0.00075 if job.task == "inlet" else 0.0015
    c, s = abs(math.cos(yaw)), abs(math.sin(yaw))
    require(
        abs(yaw) <= 0.05
        and abs(dx) + u + (length * c + width * s) / 2 <= length / 2 + margin
        and abs(dy) + u + (width * c + length * s) / 2 <= width / 2 + margin,
        "alignment",
    )


def _weight(triplet, expected, since, now):
    require(type(triplet) is tuple and len(triplet) == 3, "balance-samples")
    prior = since
    samples = []
    for pair in triplet:
        require(type(pair) is tuple and len(pair) == 2 and all(map(finite, pair)), "balance-format")
        t, grams = pair
        require(prior < t <= now and now - t <= 0.2, "balance-stale")
        samples.append(grams)
        prior = t
    require(
        triplet[-1][0] - triplet[0][0] >= 0.05
        and max(samples) - min(samples) <= 0.01
        and all(abs(x - expected) <= 0.02 for x in samples),
        "balance-disagreement",
    )


def _witness(job, phase, sensor, since):
    require(
        (sensor.item, sensor.source, sensor.target) == (job.item, job.source, job.target),
        "sensor-identity",
    )
    require(
        sensor.clear is True
        and finite(sensor.contact_n)
        and 0 <= sensor.contact_n <= (1.0 if job.task == "inlet" else 2.0),
        "interlock",
    )
    at_source = phase in ("approach", "grip", "lift")
    at_target = phase in ("release", "withdraw", "confirm")
    held = phase in ("lift", "carry", "insert", "release")
    require(
        sensor.source_empty is (not at_source) and sensor.target_empty is (not at_target),
        "occupancy",
    )
    require(sensor.retained is held, "grip-witness")
    require(sensor.supported is (at_source or at_target), "seat-witness")
    if job.task == "weigh" and phase in ("approach", "confirm"):
        _weight(
            sensor.balance_g,
            0.0 if phase == "approach" else job.reference_g,
            since,
            sensor.captured,
        )


@dataclass(frozen=True)
class Event:
    phase: str
    elapsed_us: int
    pose: Pose
    retained_before: bool
    supported_before: bool
    custody_after: str


class Transfer:
    """Single-use phase gate. On a failed check keep the last confirmed custody."""

    def __init__(self, job, arm, *, clock):
        self.job, self._arm, self._clock = job, arm, clock
        self._steps = job.steps(arm.profile)
        for step in self._steps:
            arm.validate(step)
        self._after = self._began = clock()
        self._events = []
        self._seq = (-1, -1)
        self._frames = set()
        self._lock = Lock()
        self._index = 0
        self._claimed = False
        self.hold = None
        self.custody = "unconfirmed"

    @property
    def events(self):
        return tuple(self._events)

    @property
    def profile(self):
        return self._arm.profile

    @property
    def phase(self):
        return PHASES[self._index] if self._index < len(PHASES) else "complete"

    @property
    def ticket(self):
        return f"{self.job.key}/{self.phase}"

    def relay(self, job, receiver):
        """Consume a complete placement once. The next arm must observe the fixture anew."""
        require(self._lock.acquire(blocking=False), "busy")
        try:
            require(
                self.phase == "complete"
                and self.hold is None
                and not self._claimed
                and self.job.task == "handoff"
                and self.custody == job.source == self.job.target
                and job.item == self.job.item
                and job.task != "weigh"
                and self.job.key != job.key
                and self._arm.profile.identity.unit != receiver.profile.identity.unit,
                "handoff-unproven",
            )
            next_leg = Transfer(job, receiver, clock=self._clock)
            next_leg._frames.update(self._frames)
            self._claimed = True
            return next_leg
        finally:
            self._lock.release()

    def advance(self, frame, sensors):
        """A host-supplied prediction, pinned and timed by the host."""
        self._process(frame, sensors, Frame, None)

    def advance_image(self, capture, sensors, detector):
        """Ask a pinned detector for an observation, with no control handle."""
        self._process(capture, sensors, Capture, detector)

    def _process(self, data, sensors, kind, detector):
        require(self._lock.acquire(blocking=False), "busy")
        try:
            require(self.hold is None and self.phase != "complete", "closed")
            try:
                if kind is Capture:
                    self._fresh(data, sensors, Capture)
                    _witness(self.job, self.phase, sensors, self._after)
                    data = self._detect(data, sensors, detector)
                self._advance(data, sensors)
            except Hold as exc:
                self.hold = str(exc)
                raise
            except Exception:
                self.hold = "invalid-evidence"
            except BaseException:
                self.hold = "interrupted"
                raise
            if self.hold:
                raise Hold(self.hold)
        finally:
            self._lock.release()

    def _detect(self, capture, sensors, detector):
        job = self.job
        require(capture.calibration == job.frame, "vision-pin")
        digest = _image_digest(capture.image)
        require(digest not in self._frames, "reused-frame")
        pin = (job.provider, job.revision)

        def call(method, *args):
            try:
                return getattr(detector, method)(*args)
            except Exception:
                pass
            raise Hold("vision-unavailable")

        def verify():
            actual = call("identity")
            require(type(actual) is tuple and actual == pin, "vision-pin")

        verify()
        self._fresh(capture, sensors, Capture)
        prediction = call("detect", capture.image, digest)
        verify()
        return Frame(
            capture.ticket,
            *pin,
            capture.calibration,
            capture.sequence,
            capture.captured,
            digest,
            prediction,
        )

    def _fresh(self, frame, sensors, kind):
        now = self._clock()
        require(
            type(frame) is kind
            and type(sensors) is Sensors
            and frame.ticket == sensors.ticket == self.ticket,
            "wrong-ticket",
        )
        for datum, previous in zip((frame, sensors), self._seq):
            require(
                type(datum.sequence) is int
                and datum.sequence > previous
                and finite(datum.captured)
                and finite(now)
                and self._after < datum.captured <= now
                and now - datum.captured <= 0.2,
                "stale-evidence",
            )
        require(abs(frame.captured - sensors.captured) <= 0.05, "clock-skew")
        return now

    def _advance(self, frame, sensors):
        phase = self.phase
        now = self._fresh(frame, sensors, Frame)
        _view(self.job, frame, phase)
        require(frame.digest not in self._frames, "reused-frame")
        _witness(self.job, phase, sensors, self._after)
        self._frames.add(frame.digest)
        self._seq = frame.sequence, sensors.sequence
        if phase == "confirm":
            final = self._arm.poll()
            require(
                self._arm.reason is None
                and self._arm.profile.close(final, self._steps[-1].end)
                and self._clock() - min(frame.captured, sensors.captured) <= 0.2,
                "withdrawal",
            )
            self.custody = self.job.target
        else:
            self.custody = (
                self.job.source
                if phase in ("approach", "grip")
                else "tool"
                if phase in ("lift", "carry", "insert")
                else "supported-and-held"
                if phase == "release"
                else self.job.target
            )
            step = replace(
                self._steps[self._index],
                expires=now + 8.0,
                start_by=min(frame.captured, sensors.captured) + 0.2,
            )
            try:
                final = self._arm.execute(step)
            except BaseException:
                if self._arm.reason in ("reconcile", "stop-unconfirmed"):
                    self.custody = "unresolved"
                raise
            if phase in ("grip", "lift", "insert", "release"):
                self.custody = "unconfirmed"
        self._after = self._clock()
        self._events.append(
            Event(
                phase,
                round((self._after - self._began) * 1_000_000),
                final,
                sensors.retained,
                sensors.supported,
                self.custody,
            )
        )
        self._index += 1


def _image_digest(image):
    require(type(image) is bytes and 0 < len(image) <= 16 * 1024 * 1024, "image")
    return sha256(image).hexdigest()


def frame_from_image(ticket, provider, revision, calibration, sequence, captured, image, detect):
    """Low-level helper for hosts that verify detector identity themselves."""
    digest = _image_digest(image)
    return Frame(
        ticket, provider, revision, calibration, sequence, captured, digest, detect(image, digest)
    )
