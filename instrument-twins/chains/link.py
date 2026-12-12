"""1 clock and 1 backend for several twins in 1 episode (notes/custody_and_gates.md, section 7.3).

LinkedClock   now() is the base clock; advance(s) moves the base clock, then each other twin.
              Each link gets its own LinkedClock over the base clock and the twins not on that
              link, so every reply delay, poll, scan or read moves 1 clock and each twin 1 time.
JointLink     .clock is the base clock; elapse(s) is the first link's elapse (the env's wait).
RoutedBackend a call "<instrument>.<method>" goes to that instrument's Backend. A ValueError or
              TypeError raised inside a driver method becomes InvalidArgument (a DriverError), so
              a bad argument ends as an error observation. No driver file is changed.

SYNTHETIC. Hardware validation: pending.
"""

import functools

from core import DriverError


class InvalidArgument(DriverError):
    """A driver method refused an argument with ValueError or TypeError."""


class LinkedClock:
    """A clock that moves the base clock and a list of other twins together."""

    def __init__(self, base, others):
        self.base = base
        self.others = list(others)

    def now(self):
        return self.base.now()

    def advance(self, seconds):
        self.base.advance(seconds)
        for twin in self.others:
            twin.advance(seconds)


class JointLink:
    """The link the env sees: its clock is the base clock; a wait goes through the first link."""

    def __init__(self, links):
        self.links = list(links)
        self.clock = self.links[0].clock.base

    def elapse(self, seconds):
        self.links[0].elapse(seconds)


class RoutedBackend:
    """Routes "<instrument>.<method>" to backends[instrument].<method>."""

    def __init__(self, backends):
        self.__dict__["_backends"] = dict(backends)

    def instruments(self):
        return list(self._backends)

    def backend(self, instrument):
        return self._backends[instrument]

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)
        prefix, dot, op = name.partition(".")
        if not dot or prefix not in self._backends or not op or op.startswith("_"):
            raise AttributeError(name)
        target = getattr(self._backends[prefix], op)
        if not callable(target):
            raise AttributeError(name)

        @functools.wraps(target)
        def routed(*args, **kwargs):
            try:
                return target(*args, **kwargs)
            except DriverError:
                raise
            except (ValueError, TypeError) as err:
                raise InvalidArgument(str(err))

        return routed
