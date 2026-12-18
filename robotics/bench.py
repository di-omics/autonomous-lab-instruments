"""Run synthetic policy cases from the repo root with python -m robotics.bench."""

import json
from collections import Counter
from dataclasses import replace
from hashlib import sha256

from .actuator import OPENINGS
from .core import DOF, JOINT_ONLY, YAM_DOF, Drive, Hold
from .ports import YAM_TOOLS
from .transfer import PLATE, Job, Route, Sensors, Transfer, frame_from_image
from .twins import Monitor, Twin


def synthetic_job(profile, start, task, *, source="rack", key="sim", provider="fixture"):
    """Small state changes for exercising the control path. Never physical teach points."""
    long_side = profile.identity.tool in ("pf-servo", "bio-g2", "2f_140")
    if task == "weigh":
        span = 0.1 if long_side else 0.04
    else:
        span = PLATE[0 if long_side else 1]
    width = round(span, 3) if profile.identity.tool == "bio-g2" else span

    def offset(j, delta):
        q = list(start.q)
        q[j] += delta
        return tuple(q)

    route = Route(
        start,
        offset(1, 0.01),
        offset(1, 0.02),
        offset(1, 0.03),
        offset(1, 0.04),
        offset(1, 0.025),
        width,
    )
    return Job(
        key,
        "mock-1",
        source,
        {"inlet": "mock-inlet", "handoff": "nest", "weigh": "balance"}[task],
        task,
        provider,
        "fixture-v1",
        profile.identity.calibration,
        route,
        span,
        10.0 if task == "weigh" else None,
    )


def evidence(transfer, clock, seq):
    """Independent fixture table. No read of expected action outcomes or sensor validators."""
    j = transfer.job
    at, source_empty, target_empty, support, retained = {
        "approach": (j.source, False, True, True, False),
        "grip": (j.source, False, True, True, False),
        "lift": (j.source, False, True, True, True),
        "carry": ("tool", True, True, False, True),
        "insert": ("tool", True, True, False, True),
        "release": (j.target, True, False, True, True),
        "withdraw": (j.target, True, False, True, False),
        "confirm": (j.target, True, False, True, False),
    }[transfer.phase]
    clock.sleep(0.12)
    t = clock.now()

    def observe(_, digest):
        return json.dumps(
            dict(
                sha256=digest,
                at=at,
                item="mock-1",
                visible=True,
                confidence=0.99,
                dx_m=0,
                dy_m=0,
                yaw_rad=0,
                uncertainty_m=0.0001,
            )
        )

    frame = frame_from_image(
        transfer.ticket, j.provider, j.revision, j.frame, seq, t, transfer.ticket.encode(), observe
    )
    grams = 10.0 if transfer.phase == "confirm" else 0.0
    readings = tuple((t - delay, grams) for delay in (0.08, 0.04, 0.0)) if j.task == "weigh" else ()
    sensor = Sensors(
        transfer.ticket,
        seq,
        t,
        "mock-1",
        j.source,
        j.target,
        True,
        source_empty,
        target_empty,
        support,
        retained,
        0.25,
        readings,
    )
    return frame, sensor


def edit(frame, **values):
    return replace(frame, prediction=json.dumps({**json.loads(frame.prediction), **values}))


