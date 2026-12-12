"""Twins: device models that answer the same commands as the instrument.

WireTwin    answers bytes. feed(data) -> list of (delay_seconds, reply_bytes).
MethodTwin  answers method calls. call(name, **args) -> (delay_seconds, value).

Both keep state, and their readout depends on what was done to them.
Life cycle, driven by the env or by serve.py:
  reset(scenario, seed)  scenario is the dict Scenario.params, seed an int
  feed(...) or call(...) a command arrives at time self.t
  advance(seconds)       time passes; update anything that drifts, heats, settles
  world(event)           something happens outside the driver; event is
                         {"world": "<event name>", "args": {...}}
  hidden()               the true state, for the grader only. Never shown to a policy.

A twin never reads the wall clock. self.t is its own time in seconds since reset.
A twin must accept an empty scenario {} and fall back to its default device.
"""

import random

from .errors import DriverError


class Twin:
    """Shared part of WireTwin and MethodTwin. Subclasses call super().reset() first."""

    def __init__(self):
        self.t = 0.0
        self.scenario = {}
        self.seed = 0
        self.rng = random.Random(0)

    def reset(self, scenario, seed):
        self.t = 0.0
        self.scenario = dict(scenario)
        self.seed = int(seed)
        self.rng = random.Random(self.seed)

    def advance(self, seconds):
        """Let time pass. Override to model drift; call super().advance(seconds) first."""
        if seconds < 0:
            raise ValueError("time cannot move backwards: %r" % (seconds,))
        self.t += float(seconds)

    def world(self, event):
        """Something outside the driver happens. Return JSON-safe data or None.

        The return value is shown to the policy, so it must not reveal hidden state.
        """
        raise DriverError("this twin has no world event %r" % (event.get("world"),))

    def hidden(self):
        """The true state as a JSON-safe dict, for the grader only."""
        return {}


class WireTwin(Twin):
    """A twin behind a byte protocol (serial or TCP)."""

    def __init__(self):
        Twin.__init__(self)
        self._inbox = b""

    def reset(self, scenario, seed):
        Twin.reset(self, scenario, seed)
        self._inbox = b""

    def feed(self, data):
        """Bytes arrive from the driver at time self.t.

        Return a list of (delay_seconds, reply_bytes). delay is counted from now.
        Return [] if the bytes do not complete a command yet, or if the device stays silent.
        """
        raise NotImplementedError

    def frames(self, data, terminator):
        """Helper: add data to the inbox and return every complete frame, terminator removed.

        Bytes after the last terminator stay in the inbox for the next feed().
        """
        self._inbox += bytes(data)
        out = []
        while True:
            i = self._inbox.find(terminator)
            if i < 0:
                return out
            out.append(self._inbox[:i])
            self._inbox = self._inbox[i + len(terminator):]


class MethodTwin(Twin):
    """A twin behind method calls, for instruments driven through a library rather than bytes."""

    def call(self, name, /, **args):
        """A method call arrives at time self.t.

        Return (delay_seconds, value). Raise a DriverError subclass for an error.
        """
        raise NotImplementedError
