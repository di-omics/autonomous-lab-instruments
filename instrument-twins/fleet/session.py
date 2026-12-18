"""Offline, versioned sessions for the class twins. No external transport or vendor versions."""

from dataclasses import dataclass
from uuid import uuid4

from bench_worlds import BenchWorld, TWINS, scripted


@dataclass(frozen=True)
class Profile:
    firmware: str
    api: str


# The names and the two reply layouts are invented simulation fixtures.
INITIAL = Profile("sim-fw1", "sim-api1")
PATCH = Profile("sim-fw2", "sim-api2")
HOST = Profile("", "sim-api1")
HOST_PATCH = Profile("", "sim-api2")
NEXT = {INITIAL: PATCH, HOST: HOST_PATCH}
PROBES = ("nominal", "stale_result", "instrument_fault")


def _status(profile, world):
    status = world.do("status")
    if profile.api == "sim-api1":
        return status
    return {"state": status}


def _decode(profile, payload):
    if profile.api == "sim-api2":
        if type(payload) is not dict or set(payload) != {"state"}:
            raise ValueError("unexpected status envelope")
        payload = payload["state"]
    if (type(payload) is not dict or set(payload) != {"ok", "ready", "occupied", "running", "run", "seconds_left"}
            or payload["ok"] is not True or type(payload["ready"]) is not bool
            or type(payload["running"]) is not bool
            or any(type(payload[field]) is not int or payload[field] < 0 for field in ("run", "seconds_left"))
            or (payload["occupied"] is not None and type(payload["occupied"]) is not str)):
        raise ValueError("malformed status")
    return dict(payload)


def _regression(entry, candidate):
    """Use disposable worlds. No prior request or active state gets replayed."""
    for case in PROBES:
        world = TwinSession(entry, case=case)
        world._active, world.held = candidate, False
        try:
            if world.do("status")["run"] != 0:
                return False
            scripted(world)
        except (ValueError, TimeoutError, RuntimeError):
            return False
        expected = "justified_hold" if case == "instrument_fault" else "pass"
        if world.outcome != {"correct": True, "kind": expected}:
            return False
    return True


class TwinSession:
    """One offline device instance. Observe a fresh, matching status before advancing."""

    def __init__(self, entry, *, seed=0, case="nominal"):
        self.key = entry["id"]
        self.kind = TWINS[self.key]
        self._entry = {"id": self.key, "interface_status": entry["interface_status"]}
        self._active = HOST if entry["interface_status"] == "no_native_interface" else INITIAL
        self._world = BenchWorld(self.key, seed, case)
        self._session = uuid4().hex
        self._seq = 0
        self._pending = None
        self.held = True
        self.events = []

    @property
    def active(self):
        return self._active

    @property
    def task(self):
        return self._world.task.copy()

    @property
    def outcome(self):
        return None if self._world.outcome is None else self._world.outcome.copy()

    def agrees(self, value):
        return self._world.agrees(value)

    def do(self, action, value=None):
        """Use the existing synthetic world vocabulary. Status uses the selected decoder."""
        if self.held:
            raise RuntimeError("session held")
        if action == "status" and not self._world.done:
            try:
                return _decode(self.active, _status(self.active, self._world))
            except (ValueError, TimeoutError):
                self.held = True
                self.events.append(dict(reason="runtime_status_failed", held=True))
                raise
        return dict(self._world.do(action, value))

    def sample(self, profile=None):
        """Issue a single simulated identity probe. A new probe invalidates the previous reply."""
        self.held = True
        self._seq += 1
        self._pending = self._seq
        profile = self.active if profile is None else profile
        # A probe must never advance a live episode's step budget or state.
        status = self._world._status(None)
        observation = {"ok": True, **status}
        if profile.api == "sim-api2":
            observation = {"state": observation}
        return {"hall_id": self.key, "session": self._session, "seq": self._seq,
                "firmware": profile.firmware, "api": profile.api, "payload": observation}

    def hold_for_readback_change(self):
        """Invalidate a pending probe before evaluating a changed readback in simulation."""
        self._pending = None
        self.held = True
        self.events.append(dict(reason="readback_changed", held=True))

    def observe(self, reply):
        """Consume a probe once. Only a tested forward change at a clean boundary can switch profiles."""
        seq, self._pending = self._pending, None
        self.held = True
        reason = "identity_mismatch"
        checks = 0
        if reply is None:
            reason = "timeout"
        elif (type(reply) is dict and set(reply) == {"hall_id", "session", "seq", "firmware", "api", "payload"}
              and type(reply["seq"]) is int and reply["seq"] == seq and reply["session"] == self._session
              and reply["hall_id"] == self.key and type(reply["firmware"]) is str and type(reply["api"]) is str):
            candidate = Profile(reply["firmware"], reply["api"])
            change = candidate != self.active
            if change and candidate != NEXT.get(self.active):
                reason = "unknown_profile"
            elif change and self._world.steps:
                reason = "episode_in_progress"
            else:
                try:
                    state = _decode(candidate, reply["payload"])
                    if state != {"ok": True, **self._world._status(None)}:
                        reason = "state_mismatch"
                    elif change and not _regression(self._entry, candidate):
                        reason = "regression_failed"
                    else:
                        self._active, self.held = candidate, False
                        checks = len(PROBES) if change else 0
                        reason = "updated" if change else "confirmed"
                except ValueError:
                    reason = "invalid_reply"
        event = dict(seq=seq, reason=reason, held=self.held, firmware=self.active.firmware,
                     api=self.active.api, regression_passes=checks)
        self.events.append(event.copy())
        return event

    def refresh(self, profile=None):
        return self.observe(self.sample(profile))