class Cell:
    """Offline host for a Twin only. It has no route to a physical SDK."""

    def __init__(self, model, task="handoff", *, tool=None, provider="fixture", preceding=None):
        key, source, unit = (
            ("sim", "rack", "sim-A") if preceding is None else ("sim2", "nest", "sim-B")
        )
        if model in JOINT_ONLY:
            raise Hold("joint-only")
        self.port = Twin(model, unit=unit)
        if tool in YAM_TOOLS and model in YAM_DOF:
            p = self.port.profile
            self.port.profile = replace(p, identity=replace(p.identity, tool=tool))
        elif tool:
            if model.startswith("pf") or model in YAM_DOF or tool not in OPENINGS:
                raise Hold("unsupported-mount")
            p = self.port.profile
            self.port.profile = replace(
                p, identity=replace(p.identity, tool=tool), gap=(0.0, OPENINGS[tool])
            )
            self.port.pose = replace(self.port.pose, gap=OPENINGS[tool])
        self.host = Monitor(self.port.profile)
        if preceding is not None:
            self.host.clock = preceding.host.clock
        self.clock = self.host.clock
        job = synthetic_job(
            self.port.profile, self.port.pose, task, source=source, key=key, provider=provider
        )
        self.arm = simulated_drive(self.host, self.port, job)
        self.transfer = (
            Transfer(job, self.arm, clock=self.clock.now)
            if preceding is None
            else preceding.transfer.relay(job, self.arm)
        )
        self.trace = []

    def advance(self, mutate=None):
        phase = self.transfer.phase
        frame, sensors = evidence(self.transfer, self.clock, len(self.trace) + 1)
        if mutate:
            frame, sensors = mutate(frame, sensors)
        self.transfer.advance(frame, sensors)
        self.trace.append((phase, self.transfer.custody))

    def run(self):
        while self.transfer.phase != "complete":
            self.advance()
        return self.transfer.custody


def simulated_drive(host, port, job):
    """For the offline test suite. Approve only exact segments of the fictional route."""
    if type(port) is not Twin:
        raise Hold("fixture-only")
    plan = job.steps(port.profile)

    def authorize(profile, step, witness):
        return replace(step, expires=0, start_by=None) in plan

    drive = Drive(
        port,
        observe=host.observe,
        approve=authorize,
        stop=host.stop,
        clock=host.clock.now,
        sleep=host.clock.sleep,
    )
    drive.poll()
    drive.poll()
    return drive


CASES = {
    "normal": (None, None, None),
    "occluded": ("approach", lambda f, s: (edit(f, visible=False), s), "vision-identity"),
    "swap": ("grip", lambda f, s: (edit(f, item="other"), s), "vision-identity"),
    "grip_lost": ("lift", lambda f, s: (f, replace(s, retained=False)), "grip-witness"),
    "obstruction": ("carry", lambda f, s: (f, replace(s, target_empty=False)), "occupancy"),
    "stale": ("insert", lambda f, s: (replace(f, captured=f.captured - 0.5), s), "stale-evidence"),
    "rotation": ("insert", lambda f, s: (edit(f, yaw_rad=0.1), s), "alignment"),
    "contact": ("release", lambda f, s: (f, replace(s, contact_n=4)), "interlock"),
    "seat_missing": ("release", lambda f, s: (f, replace(s, supported=False)), "seat-witness"),
    "stuck": ("withdraw", lambda f, s: (f, replace(s, retained=True)), "grip-witness"),
    "reader_swap": ("confirm", lambda f, s: (f, replace(s, item="other")), "sensor-identity"),
}


TRANSFER_MODELS = tuple(m for m in DOF if m not in JOINT_ONLY)


def matrix():
    """One proposed mounting per task and profile. Keep impossible stock fits visible."""
    for model in TRANSFER_MODELS:
        for task in ("handoff", "inlet", "weigh"):
            external = (
                model.startswith("ur") or model == "gofa" or (model == "fr3" and task != "weigh")
            )
            tool = "2f_140" if external else None
            for case, (phase, mutation, expect) in CASES.items():
                cell = Cell(model, task, tool=tool)
                try:
                    while cell.transfer.phase != "complete":
                        cell.advance(mutation if phase == cell.transfer.phase else None)
                    result = None
                except Hold as exc:
                    result = str(exc)
                if result != expect or (expect is not None and cell.transfer.phase != phase):
                    raise RuntimeError((model, task, case, result, expect))
                yield dict(
                    model=model,
                    task=task,
                    tool=cell.port.profile.identity.tool,
                    case=case,
                    status=result or "complete",
                    writes=cell.port.writes,
                    custody=cell.transfer.custody,
                    trace=cell.trace,
                )


if __name__ == "__main__":
    rows = list(matrix())
    digest = sha256(json.dumps(rows, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    print(
        json.dumps(
            dict(
                source="synthetic endpoint fixtures",
                cases=len(rows),
                outcomes=Counter(r["status"] for r in rows),
                sha256=digest,
            ),
            indent=2,
        )
    )
